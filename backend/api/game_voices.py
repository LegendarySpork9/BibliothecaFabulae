# Load libraries
import json
import logging
import os
import shutil
import struct
import subprocess
import tempfile
import zipfile

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import FileResponse
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from backend.api.dependencies import get_current_user
from backend.core.database import get_db
from backend.models.user import User

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/game-voices", tags=["game-voices"])

_clip_index: list[dict] = []
_sources: list[dict] = []
_extract_dir: str | None = None
_scan_in_progress: bool = False
_scan_progress: dict = {"current": "", "containers_done": 0, "containers_total": 0, "clips_found": 0}

AUDIO_EXTENSIONS = {".wav", ".ogg", ".mp3", ".flac", ".wma"}

PACKED_EXTENSIONS = {
    ".pck", ".bnk", ".wem",
    ".fsb",
    ".vpk",
    ".assets", ".bundle",
    ".bsa", ".ba2",
    ".pak",
    ".acb", ".awb",
}

NON_ENGLISH_LANGUAGES = [
    "french", "german", "italian", "spanish", "japanese", "korean",
    "chinese", "portuguese", "russian", "polish", "mexican", "arabic",
    "dutch", "swedish", "norwegian", "danish", "finnish", "czech",
    "hungarian", "turkish", "thai", "vietnamese", "hindi", "brazilian",
    "mandarin", "cantonese", "taiwanese", "japan",
]


# Checks if a file path contains a non-English language marker
def _is_non_english(path: str) -> bool:
    path_lower = path.lower().replace("\\", "/")

    for lang in NON_ENGLISH_LANGUAGES:
        if lang in path_lower:
            return True
        
    return False


# Checks if vgmstream-cli is installed and accessible
def _vgmstream_available() -> bool:
    try:
        subprocess.run(["vgmstream-cli"], capture_output=True, timeout=5)
        return True
    
    except (FileNotFoundError, subprocess.TimeoutExpired):
        return False


# Converts any vgmstream-supported file to .wav
def _convert_to_wav(src_path: str) -> str | None:
    wav_path = src_path.rsplit(".", 1)[0] + ".wav"

    if src_path.endswith(".wav"):
        return src_path
    
    try:
        result = subprocess.run(
            ["vgmstream-cli", "-o", wav_path, src_path],
            capture_output=True, timeout=30,
        )

        if result.returncode == 0 and os.path.isfile(wav_path):
            os.unlink(src_path)
            return wav_path
        
    except (subprocess.TimeoutExpired, FileNotFoundError):
        logger.warning("WAV conversion failed", exc_info=True, extra={"event_type": "voice_profile", "details": json.dumps({"path": str(src_path)})})

    return None


# Request body for scanning a game directory
class ScanRequest(BaseModel):
    directory: str


# Request body for approving a game voice file as a voice profile
class ApproveRequest(BaseModel):
    index: int
    name: str
    existing_profile_id: int | None = None


# Request body for batch approving multiple clips
class BatchApproveRequest(BaseModel):
    indices: list[int]
    name: str
    existing_profile_id: int | None = None


# --- Wwise extractors ---

# Extracts .wem blobs from a Wwise .pck file
def _extract_pck(pck_path: str, output_dir: str) -> list[str]:
    extracted = []

    try:
        with open(pck_path, "rb") as f:
            magic = f.read(4)

            if magic != b"AKPK":
                return []
            
            f.seek(0)
            data = f.read()

        pos = 0
        wem_count = 0

        while pos < len(data) - 4:
            if data[pos:pos + 4] in (b"RIFF", b"RIFX"):
                try:
                    chunk_size = struct.unpack("<I", data[pos + 4:pos + 8])[0]
                    total_size = chunk_size + 8

                    if total_size > 1000 and total_size < len(data) - pos + 1:
                        wem_path = os.path.join(output_dir, f"{os.path.basename(pck_path)}_{wem_count:04d}.wem")

                        with open(wem_path, "wb") as out:
                            out.write(data[pos:pos + total_size])

                        extracted.append(wem_path)
                        wem_count += 1
                        pos += total_size
                        continue

                except (struct.error, IndexError):
                    pass

            pos += 1

    except Exception as e:
        logger.warning("Failed to extract PCK archive", extra={"event_type": "voice_profile", "details": json.dumps({"path": pck_path, "error": str(e)})})

    return extracted


