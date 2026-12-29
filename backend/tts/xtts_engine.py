# Load libraries
import asyncio
import io
import logging
import os
from collections.abc import Awaitable, Callable

from backend.tts.edge_tts_engine import (
    extract_paragraph_texts,
    generate_paragraph_audio,
    is_separator,
    _get_pause_file,
)

logger = logging.getLogger(__name__)

_local_model = None
_local_model_lock = asyncio.Lock()
_pronunciation_cache: list[tuple[str, str, bool]] | None = None


# Loads pronunciation overrides from the database into the in-memory cache
async def load_pronunciation_overrides() -> list[tuple[str, str, bool]]:
    global _pronunciation_cache
    from backend.core.database import async_session
    from sqlalchemy import select
    from backend.models.voice_profile import PronunciationOverride

    async with async_session() as db:
        result = await db.execute(select(PronunciationOverride))
        _pronunciation_cache = [
            (o.word, o.replacement, o.case_sensitive)
            for o in result.scalars().all()
        ]
    return _pronunciation_cache


# Applies word-boundary pronunciation substitutions to text for XTTS
def apply_pronunciation_overrides(text: str, overrides: list[tuple[str, str, bool]]) -> str:
    import re

    for word, replacement, case_sensitive in overrides:
        flags = 0 if case_sensitive else re.IGNORECASE
        text = re.sub(r'\b' + re.escape(word) + r'\b', replacement, text, flags=flags)

    return text


# Strips non-breaking spaces and normalises whitespace before XTTS synthesis
def _clean_text_for_xtts(text: str) -> str:
    import re
    text = text.replace('\xa0', ' ')
    text = re.sub(r'\s{2,}', ' ', text)
    return text.strip()


# Lazy-loads and caches the XTTS v2 model for local CPU inference
async def _get_local_model():
    global _local_model

    async with _local_model_lock:
        if _local_model is not None:
            return _local_model

        logger.info("Loading XTTS v2 model for local CPU inference", extra={"event_type": "tts"})

        def _load():
            import torch
            _orig_load = torch.load
            torch.load = lambda *a, **kw: _orig_load(*a, **{**kw, "weights_only": False})

            try:
                from TTS.api import TTS
                model = TTS("tts_models/multilingual/multi-dataset/xtts_v2")

            finally:
                torch.load = _orig_load

            return model

        _local_model = await asyncio.to_thread(_load)
        logger.info("XTTS v2 model loaded successfully", extra={"event_type": "tts"})

    return _local_model


MAX_CHARS_PER_CHUNK = 150


# Splits text into chunks at sentence boundaries to prevent XTTS positional overflow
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


# Trims leading and trailing silence from an audio segment
def _trim_silence(segment, silence_thresh=-35, min_silence_len=100):
    from pydub.silence import detect_leading_silence
    start_trim = detect_leading_silence(segment, silence_threshold=silence_thresh)
    end_trim = detect_leading_silence(segment.reverse(), silence_threshold=silence_thresh)

    if start_trim + end_trim >= len(segment):
        return segment
    
    return segment[start_trim:len(segment) - end_trim]


