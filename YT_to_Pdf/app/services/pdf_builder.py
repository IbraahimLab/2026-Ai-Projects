from io import BytesIO
from typing import Any, Dict, List, Optional

import requests
from reportlab.graphics.shapes import Circle, Drawing, Line, Polygon, Rect, String
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import Image, PageBreak, Paragraph, SimpleDocTemplate, Spacer


def _footer(canvas, doc):
    canvas.saveState()
    canvas.setFont("Helvetica", 9)
    canvas.setFillColor(colors.grey)
    canvas.drawRightString(A4[0] - 1.5 * cm, 1 * cm, f"Page {doc.page}")
    canvas.restoreState()


def _safe_image(url: str):
    if not url:
        return None
    try:
        response = requests.get(url, timeout=15)
        response.raise_for_status()
        image_stream = BytesIO(response.content)
        image_stream.seek(0)
        return image_stream
    except Exception:
        return None


def _bullet_list(items: List[str], bullet_style: ParagraphStyle) -> List[Paragraph]:
    output = []
    for item in items:
        output.append(Paragraph(f"- {item}", bullet_style))
    return output


def _trim(text: str, max_len: int) -> str:
    value = str(text).strip()
    if len(value) <= max_len:
        return value
    return value[: max_len - 3] + "..."


def _draw_arrow(drawing: Drawing, x1: float, y1: float, x2: float, y2: float):
    color = colors.HexColor("#0f766e")
    drawing.add(Line(x1, y1, x2, y2, strokeColor=color, strokeWidth=1.5))
    if abs(x2 - x1) < 1e-6:
        if y2 < y1:
            head = Polygon(
                points=[x2, y2, x2 - 4, y2 + 7, x2 + 4, y2 + 7],
                fillColor=color,
                strokeColor=color,
            )
        else:
            head = Polygon(
                points=[x2, y2, x2 - 4, y2 - 7, x2 + 4, y2 - 7],
                fillColor=color,
                strokeColor=color,
            )
    else:
        head = Polygon(
            points=[x2, y2, x2 - 7, y2 - 4, x2 - 7, y2 + 4],
            fillColor=color,
            strokeColor=color,
        )
    drawing.add(head)


def _flowchart_drawing(spec: Dict[str, Any]) -> Optional[Drawing]:
    items = [str(x) for x in spec.get("items", []) if str(x).strip()]
    if len(items) < 3:
        return None
    items = items[:6]

    width = 16 * cm
    box_h = 1.1 * cm
    gap = 0.55 * cm
    top_pad = 0.7 * cm
    bottom_pad = 0.5 * cm
    height = top_pad + bottom_pad + len(items) * box_h + (len(items) - 1) * gap
    box_w = width - 2 * cm
    left_x = 1 * cm

    drawing = Drawing(width, height)
    y = height - top_pad - box_h
    for idx, item in enumerate(items):
        drawing.add(
            Rect(
                left_x,
                y,
                box_w,
                box_h,
                rx=8,
                ry=8,
                strokeColor=colors.HexColor("#0f766e"),
                fillColor=colors.HexColor("#ecfeff"),
                strokeWidth=1.2,
            )
        )
        drawing.add(
            String(
                left_x + 10,
                y + (box_h / 2) - 4,
                _trim(item, 85),
                fontName="Helvetica",
                fontSize=9,
                fillColor=colors.HexColor("#0f172a"),
            )
        )
        if idx < len(items) - 1:
            x_mid = left_x + (box_w / 2)
            y1 = y - 2
            y2 = y - gap + 2
            _draw_arrow(drawing, x_mid, y1, x_mid, y2)
        y -= box_h + gap
    return drawing


