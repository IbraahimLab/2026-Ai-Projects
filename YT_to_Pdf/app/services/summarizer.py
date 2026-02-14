import json
import re
from typing import Any, Dict, List

from groq import Groq

from app.config import settings


STOPWORDS = {
    "a",
    "an",
    "and",
    "are",
    "as",
    "at",
    "be",
    "by",
    "for",
    "from",
    "has",
    "he",
    "in",
    "is",
    "it",
    "its",
    "of",
    "on",
    "that",
    "the",
    "to",
    "was",
    "were",
    "will",
    "with",
    "you",
    "your",
}

TIMELINE_HINTS = {
    "history",
    "timeline",
    "evolution",
    "roadmap",
    "milestone",
    "phase",
    "stage",
    "before",
    "after",
    "next",
    "then",
    "first",
    "second",
    "third",
    "finally",
}


def _extract_json_block(raw_text: str) -> str:
    text = raw_text.strip()
    code_match = re.search(r"```(?:json)?\s*(.*?)```", text, flags=re.DOTALL | re.IGNORECASE)
    if code_match:
        text = code_match.group(1).strip()
    start = text.find("{")
    end = text.rfind("}")
    if start != -1 and end != -1 and end > start:
        return text[start : end + 1]
    return text


def _single_quote_value_to_double(match: re.Match) -> str:
    value = match.group(1).replace('"', '\\"')
    return f': "{value}"'


def _normalize_json_like(raw_text: str) -> str:
    text = raw_text
    text = text.replace("“", '"').replace("”", '"').replace("‘", "'").replace("’", "'")
    text = re.sub(r"//.*?$", "", text, flags=re.MULTILINE)
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.DOTALL)
    text = re.sub(r",\s*([}\]])", r"\1", text)
    text = re.sub(
        r"([{,]\s*)([A-Za-z_][A-Za-z0-9_\- ]*)\s*:",
        lambda m: f'{m.group(1)}"{m.group(2).strip()}":',
        text,
    )
    text = re.sub(r"([{,]\s*)'([^'\\]+)'\s*:", r'\1"\2":', text)
    text = re.sub(r":\s*'([^'\\]*(?:\\.[^'\\]*)*)'", _single_quote_value_to_double, text)
    return text


def _extract_json(raw_text: str) -> Dict[str, Any]:
    candidate = _extract_json_block(raw_text)
    if not candidate.strip():
        raise ValueError("Model output is empty")
    try:
        parsed = json.loads(candidate)
    except json.JSONDecodeError:
        normalized = _normalize_json_like(candidate)
        parsed = json.loads(normalized)

    if not isinstance(parsed, dict):
        raise ValueError("Model output must be a JSON object")
    return parsed


def _as_list_of_str(value: Any, max_items: int = 8) -> List[str]:
    if not isinstance(value, list):
        return []
    out: List[str] = []
    for item in value:
        text = str(item).strip()
        if text:
            out.append(text)
        if len(out) >= max_items:
            break
    return out


def _split_sentences(text: str, max_items: int = 3) -> List[str]:
    parts = [p.strip() for p in re.split(r"(?<=[.!?])\s+", str(text)) if p.strip()]
    if not parts:
        if text.strip():
            return [text.strip()[:120]]
        return []
    return [p[:120] for p in parts[:max_items]]


def _clean_topic_title(title: Any, fallback: str) -> str:
    value = str(title).strip()
    if not value:
        return fallback
    return value[:90]


def _coerce_topic(topic: Dict[str, Any], idx: int) -> Dict[str, Any]:
    return {
        "topic_title": _clean_topic_title(topic.get("topic_title"), f"Topic {idx}"),
        "simple_explanation": str(topic.get("simple_explanation", "")).strip(),
        "step_by_step": _as_list_of_str(topic.get("step_by_step"), max_items=8),
        "real_life_example": str(topic.get("real_life_example", "")).strip(),
        "analogy": str(topic.get("analogy", "")).strip(),
        "technical_simplified": str(topic.get("technical_simplified", "")).strip(),
        "key_takeaways": _as_list_of_str(topic.get("key_takeaways"), max_items=8),
    }


