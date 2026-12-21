# Load libraries
import asyncio
import io
import logging
import os
import tempfile
import threading

import soundfile as sf
import torch

logger = logging.getLogger(__name__)

_model = None
_model_lock = threading.Lock()


# Lazy-loads the XTTS v2 model to GPU on first request
def _get_model():
    global _model

    with _model_lock:
        if _model is not None:
            return _model

        logger.info("Loading XTTS v2 model...")
        _orig_load = torch.load
        torch.load = lambda *a, **kw: _orig_load(*a, **{**kw, "weights_only": False})

        try:
            from TTS.api import TTS
            device = "cuda" if torch.cuda.is_available() else "cpu"
            _model = TTS("tts_models/multilingual/multi-dataset/xtts_v2").to(device)

        finally:
            torch.load = _orig_load

        logger.info("XTTS v2 model loaded on %s", device)

    return _model


# Returns current engine status including model, GPU and VRAM info
def get_engine_status() -> dict:
    gpu_available = torch.cuda.is_available()

    return {
        "model_loaded": _model is not None,
        "gpu_available": gpu_available,
        "device": "cuda" if gpu_available else "cpu",
        "vram_used_mb": (
            round(torch.cuda.memory_allocated() / 1024 / 1024)
            if gpu_available
            else 0
        ),
    }


# Normalises whitespace and non-breaking spaces for XTTS input
def _clean_text_for_xtts(text: str) -> str:
    import re
    text = text.replace('\xa0', ' ')
    text = re.sub(r'\s{2,}', ' ', text)
    return text.strip()


MAX_CHARS_PER_CHUNK = 150


# Splits text into chunks under MAX_CHARS_PER_CHUNK at sentence boundaries
def _split_text(text: str) -> list[str]:
    import re

    if len(text) <= MAX_CHARS_PER_CHUNK:
        return [text]

    sentences = re.split(r'(?:(?<=[.!?])|(?<=[.!?]"))\s+', text)
    chunks = []
    current = ""

    for sentence in sentences:
        if current and len(current) + len(sentence) + 1 > MAX_CHARS_PER_CHUNK:
            chunks.append(current.strip())
            current = sentence

        else:
            current = f"{current} {sentence}" if current else sentence

    if current.strip():
        chunks.append(current.strip())

    if not chunks:
        return [text]

    final = []

    for chunk in chunks:
        if len(chunk) > MAX_CHARS_PER_CHUNK:
            comma = chunk.rfind(', ', 0, len(chunk) // 2 + 30)

            if comma > 20:
                final.append(chunk[:comma + 1].strip())
                final.append(chunk[comma + 2:].strip())

            else:
                mid = len(chunk) // 2
                space = chunk.rfind(' ', 0, mid + 20)

                if space <= 0:
                    space = chunk.find(' ', mid)

                if space > 0:
                    final.append(chunk[:space].strip())
                    final.append(chunk[space:].strip())

                else:
                    final.append(chunk)

        else:
            final.append(chunk)

    return final


# Checks whether a chunk ends with sentence-ending punctuation
def _ends_sentence(chunk: str) -> bool:
    stripped = chunk.rstrip()
    return stripped.endswith((".", ";", "!", "?", '."', ';"', '!"', '?"', ".'", ";'", "!'", "?'"))


# Replaces sentence-ending periods with semicolons and adds anti-truncation padding
def _prepare_synth_text(chunk: str) -> str:
    import re
    text = chunk
    text = re.sub(r'\.(\s)', r';\1', text)
    text = re.sub(r'\.(["\'\u201d\u2019]?)$', r';\1', text)

    if not text.rstrip().endswith((";", "!", "?", '"', "'", "\u201d", "\u2019")):
        text = text + " ..."

    return text


# Removes leading and trailing silence from an audio segment
def _trim_silence(segment, silence_thresh=-35, min_silence_len=100):
    from pydub.silence import detect_leading_silence
    start_trim = detect_leading_silence(segment, silence_threshold=silence_thresh)
    end_trim = detect_leading_silence(segment.reverse(), silence_threshold=silence_thresh)

    if start_trim + end_trim >= len(segment):
        return segment
    
    return segment[start_trim:len(segment) - end_trim]


# Synthesizes text to MP3 using XTTS with chunking, silence trimming and fade-out
def _synthesize_sync(
    text: str,
    reference_clips: list[bytes],
    language: str,
    inference_params: dict | None = None,
) -> bytes:
    model = _get_model()
    params = inference_params or {}
    from pydub import AudioSegment

    XTTS_DEFAULTS = {"temperature": 0.55, "repetition_penalty": 5.0, "top_p": 0.85}

    text = _clean_text_for_xtts(text)

    tmp_ref_paths = []
    tmp_files = []

    try:
        for clip_bytes in reference_clips:
            with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp_ref:
                data, sr = sf.read(io.BytesIO(clip_bytes))
                sf.write(tmp_ref.name, data, sr)
                tmp_ref_paths.append(tmp_ref.name)

        xtts_model = model.synthesizer.tts_model
        cond_len = params.get("gpt_cond_len", 12)
        gpt_cond_latent, speaker_embedding = xtts_model.get_conditioning_latents(
            audio_path=tmp_ref_paths,
            gpt_cond_len=cond_len,
            gpt_cond_chunk_len=min(4, cond_len),
            sound_norm_refs=bool(params.get("cleanup_voice", False)),
        )

        seed = params.get("seed")

        if seed is not None:
            torch.manual_seed(seed)

        chunks = _split_text(text)
        combined = AudioSegment.empty()
        sentence_gap = AudioSegment.silent(duration=300)
        continuation_gap = AudioSegment.silent(duration=100)

        for i, chunk in enumerate(chunks):
            synth_text = _prepare_synth_text(chunk)

            result = xtts_model.inference(
                text=synth_text,
                language=language,
                gpt_cond_latent=gpt_cond_latent,
                speaker_embedding=speaker_embedding,
                temperature=params.get("temperature", XTTS_DEFAULTS["temperature"]),
                repetition_penalty=params.get("repetition_penalty", XTTS_DEFAULTS["repetition_penalty"]),
                top_p=params.get("top_p", XTTS_DEFAULTS["top_p"]),
                top_k=params.get("top_k", 50),
                speed=params.get("speed", 1.0),
                enable_text_splitting=False,
            )

            wav = result["wav"]
            wav_np = wav.cpu().numpy() if hasattr(wav, "cpu") else wav

            with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp_out:
                tmp_out_path = tmp_out.name
                tmp_files.append(tmp_out_path)
                
            sf.write(tmp_out_path, wav_np, 24000)

            segment = AudioSegment.from_wav(tmp_out_path)
            segment = _trim_silence(segment)
            segment = segment.fade_out(75)

            if i > 0:
                prev_chunk = chunks[i - 1]
                combined += sentence_gap if _ends_sentence(prev_chunk) else continuation_gap

            combined += segment

        mp3_buffer = io.BytesIO()
        combined.export(mp3_buffer, format="mp3", bitrate="128k")
        return mp3_buffer.getvalue()

    finally:
        for path in tmp_ref_paths + tmp_files:
            try:
                os.unlink(path)

            except OSError:
                pass


# Async wrapper that runs synthesis in a thread to avoid blocking the event loop
async def synthesize_text(
    text: str,
    reference_clips: list[bytes],
    language: str = "en",
    inference_params: dict | None = None,
) -> bytes:
    return await asyncio.to_thread(_synthesize_sync, text, reference_clips, language, inference_params)