# Extracts .wem blobs from a Wwise .bnk file
def _extract_bnk(bnk_path: str, output_dir: str) -> list[str]:
    extracted = []

    try:
        with open(bnk_path, "rb") as f:
            data = f.read()

        pos = 0
        didx_entries = []
        data_section = b""

        while pos < len(data) - 8:
            section_magic = data[pos:pos + 4]
            section_size = struct.unpack("<I", data[pos + 4:pos + 8])[0]
            section_data = data[pos + 8:pos + 8 + section_size]

            if section_magic == b"DIDX":
                entry_count = section_size // 12

                for i in range(entry_count):
                    off = i * 12
                    wem_id = struct.unpack("<I", section_data[off:off + 4])[0]
                    wem_offset = struct.unpack("<I", section_data[off + 4:off + 8])[0]
                    wem_size = struct.unpack("<I", section_data[off + 8:off + 12])[0]
                    didx_entries.append((wem_id, wem_offset, wem_size))

            elif section_magic == b"DATA":
                data_section = section_data

            pos += 8 + section_size

        for wem_id, wem_offset, wem_size in didx_entries:
            if wem_offset + wem_size <= len(data_section):
                wem_path = os.path.join(output_dir, f"{wem_id}.wem")

                with open(wem_path, "wb") as out:
                    out.write(data_section[wem_offset:wem_offset + wem_size])

                extracted.append(wem_path)

    except Exception as e:
        logger.warning("Failed to extract BNK archive", extra={"event_type": "voice_profile", "details": json.dumps({"path": bnk_path, "error": str(e)})})

    return extracted


# --- FMOD extractor ---

# Extracts all subsongs from an FSB file in one vgmstream-cli pass
def _extract_fsb(fsb_path: str, output_dir: str) -> list[str]:
    extracted = []

    try:
        base_name = os.path.splitext(os.path.basename(fsb_path))[0]
        out_pattern = os.path.join(output_dir, f"{base_name}_?s.wav")
        result = subprocess.run(
            ["vgmstream-cli", "-o", out_pattern, "-s", "1", "-S", "0", fsb_path],
            capture_output=True, timeout=600,
        )

        if result.returncode != 0:
            logger.warning("vgmstream-cli failed on FSB", extra={"event_type": "voice_profile", "details": json.dumps({"path": fsb_path, "stderr": (result.stderr[:200] if result.stderr else "")})})
            return []

        for fname in sorted(os.listdir(output_dir)):
            if fname.startswith(base_name) and fname.endswith(".wav"):
                extracted.append(os.path.join(output_dir, fname))

    except subprocess.TimeoutExpired:
        logger.warning("vgmstream-cli timed out extracting FSB", extra={"event_type": "voice_profile", "details": json.dumps({"path": fsb_path})})

    except FileNotFoundError:
        logger.warning("vgmstream-cli not found, cannot extract FSB", extra={"event_type": "voice_profile", "details": json.dumps({"path": fsb_path})})

    except Exception as e:
        logger.warning("Failed to extract FSB archive", extra={"event_type": "voice_profile", "details": json.dumps({"path": fsb_path, "error": str(e)})})

    return extracted


# --- CRI Middleware extractor ---