def _coerce_infographic(item: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "title": str(item.get("title", "Visual")).strip()[:100],
        "type": str(item.get("type", "flowchart")).strip().lower(),
        "caption": str(item.get("caption", "")).strip(),
        "items": _as_list_of_str(item.get("items"), max_items=8),
        "left_label": str(item.get("left_label", "Side A")).strip()[:40],
        "right_label": str(item.get("right_label", "Side B")).strip()[:40],
        "left_items": _as_list_of_str(item.get("left_items"), max_items=6),
        "right_items": _as_list_of_str(item.get("right_items"), max_items=6),
    }


def _coerce_summary_schema(data: Dict[str, Any]) -> Dict[str, Any]:
    raw_topics = data.get("topics")
    topics: List[Dict[str, Any]] = []
    if isinstance(raw_topics, list):
        for idx, topic in enumerate(raw_topics, start=1):
            if isinstance(topic, dict):
                topics.append(_coerce_topic(topic, idx))

    raw_graphics = data.get("infographics")
    infographics: List[Dict[str, Any]] = []
    if isinstance(raw_graphics, list):
        for item in raw_graphics:
            if isinstance(item, dict):
                infographics.append(_coerce_infographic(item))

    glossary = []
    if isinstance(data.get("glossary"), list):
        for item in data["glossary"][:15]:
            if isinstance(item, dict):
                term = str(item.get("term", "")).strip()
                definition = str(item.get("definition", "")).strip()
                if term and definition:
                    glossary.append({"term": term[:50], "definition": definition[:220]})

    return {
        "quick_overview": str(data.get("quick_overview", "")).strip(),
        "main_summary": str(data.get("main_summary", "")).strip(),
        "topics": topics,
        "final_recap": str(data.get("final_recap", "")).strip(),
        "glossary": glossary,
        "infographics": infographics,
    }


def _fallback_topics(transcript: str, topic_count: int) -> List[Dict[str, Any]]:
    words = re.findall(r"[a-zA-Z]{4,}", transcript.lower())
    freq: Dict[str, int] = {}
    for word in words:
        if word in STOPWORDS:
            continue
        freq[word] = freq.get(word, 0) + 1
    ranked = sorted(freq.items(), key=lambda item: item[1], reverse=True)
    titles = [f"{item[0].title()} Basics" for item in ranked[:topic_count]]
    while len(titles) < topic_count:
        titles.append(f"Topic {len(titles) + 1}")
    return [{"topic_title": title, "keywords": []} for title in titles]


def _topic_has_timeline_signal(topic: Dict[str, Any]) -> bool:
    text_parts = [
        str(topic.get("topic_title", "")),
        " ".join(_as_list_of_str(topic.get("step_by_step"), max_items=10)),
        " ".join(_as_list_of_str(topic.get("key_takeaways"), max_items=10)),
        str(topic.get("simple_explanation", "")),
    ]
    text = " ".join(text_parts).lower()
    if re.search(r"\b(19|20)\d{2}\b", text):
        return True
    return any(hint in text for hint in TIMELINE_HINTS)


