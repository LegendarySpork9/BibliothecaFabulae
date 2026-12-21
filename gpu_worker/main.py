# Load libraries
import base64
import logging
import os

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import Response
from pydantic import BaseModel

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(title="BibliothecaFabulae GPU Worker", version="1.0.0")

API_KEY = os.environ.get("API_KEY", "")


# Validates the API key on all requests except /health
@app.middleware("http")
async def check_api_key(request: Request, call_next):
    if API_KEY and request.url.path != "/health":
        provided = request.headers.get("X-API-Key", "")

        if provided != API_KEY:
            return Response(status_code=401, content="Invalid API key")

    return await call_next(request)


# Returns worker health status including GPU and model info
@app.get("/health")
async def health():
    from tts_engine import get_engine_status

    status = get_engine_status()
    return {
        "status": "online",
        **status,
    }


# Returns the current XTTS model loading and GPU status
@app.get("/model-status")
async def model_status():
    from tts_engine import get_engine_status

    return get_engine_status()


# Optional XTTS inference parameters for voice synthesis
class InferenceParams(BaseModel):
    temperature: float | None = None
    repetition_penalty: float | None = None
    top_k: int | None = None
    top_p: float | None = None
    speed: float | None = None


# Request body for single paragraph synthesis
class SynthesizeRequest(BaseModel):
    text: str
    reference_clip: str | None = None
    reference_clips: list[str] | None = None
    language: str = "en"
    inference_params: InferenceParams | None = None


# Single paragraph entry for batch synthesis requests
class BatchParagraph(BaseModel):
    index: int
    text: str


# Request body for multi-paragraph batch synthesis
class SynthesizeBatchRequest(BaseModel):
    paragraphs: list[BatchParagraph]
    reference_clip: str | None = None
    reference_clips: list[str] | None = None
    language: str = "en"
    inference_params: InferenceParams | None = None


# Synthesizes a single paragraph of text using XTTS voice cloning
@app.post("/synthesize")
async def synthesize(body: SynthesizeRequest):
    from tts_engine import synthesize_text

    try:
        if body.reference_clips:
            ref_bytes_list = [base64.b64decode(c) for c in body.reference_clips]

        elif body.reference_clip:
            ref_bytes_list = [base64.b64decode(body.reference_clip)]

        else:
            raise HTTPException(status_code=400, detail="No reference clip provided")
        
    except HTTPException:
        raise

    except Exception:
        raise HTTPException(status_code=400, detail="Invalid base64 reference clip")

    params = body.inference_params.model_dump(exclude_none=True) if body.inference_params else {}

    try:
        audio_bytes = await synthesize_text(body.text, ref_bytes_list, body.language, params)

    except Exception as e:
        logger.exception("Synthesis failed")
        raise HTTPException(status_code=500, detail=str(e)[:500])

    return Response(content=audio_bytes, media_type="audio/mpeg")


# Synthesizes multiple paragraphs in sequence, returning base64 audio for each
@app.post("/synthesize-batch")
async def synthesize_batch(body: SynthesizeBatchRequest):
    from tts_engine import synthesize_text

    try:
        if body.reference_clips:
            ref_bytes_list = [base64.b64decode(c) for c in body.reference_clips]

        elif body.reference_clip:
            ref_bytes_list = [base64.b64decode(body.reference_clip)]

        else:
            raise HTTPException(status_code=400, detail="No reference clip provided")
        
    except HTTPException:
        raise

    except Exception:
        raise HTTPException(status_code=400, detail="Invalid base64 reference clip")

    params = body.inference_params.model_dump(exclude_none=True) if body.inference_params else {}
    results = []

    for para in body.paragraphs:
        try:
            audio_bytes = await synthesize_text(para.text, ref_bytes_list, body.language, params)
            results.append({
                "index": para.index,
                "audio": base64.b64encode(audio_bytes).decode("ascii"),
            })
            
        except Exception as e:
            logger.warning("Synthesis failed for paragraph %d: %s", para.index, e)
            results.append({
                "index": para.index,
                "audio": None,
                "error": str(e)[:200],
            })

    return {"results": results}
