from io import BytesIO
from pathlib import Path

from fastapi import FastAPI, Form, HTTPException, Request
from fastapi.responses import HTMLResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from app.services.pdf_builder import build_pdf
from app.services.summarizer import SummaryService
from app.services.transcript import fetch_transcript, fetch_video_metadata


app = FastAPI(title="YouTube to PDF MVP")
templates = Jinja2Templates(directory=str(Path(__file__).parent / "templates"))
app.mount("/static", StaticFiles(directory=str(Path(__file__).parent / "static")), name="static")


@app.get("/", response_class=HTMLResponse)
def home(request: Request):
    return templates.TemplateResponse("index.html", {"request": request, "error": None})


@app.post("/generate")
def generate_pdf(
    youtube_url: str = Form(...),
    summary_length: str = Form("medium"),
    explanation_emphasis: str = Form("balanced"),
    reading_level: str = Form("level_0"),
):
    try:
        metadata = fetch_video_metadata(youtube_url)
        transcript = fetch_transcript(youtube_url)
        summary_service = SummaryService()
        summary = summary_service.build_layered_summary(
            video_title=metadata["title"],
            transcript=transcript,
            depth=summary_length,
            explanation_emphasis=explanation_emphasis,
            reading_level=reading_level,
        )
        video_payload = {
            "title": metadata["title"],
            "author": metadata["author"],
            "thumbnail_url": metadata["thumbnail_url"],
            "url": youtube_url,
        }
        pdf_bytes = build_pdf(video_payload, summary)
        safe_name = "".join(c for c in metadata["title"] if c.isalnum() or c in (" ", "_", "-")).strip()
        file_name = f"{safe_name[:60] or 'youtube-summary'}.pdf"
        return StreamingResponse(
            BytesIO(pdf_bytes),
            media_type="application/pdf",
            headers={"Content-Disposition": f'attachment; filename="{file_name}"'},
        )
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
