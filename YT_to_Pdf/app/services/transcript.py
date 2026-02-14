import re
from typing import Any, Dict, Iterable

import requests
from youtube_transcript_api import YouTubeTranscriptApi
from youtube_transcript_api._errors import TranscriptsDisabled, NoTranscriptFound, VideoUnavailable


YOUTUBE_ID_PATTERNS = [
    r"(?:v=)([0-9A-Za-z_-]{11})",
    r"(?:youtu\.be/)([0-9A-Za-z_-]{11})",
    r"(?:shorts/)([0-9A-Za-z_-]{11})",
]


def extract_video_id(url: str) -> str:
    for pattern in YOUTUBE_ID_PATTERNS:
        match = re.search(pattern, url)
        if match:
            return match.group(1)
    raise ValueError("Invalid YouTube URL")


def fetch_video_metadata(url: str) -> Dict[str, str]:
    oembed_url = "https://www.youtube.com/oembed"
    response = requests.get(oembed_url, params={"url": url, "format": "json"}, timeout=15)
    response.raise_for_status()
    data = response.json()
    return {
        "title": data.get("title", "Untitled Video"),
        "author": data.get("author_name", "Unknown"),
        "thumbnail_url": data.get("thumbnail_url", ""),
    }


def _snippet_text(item: Any) -> str:
    if isinstance(item, dict):
        return str(item.get("text", ""))
    return str(getattr(item, "text", ""))


def _pick_transcript_items(transcript_items: Iterable[Any], max_chars: int = 24000) -> str:
    text = []
    total = 0
    for item in transcript_items:
        chunk = _snippet_text(item).replace("\n", " ").strip()
        if not chunk:
            continue
        chunk_len = len(chunk) + 1
        if total + chunk_len > max_chars:
            break
        text.append(chunk)
        total += chunk_len
    return " ".join(text)


def fetch_transcript(url: str) -> str:
    video_id = extract_video_id(url)
    try:
        transcript_list = YouTubeTranscriptApi().list(video_id)
        transcript = None
        for lang in ("en", "en-US", "en-GB"):
            try:
                transcript = transcript_list.find_transcript([lang])
                break
            except NoTranscriptFound:
                continue
        if transcript is None:
            for candidate in transcript_list:
                transcript = candidate
                break
        if transcript is None:
            raise RuntimeError("No transcript is available for this video")
        transcript_items = transcript.fetch()
        return _pick_transcript_items(transcript_items)
    except (TranscriptsDisabled, NoTranscriptFound, VideoUnavailable) as exc:
        raise RuntimeError("No transcript is available for this video") from exc
