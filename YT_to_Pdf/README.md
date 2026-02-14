# YouTube to Learning PDF

Turn a YouTube video into a clean, structured, beginner-friendly PDF guide.

Pipeline:
`URL -> transcript -> topic detection -> layered summary -> infographic generation -> styled PDF download`

## Highlights
- YouTube URL input with form-based UX.
- Automatic transcript extraction from YouTube captions.
- Better topic quality using a dedicated topic-detection pass.
- Layered teaching output per topic:
  - simple explanation
  - step-by-step
  - real-life example
  - analogy
  - technical-but-simple view
  - key takeaways
- Reading-level rewrite pass (default: Level 0).
- Auto infographic generation:
  - flow/process chart
  - comparison chart
  - timeline (only when relevant)
- Styled PDF output with:
  - cover info (title/source/thumbnail/url)
  - quick overview
  - main summary
  - topic-by-topic breakdown
  - visual explanations section
  - final recap
  - glossary
  - page numbers

## Models Used (Groq)
- `openai/gpt-oss-120b`
  - topic detection
  - structured layered summary generation
- `llama-3.3-70b-versatile`
  - reading-level rewrite
  - JSON repair fallback (when model output is malformed)

## Frontend
- Responsive, modern UI (`HTML + CSS + vanilla JS`).
- Inputs:
  - `summary_length`: short / medium / deep
  - `explanation_emphasis`: balanced / simple_first / step_by_step / real_life_examples / technical_simplified
  - `reading_level`: level_0 / level_1
- Async submit flow:
  - loading state + progress indicator
  - inline error handling
  - automatic PDF download

## Backend
- `FastAPI` app with:
  - `GET /` UI
  - `POST /generate` PDF generation endpoint
- Services:
  - `transcript.py`: YouTube metadata + transcript extraction
  - `summarizer.py`: topic pass, layered summary pass, rewrite pass, JSON robustness
  - `pdf_builder.py`: ReportLab PDF and vector visual rendering

## Reliability Improvements Already Added
- Transcript parser supports both dict and typed snippet objects.
- PDF image handling fixed to use file-like streams (`BytesIO`) correctly.
- LLM JSON parsing hardened with:
  - JSON block extraction
  - normalization of common malformed patterns
  - one-shot model-based JSON repair fallback

## Project Structure
```text
app/
  main.py
  config.py
  templates/
    index.html
  static/
    styles.css
    app.js
  services/
    transcript.py
    summarizer.py
    pdf_builder.py
requirements.txt
README.md
```

## Setup
1. Install dependencies:
```bash
pip install -r requirements.txt
```

2. Add API key in `.env` (project root):
```env
GROQ_API_KEY=your_key_here
```

3. Run:
```bash
uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

4. Open:
`http://127.0.0.1:8000`

## Usage
1. Paste YouTube URL.
2. Pick summary length, emphasis, and reading level.
3. Click `Generate and Download PDF`.
4. Wait for processing.
5. PDF downloads automatically.

## Known Limits
- If captions are unavailable for the video, transcript extraction may fail.
- Very long transcripts can increase generation time.
- Visuals are auto-generated from summary structure; they are educational diagrams, not video screenshots.

## Troubleshooting
- `400` with JSON parse-like errors:
  - already mitigated with JSON repair fallback; retry once
  - if repeatable on one URL, share the new `detail` message
- `No transcript is available for this video`:
  - use a video with captions enabled
- Empty/weak output:
  - try `deep` summary length
  - switch emphasis to `step_by_step` or `balanced`

## Security Note
- Keep `GROQ_API_KEY` in `.env` only.
- Rotate any key that was shared in logs/chat.

## Next Suggested Phase
- Background jobs + real server-side progress API (`/jobs`) for true live progress and retries.