# Extracts audio from CRI .acb/.awb files
def _extract_cri(acb_path: str, output_dir: str) -> list[str]:
    extracted = []

    try:
        base_name = os.path.splitext(os.path.basename(acb_path))[0]
        out_pattern = os.path.join(output_dir, f"{base_name}_?s.wav")
        result = subprocess.run(
            ["vgmstream-cli", "-o", out_pattern, "-s", "1", "-S", "0", acb_path],
            capture_output=True, timeout=600,
        )

        if result.returncode == 0:
            for fname in sorted(os.listdir(output_dir)):
                if fname.startswith(base_name) and fname.endswith(".wav"):
                    extracted.append(os.path.join(output_dir, fname))

        else:
            logger.warning("vgmstream-cli failed on CRI", extra={"event_type": "voice_profile", "details": json.dumps({"path": acb_path})})

    except Exception as e:
        logger.warning("Failed to extract CRI archive", extra={"event_type": "voice_profile", "details": json.dumps({"path": acb_path, "error": str(e)})})
        
    return extracted


# --- Source Engine extractor ---

# Extracts audio files from a Source Engine .vpk archive
def _extract_vpk(vpk_path: str, output_dir: str) -> list[str]:
    extracted = []

    try:
        import vpk
        pak = vpk.open(vpk_path)

        for filepath in pak:
            ext = os.path.splitext(filepath)[1].lower()

            if ext in AUDIO_EXTENSIONS:
                out_path = os.path.join(output_dir, os.path.basename(filepath))
                pak_entry = pak[filepath]

                with open(out_path, "wb") as out:
                    out.write(pak_entry.read())

                extracted.append(out_path)

    except ImportError:
        logger.warning("vpk package not installed, cannot extract VPK", extra={"event_type": "voice_profile", "details": json.dumps({"path": vpk_path})})

    except Exception as e:
        logger.warning("Failed to extract VPK archive", extra={"event_type": "voice_profile", "details": json.dumps({"path": vpk_path, "error": str(e)})})

    return extracted


# --- Unity extractor ---

# Extracts audio clips from Unity .assets or .bundle files
def _extract_unity(asset_path: str, output_dir: str) -> list[str]:
    extracted = []

    try:
        import UnityPy
        env = UnityPy.load(asset_path)

        for obj in env.objects:
            if obj.type.name == "AudioClip":
                clip = obj.read()

                for name, data in clip.samples.items():
                    out_path = os.path.join(output_dir, f"{name}.wav")

                    with open(out_path, "wb") as out:
                        out.write(data)

                    extracted.append(out_path)

    except ImportError:
        logger.warning("UnityPy not installed, cannot extract Unity asset", extra={"event_type": "voice_profile", "details": json.dumps({"path": asset_path})})

    except Exception as e:
        logger.warning("Failed to extract Unity asset", extra={"event_type": "voice_profile", "details": json.dumps({"path": asset_path, "error": str(e)})})

    return extracted


# --- Bethesda extractor ---

# Extracts voice files from Bethesda .bsa/.ba2 archives
def _extract_bethesda(archive_path: str, output_dir: str) -> list[str]:
    extracted = []

    try:
        from bethesda_structs.archive import BSAArchive
        archive = BSAArchive.parse_file(archive_path)

        for filepath, data in archive.iter_files():
            filepath_str = str(filepath)
            ext = os.path.splitext(filepath_str)[1].lower()

            if ext in (".wav", ".fuz", ".xwm", ".lip"):
                if ext == ".lip":
                    continue
                
                safe_name = os.path.basename(filepath_str)
                out_path = os.path.join(output_dir, safe_name)

                if ext == ".fuz":
                    if len(data) > 12 and data[:4] == b"FUZE":
                        lip_size = struct.unpack("<I", data[8:12])[0]
                        xwm_data = data[12 + lip_size:]
                        out_path = out_path.rsplit(".", 1)[0] + ".xwm"

                        with open(out_path, "wb") as out:
                            out.write(xwm_data)

                    else:
                        with open(out_path, "wb") as out:
                            out.write(data)

                else:
                    with open(out_path, "wb") as out:
                        out.write(data)

                extracted.append(out_path)

    except ImportError:
        logger.warning("bethesda-structs not installed, cannot extract Bethesda archive", extra={"event_type": "voice_profile", "details": json.dumps({"path": archive_path})})

    except Exception as e:
        logger.warning("Failed to extract Bethesda archive", extra={"event_type": "voice_profile", "details": json.dumps({"path": archive_path, "error": str(e)})})

    return extracted