def _timeline_drawing(spec: Dict[str, Any]) -> Optional[Drawing]:
    items = [str(x) for x in spec.get("items", []) if str(x).strip()]
    if len(items) < 3:
        return None
    items = items[:5]

    width = 16 * cm
    height = 5.4 * cm
    drawing = Drawing(width, height)

    x_start = 1.2 * cm
    x_end = width - 1.2 * cm
    y_line = 2.7 * cm
    drawing.add(Line(x_start, y_line, x_end, y_line, strokeColor=colors.HexColor("#0369a1"), strokeWidth=2))

    step = (x_end - x_start) / (len(items) - 1)
    for idx, item in enumerate(items):
        x = x_start + idx * step
        drawing.add(Circle(x, y_line, 5, strokeColor=colors.HexColor("#0369a1"), fillColor=colors.HexColor("#7dd3fc")))
        if idx % 2 == 0:
            y_text = y_line + 0.55 * cm
        else:
            y_text = y_line - 1.1 * cm
        drawing.add(
            String(
                x - 1.2 * cm,
                y_text,
                _trim(item, 28),
                fontName="Helvetica",
                fontSize=8.5,
                fillColor=colors.HexColor("#0f172a"),
            )
        )
    return drawing


def _comparison_drawing(spec: Dict[str, Any]) -> Optional[Drawing]:
    left_items = [str(x) for x in spec.get("left_items", []) if str(x).strip()][:5]
    right_items = [str(x) for x in spec.get("right_items", []) if str(x).strip()][:5]
    if not left_items or not right_items:
        return None

    width = 16 * cm
    height = 7.2 * cm
    drawing = Drawing(width, height)

    pad = 0.8 * cm
    gap = 0.6 * cm
    col_w = (width - (pad * 2) - gap) / 2
    col_h = height - 1.2 * cm
    left_x = pad
    right_x = pad + col_w + gap
    bottom_y = 0.5 * cm

    for x, fill in ((left_x, colors.HexColor("#eff6ff")), (right_x, colors.HexColor("#f0fdf4"))):
        drawing.add(
            Rect(
                x,
                bottom_y,
                col_w,
                col_h,
                rx=8,
                ry=8,
                strokeColor=colors.HexColor("#334155"),
                fillColor=fill,
                strokeWidth=1.0,
            )
        )

    left_label = _trim(str(spec.get("left_label", "Left")), 25)
    right_label = _trim(str(spec.get("right_label", "Right")), 25)
    drawing.add(String(left_x + 10, height - 0.75 * cm, left_label, fontName="Helvetica-Bold", fontSize=9, fillColor=colors.HexColor("#1e3a8a")))
    drawing.add(
        String(
            right_x + 10,
            height - 0.75 * cm,
            right_label,
            fontName="Helvetica-Bold",
            fontSize=9,
            fillColor=colors.HexColor("#166534"),
        )
    )

    for idx, item in enumerate(left_items):
        y = height - (1.35 * cm) - idx * (0.95 * cm)
        drawing.add(String(left_x + 10, y, f"- {_trim(item, 33)}", fontName="Helvetica", fontSize=8.5, fillColor=colors.HexColor("#0f172a")))
    for idx, item in enumerate(right_items):
        y = height - (1.35 * cm) - idx * (0.95 * cm)
        drawing.add(String(right_x + 10, y, f"- {_trim(item, 33)}", fontName="Helvetica", fontSize=8.5, fillColor=colors.HexColor("#0f172a")))

    return drawing


def _build_infographic_drawing(spec: Dict[str, Any]) -> Optional[Drawing]:
    kind = str(spec.get("type", "flowchart")).strip().lower()
    if kind in ("flowchart", "process"):
        return _flowchart_drawing(spec)
    if kind == "timeline":
        return _timeline_drawing(spec)
    if kind == "comparison":
        return _comparison_drawing(spec)
    return None


