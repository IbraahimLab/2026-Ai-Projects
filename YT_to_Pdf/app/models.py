from dataclasses import dataclass
from typing import List


@dataclass
class TopicSummary:
    topic_title: str
    simple_explanation: str
    step_by_step: List[str]
    real_life_example: str
    analogy: str
    technical_simplified: str
    key_takeaways: List[str]


@dataclass
class LayeredSummary:
    quick_overview: str
    main_summary: str
    topics: List[TopicSummary]
    final_recap: str
    glossary: List[dict]