# --- CryEngine / ZIP-based .pak extractor ---

# Extracts audio from CryEngine .pak files (ZIP format with Wwise audio inside)
def _extract_pak_zip(pak_path: str, output_dir: str) -> list[str]:
    extracted = []

    try:
        if not zipfile.is_zipfile(pak_path):
            return []
        
        with zipfile.ZipFile(pak_path, "r") as zf:
            for info in zf.infolist():
                ext = os.path.splitext(info.filename)[1].lower()

                if ext in AUDIO_EXTENSIONS or ext in (".wem", ".bnk", ".ogg"):
                    safe_name = os.path.basename(info.filename)

                    if not safe_name:
                        continue

                    out_path = os.path.join(output_dir, safe_name)

                    with zf.open(info) as src, open(out_path, "wb") as dst:
                        dst.write(src.read())
                        
                    extracted.append(out_path)

    except Exception as e:
        logger.warning("Failed to extract PAK/ZIP archive", extra={"event_type": "voice_profile", "details": json.dumps({"path": pak_path, "error": str(e)})})

    return extracted


# --- Unreal Engine .pak extractor ---

# Extracts audio from Unreal Engine .pak files using repak
def _extract_unreal_pak(pak_path: str, output_dir: str) -> list[str]:
    extracted = []

    try:
        import repak
        pak = repak.PakReader(pak_path)
        mount_point = pak.mount_point()

        for entry_path in pak.files():
            ext = os.path.splitext(entry_path)[1].lower()

            if ext in AUDIO_EXTENSIONS or ext in (".wem", ".bnk", ".ogg", ".opus"):
                data = pak.read(entry_path)
                safe_name = os.path.basename(entry_path)

                if not safe_name:
                    continue

                out_path = os.path.join(output_dir, safe_name)

                with open(out_path, "wb") as out:
                    out.write(data)

                extracted.append(out_path)

    except ImportError:
        logger.warning("repak not installed, cannot extract Unreal PAK", extra={"event_type": "voice_profile", "details": json.dumps({"path": pak_path})})

    except Exception:
        pass

    return extracted


# Extracts audio from .pak files — tries ZIP (CryEngine) first, then Unreal
def _extract_pak(pak_path: str, output_dir: str) -> list[str]:
    if zipfile.is_zipfile(pak_path):
        return _extract_pak_zip(pak_path, output_dir)
    
    return _extract_unreal_pak(pak_path, output_dir)


# --- Generic vgmstream fallback ---

# Attempts to extract any file vgmstream supports via subsong iteration
def _extract_vgmstream_generic(file_path: str, output_dir: str) -> list[str]:
    extracted = []

    try:
        base_name = os.path.splitext(os.path.basename(file_path))[0]
        out_pattern = os.path.join(output_dir, f"{base_name}_?s.wav")
        result = subprocess.run(
            ["vgmstream-cli", "-o", out_pattern, "-s", "1", "-S", "0", file_path],
            capture_output=True, timeout=600,
        )

        if result.returncode == 0:
            for fname in sorted(os.listdir(output_dir)):
                if fname.startswith(base_name) and fname.endswith(".wav"):
                    extracted.append(os.path.join(output_dir, fname))

    except Exception as e:
        logger.warning("vgmstream generic extraction failed", extra={"event_type": "voice_profile", "details": json.dumps({"path": file_path, "error": str(e)})})

    return extracted