# Synthesises text to audio using the local XTTS v2 model on CPU
async def _synthesize_local(
    text: str,
    reference_clips: list[bytes],
    output_path: str,
    inference_params: dict | None = None,
) -> int:
    model = await _get_local_model()
    params = inference_params or {}

    XTTS_DEFAULTS = {"temperature": 0.55, "repetition_penalty": 5.0, "top_p": 0.85}

    def _run():
        import tempfile
        import soundfile as sf
        from pydub import AudioSegment

        tmp_ref_paths = []
        tmp_files = []

        try:
            for clip_bytes in reference_clips:
                with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp:
                    data, sr = sf.read(io.BytesIO(clip_bytes))
                    sf.write(tmp.name, data, sr)
                    tmp_ref_paths.append(tmp.name)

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
                import torch
                torch.manual_seed(seed)

            chunks = _split_text(text)
            combined = AudioSegment.empty()
            sentence_gap = AudioSegment.silent(duration=300)
            continuation_gap = AudioSegment.silent(duration=100)

            for i, chunk in enumerate(chunks):
                synth_text = _prepare_synth_text(chunk)

                result = xtts_model.inference(
                    text=synth_text,
                    language="en",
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

            combined.export(output_path, format="mp3", bitrate="128k")

        finally:
            for p in tmp_ref_paths + tmp_files:
                try:
                    os.unlink(p)

                except OSError:
                    pass

    await asyncio.to_thread(_run)
    return os.path.getsize(output_path)


# Sends text to the remote GPU worker for XTTS synthesis
async def _synthesize_remote(
    text: str,
    reference_clips: list[bytes],
    output_path: str,
    gpu_config: dict,
    inference_params: dict | None = None,
) -> int:
    import base64
    import httpx

    headers = {}

    if gpu_config.get("api_key"):
        headers["X-API-Key"] = gpu_config["api_key"]

    payload = {
        "text": text,
        "reference_clips": [base64.b64encode(c).decode("ascii") for c in reference_clips],
        "language": "en",
    }

    if inference_params:
        payload["inference_params"] = {
            k: v for k, v in inference_params.items()
            if k in ("temperature", "repetition_penalty", "top_k", "top_p", "speed")
        }

    worker_url = gpu_config["worker_url"].rstrip("/")

    async with httpx.AsyncClient(timeout=120.0) as client:
        response = await client.post(
            f"{worker_url}/synthesize",
            json=payload,
            headers=headers,
        )
        response.raise_for_status()

    os.makedirs(os.path.dirname(output_path), exist_ok=True)

    with open(output_path, "wb") as f:
        f.write(response.content)

    return os.path.getsize(output_path)


# Routes paragraph synthesis to either local CPU or remote GPU worker
async def _synthesize_paragraph(
    text: str,
    reference_clips: list[bytes],
    output_path: str,
    gpu_config: dict,
    inference_params: dict | None = None,
) -> int:
    os.makedirs(os.path.dirname(output_path), exist_ok=True)

    if gpu_config["mode"] == "local_cpu":
        return await _synthesize_local(text, reference_clips, output_path, inference_params)
    
    else:
        return await _synthesize_remote(text, reference_clips, output_path, gpu_config, inference_params)


# Generates audio for an entire chapter using character voice profiles with edge-tts fallback
async def generate_character_chapter_audio(
    chapter_html: str,
    attributions: list[dict],
    character_voice_map: dict[int | None, dict],
    fallback_voice_config: dict,
    gpu_config: dict,
    output_dir: str,
    on_progress: Callable[[int, int], Awaitable[None]] | None = None,
) -> tuple[int, int]:
    paragraphs = extract_paragraph_texts(chapter_html)
    total = len(paragraphs)

    if total == 0:
        return 0, 0

    os.makedirs(output_dir, exist_ok=True)
    total_bytes = 0

    overrides = _pronunciation_cache

    if overrides is None:
        overrides = await load_pronunciation_overrides()

    attr_map = {a["paragraph_index"]: a for a in attributions}

    fallback_voice_lookup = {
        "narration": fallback_voice_config.get("narrator_voice", "en-US-AriaNeural"),
        "male_dialogue": fallback_voice_config.get("male_voice", "en-US-GuyNeural"),
        "female_dialogue": fallback_voice_config.get("female_voice", "en-US-JennyNeural"),
        "unknown_dialogue": fallback_voice_config.get("unknown_voice") or fallback_voice_config.get("narrator_voice", "en-US-AriaNeural"),
    }

    default_narrator = fallback_voice_lookup["narration"]

    try:
        pause_file = await _get_pause_file(default_narrator, os.path.dirname(output_dir))

    except Exception:
        logger.warning("Failed to generate pause file", extra={"event_type": "tts"})
        pause_file = None

    import shutil

    for idx, text in enumerate(paragraphs):
        output_path = os.path.join(output_dir, f"p{idx:04d}.mp3")

        if is_separator(text):
            if pause_file and os.path.exists(pause_file):
                shutil.copy2(pause_file, output_path)
                total_bytes += os.path.getsize(output_path)

            else:
                size = await generate_paragraph_audio(
                    "Scene break.", default_narrator, output_path
                )
                total_bytes += size

        else:
            attr = attr_map.get(idx, {})
            character_id = attr.get("character_id")
            segment_type = attr.get("segment_type", "narration")

            if character_id and character_id in character_voice_map:
                voice_info = character_voice_map[character_id]
                xtts_text = _clean_text_for_xtts(text)
                xtts_text = apply_pronunciation_overrides(xtts_text, overrides) if overrides else xtts_text

                try:
                    size = await _synthesize_paragraph(
                        xtts_text,
                        voice_info["clips"],
                        output_path,
                        gpu_config,
                        voice_info.get("inference_params"),
                    )
                    total_bytes += size

                except Exception:
                    logger.exception(
                        "XTTS synthesis failed for paragraph %d (character %s), falling back to edge-tts",
                        idx, character_id,
                    )
                    voice = fallback_voice_lookup.get(segment_type, default_narrator)
                    size = await generate_paragraph_audio(text, voice, output_path)
                    total_bytes += size
                    
            else:
                voice = fallback_voice_lookup.get(segment_type, default_narrator)
                size = await generate_paragraph_audio(text, voice, output_path)
                total_bytes += size

        if on_progress:
            await on_progress(idx + 1, total)

    return total, total_bytes