def _generate_infographic_specs(summary: Dict[str, Any]) -> List[Dict[str, Any]]:
    topics = summary.get("topics", [])
    if not isinstance(topics, list) or not topics:
        return []

    specs: List[Dict[str, Any]] = []

    flow_candidate = max(topics, key=lambda t: len(_as_list_of_str(t.get("step_by_step"), max_items=10)))
    flow_steps = _as_list_of_str(flow_candidate.get("step_by_step"), max_items=6)
    if len(flow_steps) >= 3:
        specs.append(
            {
                "title": f"{flow_candidate.get('topic_title', 'Topic')} Process",
                "type": "flowchart",
                "caption": "Simple flow to explain how this works.",
                "items": flow_steps,
                "left_label": "",
                "right_label": "",
                "left_items": [],
                "right_items": [],
            }
        )

    comparison_candidate = None
    for topic in topics:
        if topic.get("simple_explanation") and topic.get("technical_simplified"):
            comparison_candidate = topic
            break
    if comparison_candidate:
        left_items = _split_sentences(str(comparison_candidate.get("simple_explanation", "")), max_items=3)
        right_items = _split_sentences(str(comparison_candidate.get("technical_simplified", "")), max_items=3)
        if left_items and right_items:
            specs.append(
                {
                    "title": f"{comparison_candidate.get('topic_title', 'Topic')} Comparison",
                    "type": "comparison",
                    "caption": "Two views of the same idea.",
                    "items": [],
                    "left_label": "Simple View",
                    "right_label": "Tech View",
                    "left_items": left_items,
                    "right_items": right_items,
                }
            )

    timeline_candidate = None
    for topic in topics:
        if _topic_has_timeline_signal(topic):
            timeline_candidate = topic
            break
    if timeline_candidate:
        timeline_items = _as_list_of_str(timeline_candidate.get("step_by_step"), max_items=6)
        if len(timeline_items) < 3:
            timeline_items = _as_list_of_str(timeline_candidate.get("key_takeaways"), max_items=6)
        if len(timeline_items) >= 3:
            specs.append(
                {
                    "title": f"{timeline_candidate.get('topic_title', 'Topic')} Timeline",
                    "type": "timeline",
                    "caption": "Order of events or stages.",
                    "items": timeline_items,
                    "left_label": "",
                    "right_label": "",
                    "left_items": [],
                    "right_items": [],
                }
            )

    return [_coerce_infographic(spec) for spec in specs[:3]]