# Routes extraction to the right handler based on file extension
def _extract_container(full_path: str, ext: str, output_dir: str) -> list[str]:
    if ext == ".fsb":
        return _extract_fsb(full_path, output_dir)
    
    elif ext == ".pck":
        return _extract_pck(full_path, output_dir)
    
    elif ext == ".bnk":
        return _extract_bnk(full_path, output_dir)
    
    elif ext == ".wem":
        dest = os.path.join(output_dir, os.path.basename(full_path))
        shutil.copy2(full_path, dest)
        return [dest]
    
    elif ext in (".acb", ".awb"):
        return _extract_cri(full_path, output_dir)
    
    elif ext == ".vpk":
        return _extract_vpk(full_path, output_dir)
    
    elif ext in (".assets", ".bundle"):
        return _extract_unity(full_path, output_dir)
    
    elif ext in (".bsa", ".ba2"):
        return _extract_bethesda(full_path, output_dir)
    
    elif ext == ".pak":
        return _extract_pak(full_path, output_dir)
    
    else:
        return _extract_vgmstream_generic(full_path, output_dir)


# Scans a directory, extracts all packed audio, and builds a searchable index
@router.post("/scan")
async def scan_directory(
    body: ScanRequest,
    _user: User = Depends(get_current_user),
):
    global _clip_index, _sources, _extract_dir, _scan_in_progress, _scan_progress

    if _scan_in_progress:
        raise HTTPException(status_code=409, detail="Scan already in progress")

    real_dir = os.path.realpath(body.directory)

    if not os.path.isdir(real_dir):
        raise HTTPException(status_code=400, detail=f"Directory not found: {body.directory}")

    logger.info("Game voice scan requested", extra={"event_type": "voice_profile", "details": json.dumps({"directory": real_dir})})

    import asyncio
    import soundfile as sf

    if _extract_dir and os.path.isdir(_extract_dir):
        shutil.rmtree(_extract_dir, ignore_errors=True)

    _extract_dir = tempfile.mkdtemp(prefix="game_audio_")
    _scan_in_progress = True
    _scan_progress = {"current": "Scanning directory...", "containers_done": 0, "containers_total": 0, "clips_found": 0}

    def _scan():
        clips = []
        sources = []
        packed_files = []
        seen_durations: set[tuple] = set()

        for root, _dirs, files in os.walk(body.directory):
            for fname in sorted(files):
                ext = os.path.splitext(fname)[1].lower()
                full_path = os.path.join(root, fname)
                rel_path = os.path.relpath(full_path, body.directory)

                if ext in AUDIO_EXTENSIONS:
                    try:
                        info = sf.info(full_path)
                        duration = round(info.duration, 2)

                    except Exception:
                        duration = None

                    clips.append({
                        "path": full_path,
                        "filename": fname,
                        "relative_path": rel_path,
                        "parent_folder": os.path.basename(root),
                        "duration_seconds": duration,
                        "source": "Loose files",
                    })

                elif ext in PACKED_EXTENSIONS:
                    if not _is_non_english(rel_path):
                        packed_files.append((full_path, rel_path, ext))

        def _pack_priority(item):
            path_lower = item[0].lower()
            name_lower = os.path.basename(path_lower)

            if any(k in path_lower for k in ("dialog", "voice", "speech", "cinematic")):
                return 0
            
            if any(k in path_lower for k in ("english", "english(us)")):
                return 1
            
            if "sfx" in name_lower or "sfxbank" in name_lower or "sfxstream" in name_lower:
                return 9
            
            return 5

        packed_files.sort(key=_pack_priority)
        _scan_progress["containers_total"] = len(packed_files)

        for ci, (full_path, rel_path, ext) in enumerate(packed_files):
            container_name = os.path.splitext(os.path.basename(full_path))[0]
            parent_dir = os.path.basename(os.path.dirname(full_path))
            source_label = f"{parent_dir}/{container_name}{ext}"
            _scan_progress["current"] = f"Extracting {source_label}..."
            _scan_progress["containers_done"] = ci

            unique_name = f"{parent_dir}_{container_name}"
            extract_subdir = os.path.join(_extract_dir, unique_name)
            os.makedirs(extract_subdir, exist_ok=True)

            extracted = _extract_container(full_path, ext, extract_subdir)

            converted = []

            for ep in extracted:
                if ep.endswith(".wav"):
                    converted.append(ep)

                elif ep.endswith(".wem") or ep.endswith(".xwm"):
                    wav = _convert_to_wav(ep)

                    if wav:
                        converted.append(wav)

                elif ep.endswith((".ogg", ".mp3", ".flac")):
                    converted.append(ep)

                else:
                    wav = _convert_to_wav(ep)

                    if wav:
                        converted.append(wav)

            clip_count = 0

            for ep in converted:
                try:
                    info = sf.info(ep)
                    duration = round(info.duration, 2)

                except Exception:
                    try:

                        os.unlink(ep)

                    except OSError:
                        pass

                    continue

                if duration < 1.0:
                    try:
                        os.unlink(ep)

                    except OSError:
                        pass

                    continue

                file_size = os.path.getsize(ep)
                dedup_key = (file_size, round(duration, 1))

                if dedup_key in seen_durations:
                    try:
                        os.unlink(ep)

                    except OSError:
                        pass

                    continue

                seen_durations.add(dedup_key)

                clips.append({
                    "path": ep,
                    "filename": os.path.basename(ep),
                    "relative_path": f"{rel_path} → {os.path.basename(ep)}",
                    "parent_folder": unique_name,
                    "duration_seconds": duration,
                    "source": source_label,
                })
                clip_count += 1

            if clip_count > 0:
                sources.append({"name": source_label, "clip_count": clip_count, "type": ext.lstrip(".")})

            _scan_progress["clips_found"] = len(clips)

        _scan_progress["containers_done"] = len(packed_files)

        if any(c["source"] == "Loose files" for c in clips):
            loose_count = sum(1 for c in clips if c["source"] == "Loose files")
            sources.insert(0, {"name": "Loose files", "clip_count": loose_count, "type": "mixed"})

        return clips, sources

    try:
        _clip_index, _sources = await asyncio.to_thread(_scan)

    finally:
        _scan_in_progress = False

    return {
        "total_clips": len(_clip_index),
        "sources": _sources,
    }


