import os
import uuid
import shutil
import subprocess
from pathlib import Path

import requests
from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from pydantic import BaseModel
from dotenv import load_dotenv

load_dotenv()


# ==========
# Config
# ==========
GROQ_API_KEY = os.getenv("GROQ_API_KEY", "")
GROQ_BASE_URL = os.getenv("GROQ_BASE_URL", "https://api.groq.com/openai/v1")

UPLOAD_DIR = Path("temp_uploads").resolve()
OUTPUT_DIR = Path("temp_outputs").resolve()

UPLOAD_DIR.mkdir(exist_ok=True)
OUTPUT_DIR.mkdir(exist_ok=True)


app = FastAPI(title="Caption App API (v1)")

# CORS for local dev (React dev server)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ==========
# Helpers
# ==========

def run_cmd(cmd: list[str], cwd: str | None = None) -> None:
    try:
        subprocess.run(
            cmd,
            check=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            cwd=cwd,
        )
    except subprocess.CalledProcessError as e:
        raise HTTPException(
            status_code=500,
            detail=f"Command failed: {' '.join(cmd)}\n\n{e.stderr.decode(errors='ignore')}",
        )



def extract_audio(video_path: Path, audio_path: Path) -> None:
    # WAV is simple and broadly supported
    cmd = [
        "ffmpeg", "-y",
        "-i", str(video_path),
        "-vn",
        "-ac", "1",
        "-ar", "16000",
        str(audio_path),
    ]
    run_cmd(cmd)

def get_video_duration_seconds(video_path: Path) -> float:
    # Uses ffprobe to get duration in seconds
    cmd = [
        "ffprobe",
        "-v", "error",
        "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1",
        str(video_path),
    ]
    try:
        p = subprocess.run(cmd, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        return float(p.stdout.decode().strip())
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to read duration via ffprobe: {e}")

def srt_timestamp(seconds: float) -> str:
    # format: HH:MM:SS,mmm
    if seconds < 0:
        seconds = 0.0
    ms_total = int(round(seconds * 1000))
    ms = ms_total % 1000
    s_total = ms_total // 1000
    s = s_total % 60
    m_total = s_total // 60
    m = m_total % 60
    h = m_total // 60
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"

def write_single_block_srt(text: str, duration: float, srt_path: Path) -> None:
    # v1 simplification: one subtitle covering the full video
    start = srt_timestamp(0.0)
    end = srt_timestamp(max(0.5, duration))
    safe_text = (text or "").strip().replace("\r\n", "\n").replace("\r", "\n")
    if not safe_text:
        safe_text = "(no captions)"

    srt = f"1\n{start} --> {end}\n{safe_text}\n"
    srt_path.write_text(srt, encoding="utf-8")


def burn_subtitles(video_path: Path, srt_path: Path, out_path: Path) -> None:
    # Ensure output directory exists
    out_path.parent.mkdir(parents=True, exist_ok=True)

    video_abs = str(video_path.resolve())
    out_abs = str(out_path.resolve())

    # We will run ffmpeg INSIDE the temp_outputs directory
    # and refer to the subtitle file by NAME ONLY
    workdir = srt_path.parent.resolve()
    srt_name = srt_path.name

    cmd = [
        "ffmpeg", "-y",
        "-i", video_abs,
        "-vf", f"subtitles={srt_name}",
        "-c:a", "copy",
        out_abs,
    ]

    run_cmd(cmd, cwd=str(workdir))




def groq_transcribe(audio_path: Path) -> str:
    if not GROQ_API_KEY:
        raise HTTPException(status_code=500, detail="Missing GROQ_API_KEY environment variable.")

    url = f"{GROQ_BASE_URL}/audio/transcriptions"
    headers = {"Authorization": f"Bearer {GROQ_API_KEY}"}

    # OpenAI-compatible multipart
    with audio_path.open("rb") as f:
        files = {"file": (audio_path.name, f, "audio/wav")}
        data = {
            "model": "whisper-large-v3-turbo",
            # v1: plain text output; later you can request verbose_json for segments
            "response_format": "json",
        }
        r = requests.post(url, headers=headers, files=files, data=data, timeout=120)

    if r.status_code >= 400:
        raise HTTPException(status_code=502, detail=f"Groq transcription error: {r.status_code} {r.text}")

    payload = r.json()
    # Typically {"text": "..."} in json response
    text = payload.get("text")
    if not isinstance(text, str):
        raise HTTPException(status_code=502, detail=f"Unexpected Groq response: {payload}")
    return text

# ==========
# API models
# ==========

class RenderRequest(BaseModel):
    video_id: str
    captions_text: str

# ==========
# Routes
# ==========

@app.get("/health")
def health():
    return {"ok": True}

@app.post("/transcribe")
def transcribe(video: UploadFile = File(...)):
    """
    v1:
    - Save uploaded video
    - Extract audio
    - Send audio to Groq whisper-large-v3-turbo
    - Return { video_id, text }
    """
    video_id = uuid.uuid4().hex
    video_path = UPLOAD_DIR / f"{video_id}_{video.filename}"
    audio_path = UPLOAD_DIR / f"{video_id}.wav"

    # Save upload
    with video_path.open("wb") as f:
        shutil.copyfileobj(video.file, f)

    # Extract + transcribe
    
    extract_audio(video_path, audio_path)
    text = groq_transcribe(audio_path)

    return {"video_id": video_id, "text": text}

@app.post("/render")
def render(req: RenderRequest):
    """
    v1:
    - Make a single-block SRT for the whole video duration using captions_text
    - Burn into video via ffmpeg
    - Return the rendered mp4 for download
    """
    # Find the uploaded video by prefix
    matches = list(UPLOAD_DIR.glob(f"{req.video_id}_*"))
    if not matches:
        raise HTTPException(status_code=404, detail="Video not found. Please transcribe again.")
    video_path = matches[0]

    duration = get_video_duration_seconds(video_path)
    srt_path = OUTPUT_DIR / f"{req.video_id}.srt"
    out_path = OUTPUT_DIR / f"{req.video_id}_captioned.mp4"

    write_single_block_srt(req.captions_text, duration, srt_path)
    burn_subtitles(video_path, srt_path, out_path)

    return FileResponse(
        path=str(out_path),
        media_type="video/mp4",
        filename="captioned.mp4",
    )
