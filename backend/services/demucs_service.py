# Load libraries
import asyncio
import logging
import os
import uuid

import soundfile as sf

logger = logging.getLogger(__name__)

_isolation_results: dict[str, dict] = {}


# Searches directories for audio files matching a query string
async def search_audio_clips(
    query: str,
    search_paths: list[str],
) -> list[dict]:
    results = []
    query_lower = query.lower()
    audio_exts = {".wav", ".mp3", ".ogg", ".flac", ".m4a", ".wma"}

    def _scan():
        found = []

        for base_path in search_paths:
            if not os.path.isdir(base_path):
                continue

            for root, _dirs, files in os.walk(base_path):
                for fname in files:
                    ext = os.path.splitext(fname)[1].lower()

                    if ext not in audio_exts:
                        continue

                    if query_lower in fname.lower() or query_lower in root.lower():
                        full_path = os.path.join(root, fname)

                        try:
                            info = sf.info(full_path)
                            found.append({
                                "path": full_path,
                                "filename": fname,
                                "duration_seconds": round(info.duration, 2),
                                "sample_rate": info.samplerate,
                            })

                        except Exception:
                            found.append({
                                "path": full_path,
                                "filename": fname,
                                "duration_seconds": None,
                                "sample_rate": None,
                            })

                    if len(found) >= 50:
                        return found

        return found

    results = await asyncio.to_thread(_scan)
    return results


# Runs Demucs vocal isolation on an audio file in the background
async def isolate_vocals(
    input_path: str,
    output_dir: str,
) -> dict:
    if not os.path.isfile(input_path):
        raise FileNotFoundError(f"Input file not found: {input_path}")

    job_id = str(uuid.uuid4())[:8]
    os.makedirs(output_dir, exist_ok=True)

    _isolation_results[job_id] = {
        "status": "processing",
        "input_path": input_path,
        "output_path": None,
        "error": None,
    }

    async def _run():
        try:
            proc = await asyncio.create_subprocess_exec(
                "python", "-m", "demucs",
                "--two-stems", "vocals",
                "-o", output_dir,
                input_path,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            _stdout, stderr = await proc.communicate()

            if proc.returncode != 0:
                _isolation_results[job_id]["status"] = "failed"
                _isolation_results[job_id]["error"] = stderr.decode()[:500]
                return

            basename = os.path.splitext(os.path.basename(input_path))[0]
            vocals_path = os.path.join(output_dir, "htdemucs", basename, "vocals.wav")

            if not os.path.isfile(vocals_path):
                for root, _dirs, files in os.walk(output_dir):
                    for f in files:
                        if "vocal" in f.lower() and f.endswith(".wav"):
                            vocals_path = os.path.join(root, f)
                            break

            if os.path.isfile(vocals_path):
                _isolation_results[job_id]["status"] = "complete"
                _isolation_results[job_id]["output_path"] = vocals_path
                
            else:
                _isolation_results[job_id]["status"] = "failed"
                _isolation_results[job_id]["error"] = "Vocals file not found in output"

        except Exception as e:
            logger.exception("Demucs isolation failed for %s", input_path)
            _isolation_results[job_id]["status"] = "failed"
            _isolation_results[job_id]["error"] = str(e)[:500]

    asyncio.create_task(_run())

    return {"job_id": job_id, "status": "processing"}


# Returns the current status and output path of a vocal isolation job
def get_isolation_result(job_id: str) -> dict | None:
    return _isolation_results.get(job_id)


async def isolate_vocals_sync(input_path: str, output_dir: str) -> str:
    if not os.path.isfile(input_path):
        raise FileNotFoundError(f"Input file not found: {input_path}")

    os.makedirs(output_dir, exist_ok=True)

    proc = await asyncio.create_subprocess_exec(
        "python", "-m", "demucs",
        "--two-stems", "vocals",
        "-o", output_dir,
        input_path,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )
    _stdout, stderr = await proc.communicate()

    if proc.returncode != 0:
        raise RuntimeError(f"Demucs failed: {stderr.decode()[:500]}")

    basename = os.path.splitext(os.path.basename(input_path))[0]
    vocals_path = os.path.join(output_dir, "htdemucs", basename, "vocals.wav")

    if not os.path.isfile(vocals_path):
        for root, _dirs, files in os.walk(output_dir):
            for f in files:
                if "vocal" in f.lower() and f.endswith(".wav"):
                    return os.path.join(root, f)

    if not os.path.isfile(vocals_path):
        raise RuntimeError("Vocals file not found in Demucs output")

    return vocals_path



async def extract_clip_segment(
    input_path: str,
    start_seconds: float,
    end_seconds: float,
    output_path: str,
) -> str:
    def _extract():
        data, samplerate = sf.read(input_path)
        start_sample = int(start_seconds * samplerate)
        end_sample = int(end_seconds * samplerate)
        segment = data[start_sample:end_sample]
        os.makedirs(os.path.dirname(output_path), exist_ok=True)
        sf.write(output_path, segment, samplerate)

    await asyncio.to_thread(_extract)
    return output_path