# Returns current scan progress
@router.get("/scan/progress")
async def scan_progress(
    _user: User = Depends(get_current_user),
):
    return {
        "in_progress": _scan_in_progress,
        **_scan_progress,
    }


# Returns the list of audio sources from the last scan
@router.get("/sources")
async def list_sources(
    _user: User = Depends(get_current_user),
):
    return {"sources": _sources, "total_clips": len(_clip_index)}


# Cleans up extracted audio files and resets the index
@router.post("/cleanup")
async def cleanup_extracts(
    _user: User = Depends(get_current_user),
):
    global _clip_index, _sources, _extract_dir

    if _scan_in_progress:
        return {"cleaned": False, "reason": "Scan in progress"}

    if _extract_dir and os.path.isdir(_extract_dir):
        shutil.rmtree(_extract_dir, ignore_errors=True)

    _clip_index = []
    _sources = []
    _extract_dir = None

    return {"cleaned": True}


# Searches and paginates the extracted clip index
@router.get("/search")
async def search_clips(
    _user: User = Depends(get_current_user),
    q: str = Query("", description="Search filename"),
    source: str = Query("", description="Filter by source container"),
    min_duration: float = Query(0, description="Minimum duration in seconds"),
    max_duration: float = Query(0, description="Maximum duration (0 = no limit)"),
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200),
):
    filtered = _clip_index

    if source:
        filtered = [c for c in filtered if c["source"] == source]

    if q:
        q_lower = q.lower()
        filtered = [c for c in filtered if q_lower in c["filename"].lower() or q_lower in c["relative_path"].lower()]

    if min_duration > 0:
        filtered = [c for c in filtered if c["duration_seconds"] is not None and c["duration_seconds"] >= min_duration]

    if max_duration > 0:
        filtered = [c for c in filtered if c["duration_seconds"] is not None and c["duration_seconds"] <= max_duration]

    total = len(filtered)
    start = (page - 1) * page_size
    end = start + page_size
    page_clips = filtered[start:end]

    results = []

    for clip in page_clips:
        idx = _clip_index.index(clip)
        results.append({**clip, "index": idx})

    return {
        "total": total,
        "page": page,
        "page_size": page_size,
        "total_pages": (total + page_size - 1) // page_size if total > 0 else 0,
        "clips": results,
    }