def build_pdf(video: Dict[str, str], summary: Dict[str, Any]) -> bytes:
    buffer = BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=1.8 * cm,
        rightMargin=1.8 * cm,
        topMargin=1.6 * cm,
        bottomMargin=1.8 * cm,
        title=video.get("title", "YouTube Guide"),
        author=video.get("author", "YouTube"),
    )

    styles = getSampleStyleSheet()
    title = ParagraphStyle("Title", parent=styles["Title"], fontName="Helvetica-Bold", textColor=colors.HexColor("#0A2A43"))
    h1 = ParagraphStyle("H1", parent=styles["Heading1"], fontName="Helvetica-Bold", textColor=colors.HexColor("#0A2A43"), spaceAfter=10)
    h2 = ParagraphStyle("H2", parent=styles["Heading2"], fontName="Helvetica-Bold", textColor=colors.HexColor("#164E63"), spaceAfter=6)
    body = ParagraphStyle("Body", parent=styles["BodyText"], fontName="Helvetica", leading=16, spaceAfter=8)
    bullet = ParagraphStyle("Bullet", parent=body, leftIndent=12)

    story = []

    story.append(Paragraph("Learning Guide", title))
    story.append(Spacer(1, 8))
    story.append(Paragraph(video.get("title", "Untitled Video"), h1))
    story.append(Paragraph(f"Source: {video.get('author', 'Unknown')}", body))
    story.append(Paragraph(f"Video URL: {video.get('url', '')}", body))
    story.append(Spacer(1, 8))

    image_stream = _safe_image(video.get("thumbnail_url", ""))
    if image_stream:
        story.append(Image(image_stream, width=14 * cm, height=7.9 * cm))
        story.append(Spacer(1, 8))

    story.append(Paragraph("Quick Overview (1-minute read)", h2))
    story.append(Paragraph(summary.get("quick_overview", ""), body))
    story.append(PageBreak())

    story.append(Paragraph("Main Summary", h1))
    story.append(Paragraph(summary.get("main_summary", ""), body))
    story.append(Spacer(1, 6))

    story.append(Paragraph("Topic-by-Topic Breakdown", h1))
    topics = summary.get("topics", [])
    for idx, topic in enumerate(topics, start=1):
        story.append(Paragraph(f"{idx}. {topic.get('topic_title', 'Topic')}", h2))
        story.append(Paragraph(f"<b>Simple explanation:</b> {topic.get('simple_explanation', '')}", body))

        story.append(Paragraph("<b>Step-by-step:</b>", body))
        story.extend(_bullet_list(topic.get("step_by_step", []), bullet))

        story.append(Paragraph(f"<b>Real-life example:</b> {topic.get('real_life_example', '')}", body))
        story.append(Paragraph(f"<b>Analogy:</b> {topic.get('analogy', '')}", body))
        story.append(Paragraph(f"<b>Technical but simplified:</b> {topic.get('technical_simplified', '')}", body))

        story.append(Paragraph("<b>Key takeaways:</b>", body))
        story.extend(_bullet_list(topic.get("key_takeaways", []), bullet))
        story.append(Spacer(1, 10))

    infographics = summary.get("infographics", [])
    if infographics:
        story.append(PageBreak())
        story.append(Paragraph("Visual Explanations", h1))
        for chart in infographics:
            chart_title = chart.get("title", "Visual")
            chart_caption = chart.get("caption", "")
            story.append(Paragraph(chart_title, h2))
            if chart_caption:
                story.append(Paragraph(chart_caption, body))
            drawing = _build_infographic_drawing(chart)
            if drawing:
                story.append(drawing)
                story.append(Spacer(1, 10))

    story.append(PageBreak())
    story.append(Paragraph("Final Recap", h1))
    story.append(Paragraph(summary.get("final_recap", ""), body))
    story.append(Spacer(1, 8))

    story.append(Paragraph("Glossary", h1))
    for item in summary.get("glossary", []):
        term = item.get("term", "")
        definition = item.get("definition", "")
        story.append(Paragraph(f"<b>{term}:</b> {definition}", body))

    doc.build(story, onFirstPage=_footer, onLaterPages=_footer)
    return buffer.getvalue()