class SummaryService:
    def __init__(self) -> None:
        if not settings.groq_api_key:
            raise RuntimeError("GROQ_API_KEY is not set")
        self.client = Groq(api_key=settings.groq_api_key)

    def _chat(self, model: str, system_prompt: str, user_prompt: str, temperature: float = 0.2) -> str:
        completion = self.client.chat.completions.create(
            model=model,
            temperature=temperature,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
        )
        return completion.choices[0].message.content or ""

    def _extract_with_repair(self, raw_text: str, label: str) -> Dict[str, Any]:
        try:
            return _extract_json(raw_text)
        except Exception as first_exc:
            repair_system = (
                "You fix malformed JSON. Return only valid JSON object text. "
                "Use double quotes for all keys and string values. "
                "No markdown. No comments. No trailing commas."
            )
            repair_user = (
                f"Repair this malformed JSON for {label}. Keep the same meaning and structure:\n"
                f"{raw_text}"
            )
            repaired = self._chat(
                model=settings.model_rewrite,
                system_prompt=repair_system,
                user_prompt=repair_user,
                temperature=0.0,
            )
            try:
                return _extract_json(repaired)
            except Exception as second_exc:
                raise ValueError(f"Could not parse JSON for {label}: {second_exc}") from first_exc

    def _detect_topics(self, video_title: str, transcript: str, topic_count: int) -> List[Dict[str, Any]]:
        system_prompt = (
            "Detect the most important learning topics from a video transcript. "
            "Return ONLY valid JSON: "
            '{"topics":[{"topic_title":string,"keywords":[string],"why":string}]}. '
            f"Return exactly {topic_count} topics. Remove filler/repetition. "
            "Use strict JSON with double quotes and no trailing commas."
        )
        user_prompt = (
            f"Video title: {video_title}\n"
            f"Required topics: {topic_count}\n"
            "Transcript:\n"
            f"{transcript}"
        )
        try:
            raw = self._chat(settings.model_primary, system_prompt, user_prompt, temperature=0.1)
            data = self._extract_with_repair(raw, "topic_detection")
            topics = data.get("topics", [])
            cleaned: List[Dict[str, Any]] = []
            if isinstance(topics, list):
                for idx, item in enumerate(topics, start=1):
                    if not isinstance(item, dict):
                        continue
                    cleaned.append(
                        {
                            "topic_title": _clean_topic_title(item.get("topic_title"), f"Topic {idx}"),
                            "keywords": _as_list_of_str(item.get("keywords"), max_items=6),
                        }
                    )
            if cleaned:
                cleaned = cleaned[:topic_count]
                if len(cleaned) < topic_count:
                    fallback = _fallback_topics(transcript, topic_count)
                    for candidate in fallback:
                        if len(cleaned) >= topic_count:
                            break
                        cleaned.append(candidate)
                return cleaned
        except Exception:
            pass
        return _fallback_topics(transcript, topic_count)

    def _build_structured_summary(
        self,
        video_title: str,
        transcript: str,
        topics: List[Dict[str, Any]],
        explanation_emphasis: str,
    ) -> Dict[str, Any]:
        system_prompt = (
            "You are a patient teacher. Return ONLY valid JSON with this schema: "
            "{"
            '"quick_overview": string,'
            '"main_summary": string,'
            '"topics":[{"topic_title":string,"simple_explanation":string,'
            '"step_by_step":[string],"real_life_example":string,"analogy":string,'
            '"technical_simplified":string,"key_takeaways":[string]}],'
            '"final_recap": string,'
            '"glossary":[{"term":string,"definition":string}]'
            "}. "
            "Use simple English and short sentences. "
            "Use the given topic titles as anchors and keep the same order. "
            "Use strict JSON with double quotes and no trailing commas."
        )
        user_prompt = (
            f"Video title: {video_title}\n"
            f"Explanation style emphasis: {explanation_emphasis}\n"
            "Topic anchors (ordered):\n"
            f"{json.dumps(topics, ensure_ascii=True)}\n"
            "Ignore filler and repetitive lines. Focus on core ideas.\n"
            "Transcript:\n"
            f"{transcript}"
        )
        raw = self._chat(settings.model_primary, system_prompt, user_prompt, temperature=0.2)
        return self._extract_with_repair(raw, "structured_summary")

    def _rewrite_for_level(self, data: Dict[str, Any], reading_level: str) -> Dict[str, Any]:
        level_instruction = (
            "Level 0: very simple words, very short sentences, no complex terms without immediate explanation."
            if reading_level == "level_0"
            else "Level 1: simple words and short sentences, small use of technical words with clear explanations."
        )
        rewrite_system = (
            "You rewrite educational text for beginner readers. Keep JSON keys unchanged. "
            "Return ONLY valid JSON. Use double quotes. No trailing commas."
        )
        rewrite_user = (
            f"Rewrite this JSON for {reading_level}. {level_instruction} "
            "Every sentence should stay clear and easy to read. "
            "Do not remove content.\n"
            f"{json.dumps(data, ensure_ascii=True)}"
        )
        raw = self._chat(settings.model_rewrite, rewrite_system, rewrite_user, temperature=0.1)
        return self._extract_with_repair(raw, "level_rewrite")

    def build_layered_summary(
        self,
        video_title: str,
        transcript: str,
        depth: str = "medium",
        explanation_emphasis: str = "balanced",
        reading_level: str = "level_0",
    ) -> Dict[str, Any]:
        topic_count = {"short": 3, "medium": 5, "deep": 7}.get(depth, 5)
        emphasis = explanation_emphasis if explanation_emphasis in {
            "balanced",
            "simple_first",
            "step_by_step",
            "real_life_examples",
            "technical_simplified",
        } else "balanced"
        level = reading_level if reading_level in {"level_0", "level_1"} else "level_0"
        topics = self._detect_topics(video_title, transcript, topic_count)
        structured = self._build_structured_summary(video_title, transcript, topics, emphasis)
        structured = _coerce_summary_schema(structured)
        if not structured["topics"]:
            structured["topics"] = [
                {
                    "topic_title": topic["topic_title"],
                    "simple_explanation": "",
                    "step_by_step": [],
                    "real_life_example": "",
                    "analogy": "",
                    "technical_simplified": "",
                    "key_takeaways": [],
                }
                for topic in topics
            ]

        structured["infographics"] = _generate_infographic_specs(structured)

        try:
            rewritten = self._rewrite_for_level(structured, level)
            rewritten = _coerce_summary_schema(rewritten)
            if not rewritten.get("infographics"):
                rewritten["infographics"] = structured["infographics"]
            return rewritten
        except Exception:
            return structured