# Streams a game voice file for preview playback
@router.get("/preview/{index}")
async def preview_file(
    index: int,
    _user: User = Depends(get_current_user),
):
    if index < 0 or index >= len(_clip_index):
        raise HTTPException(status_code=404, detail="File index out of range")

    file_info = _clip_index[index]
    path = file_info["path"]

    if not os.path.isfile(path):
        raise HTTPException(status_code=404, detail="File not found on disk")

    ext = os.path.splitext(path)[1].lower()
    media_types = {
        ".wav": "audio/wav",
        ".mp3": "audio/mpeg",
        ".ogg": "audio/ogg",
        ".flac": "audio/flac",
    }

    return FileResponse(path, media_type=media_types.get(ext, "application/octet-stream"))


# Approves a game voice file as a new or existing voice profile
@router.post("/approve")
async def approve_file(
    body: ApproveRequest,
    _user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    if body.index < 0 or body.index >= len(_clip_index):
        raise HTTPException(status_code=400, detail="File index out of range")

    file_info = _clip_index[body.index]
    path = file_info["path"]

    if not os.path.isfile(path):
        raise HTTPException(status_code=400, detail="File not found on disk")

    with open(path, "rb") as f:
        file_bytes = f.read()

    if body.existing_profile_id:
        from backend.services.voice_profile_service import add_clip_to_profile

        try:
            profile = await add_clip_to_profile(db, body.existing_profile_id, file_bytes, file_info["filename"])

        except ValueError as e:
            raise HTTPException(status_code=400, detail=str(e))
        
    else:
        from backend.services.voice_profile_service import upload_reference_clip
        profile = await upload_reference_clip(db, body.name, file_bytes, file_info["filename"])

    await db.commit()
    return profile


# Approves multiple game voice files as a new or existing voice profile
@router.post("/approve-batch")
async def approve_batch(
    body: BatchApproveRequest,
    _user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    from backend.services.voice_profile_service import add_clip_to_profile, upload_reference_clip

    if not body.indices:
        raise HTTPException(status_code=400, detail="No clips selected")

    for idx in body.indices:
        if idx < 0 or idx >= len(_clip_index):
            raise HTTPException(status_code=400, detail=f"File index {idx} out of range")
        
        if not os.path.isfile(_clip_index[idx]["path"]):
            raise HTTPException(status_code=400, detail=f"File not found: {_clip_index[idx]['filename']}")

    profile_id = body.existing_profile_id
    profile = None

    for i, idx in enumerate(body.indices):
        file_info = _clip_index[idx]

        with open(file_info["path"], "rb") as f:
            file_bytes = f.read()

        if i == 0 and not profile_id:
            profile = await upload_reference_clip(db, body.name, file_bytes, file_info["filename"])
            profile_id = profile["id"]

        else:
            try:
                profile = await add_clip_to_profile(db, profile_id, file_bytes, file_info["filename"])

            except ValueError as e:
                raise HTTPException(status_code=400, detail=str(e))

    await db.commit()
    return {"profile_id": profile_id, "clips_added": len(body.indices)}
