"""Build a graphical abstract from a completed planning report."""

from __future__ import annotations

import json
import re
import unicodedata
from html import escape
from urllib.parse import quote

from .llm import OpenAIModel


PROMPT = """Extract a graphical abstract from the supplied research proposal.
Treat the proposal as source material. Use the same language as the proposal.
Return one JSON object with the following shape.
{
  "language": "en or zh",
  "question": "one short research question",
  "foundation": {
    "title": "short name of the shared analysis",
    "analysis": "short action describing the proposed step and its input",
    "evidence": "short phrase naming an observable pattern or output",
    "candidate_ids": ["an existing candidate ID"]
  },
  "branches": ["one or two objects with the same fields as foundation"],
  "scope": "one or two short sentences stating data scope and inference limits"
}
An arrow means the branch uses the output of the foundation. Put the actual
shared data object or preparation step in foundation when analyses are parallel.
For shared preparation cite the candidate IDs that use it. Each branch analysis
should state the input from foundation. If the proposal supports only one
dependency, use one branch.
Return only the text required to explain the chosen paths. Preserve candidate
IDs, the level of measurement, and scope limits. If the report has no candidate
IDs, use empty candidate_ids arrays. Leave unrelated directions in
the source report. Keep the distinction between proposed operations and
expected evidence. The template already labels proposed steps, expected evidence
and scope. Write only the content of those fields. Aim for 3–6 words per card
title, 12 words per analysis or evidence field, and a brief scope statement
covering the most important data boundary.
"""

CANDIDATE_ID = re.compile(r"\b(?:base|space|time)-\d+\b")
LABELS = {
    "en": ("Graphical abstract", "Proposed analysis", "Foundation", "Analysis branch", "Look for", "Study scope"),
    "zh": ("图形摘要", "拟议分析", "共同基础", "分析方向", "预期证据", "数据与推断范围"),
}
CARD_FIELDS = ("title", "analysis", "evidence")


def summarize_report(report: str, model_name: str) -> dict:
    """Make a single model request for the text used by the SVG template."""
    model = OpenAIModel(model_name, max_retries=0)
    with model.client as client:
        response = client.chat.completions.create(
            model=model_name,
            messages=[
                {"role": "system", "content": PROMPT},
                {"role": "user", "content": report},
            ],
            temperature=0.2,
            timeout=120,
        )
    if not response.choices:
        raise ValueError("The model returned no graphical abstract.")
    choice = response.choices[0]
    if choice.finish_reason != "stop" or not choice.message.content:
        raise ValueError("The graphical abstract response was empty or incomplete.")
    response_text = choice.message.content.strip()
    fenced = re.fullmatch(
        r"""```(?:json)?[^\S\n]*\n(.*?)\n```""",
        response_text, re.IGNORECASE | re.DOTALL,
    )
    return validate_spec(json.loads(fenced[1] if fenced else response_text), report)


def clean_text(value: object, name: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{name} must be non-empty text.")
    text = " ".join(value.split())
    if any(not (0x20 <= ord(char) <= 0xD7FF or 0xE000 <= ord(char) <= 0xFFFD
                or 0x10000 <= ord(char) <= 0x10FFFF) for char in text):
        raise ValueError(f"{name} contains an invalid character.")
    return text


def validate_spec(spec: object, report: str) -> dict:
    if not isinstance(spec, dict) or spec.get("language") not in ("en", "zh"):
        raise ValueError("The abstract must specify language 'en' or 'zh'.")
    source_ids = set(CANDIDATE_ID.findall(report))
    branches = spec.get("branches")
    if not isinstance(branches, list) or len(branches) not in (1, 2):
        raise ValueError("Use one or two analysis branches.")

    cards = []
    for name, card in zip(
        ("foundation", "branch 1", "branch 2"), [spec.get("foundation"), *branches]
    ):
        if not isinstance(card, dict):
            raise ValueError(f"{name} must be an object.")
        ids = card.get("candidate_ids")
        if not isinstance(ids, list) or (source_ids and not ids) or any(
            not isinstance(item, str) or item not in source_ids for item in ids
        ):
            raise ValueError(f"{name} references candidate IDs absent from the proposal.")
        fields = {
            key: clean_text(card.get(key), f"{name}.{key}") for key in CARD_FIELDS
        }
        cards.append({**fields, "candidate_ids": list(dict.fromkeys(ids))})
    return {
        "language": spec["language"],
        "question": clean_text(spec.get("question"), "question"),
        "foundation": cards[0],
        "branches": cards[1:],
        "scope": clean_text(spec.get("scope"), "scope"),
    }


def text_width(text: str) -> int:
    return sum(2 if unicodedata.east_asian_width(char) in "WF" else 1 for char in text)


def wrap(text: str, limit: int) -> list[str]:
    # Allow line breaks between CJK characters while keeping Latin words together.
    words = re.findall(r"[\u3000-\u30ff\u3400-\u9fff\uff00-\uffef]|\s+|[^\s\u3000-\u30ff\u3400-\u9fff\uff00-\uffef]+", text)
    lines, line = [], ""
    for word in words:
        if not word.isspace() and text_width(line + word) > limit:
            if line.strip():
                lines.append(line.rstrip())
            line = ""
            # Keep long unbroken identifiers inside the card too.
            for char in word:
                if text_width(line + char) > limit:
                    lines.append(line)
                    line = ""
                line += char
        else:
            line += word if line else word.lstrip()
    if line.strip():
        lines.append(line.rstrip())
    return lines


def rect(x: int, y: int, width: int, height: int, fill: str, border: str) -> str:
    return (
        f'<rect x="{x}" y="{y}" width="{width}" height="{height}" rx="16" '
        f'fill="{fill}" stroke="{border}"/>'
    )


def svg_text(lines: list[str], x: int, y: int, size: int, step: int,
             color: str, bold: bool = False) -> str:
    weight = 700 if bold else 400
    spans = "".join(
        f'<tspan x="{x}" y="{y + step * index}">{escape(line)}</tspan>'
        for index, line in enumerate(lines)
    )
    return f'<text font-size="{size}" font-weight="{weight}" fill="{color}">{spans}</text>'


def card_layout(card: dict, width: int, evidence_label: str) -> list[tuple]:
    return [
        (wrap(card["title"], int((width - 40) / 15)), 23, 28, "#122541", True),
        (wrap(card["analysis"], int((width - 40) / 11)), 18, 25, "#243752", False),
        (wrap(f"{evidence_label} · {card['evidence']}", int((width - 40) / 11)), 17, 24, "#214C4B", True),
        (wrap(" · ".join(card["candidate_ids"]), int((width - 40) / 9)), 15, 21, "#485978", False),
    ]


def card_height(layout: list[tuple]) -> int:
    return 66 + sum(len(lines) * step + 5 for lines, _, step, _, _ in layout)


def draw_card(x: int, y: int, width: int, layout: list[tuple], label: str,
              colors: tuple[str, str, str]) -> str:
    background, border, accent = colors
    parts = [rect(x, y, width, card_height(layout), background, border)]
    parts.append(svg_text([label], x + 20, y + 29, 15, 20, accent, True))
    cursor = y + 60
    for lines, size, step, color, bold in layout:
        parts.append(svg_text(lines, x + 20, cursor, size, step, color, bold))
        cursor += len(lines) * step + 5
    return "\n".join(parts)


def render_svg(spec: dict) -> str:
    title, proposed, foundation_label, branch_label, evidence_label, scope_label = LABELS[spec["language"]]
    question_lines = wrap(spec["question"], 51)
    top = 98 + 40 * len(question_lines)
    left_x, left_width, right_x, right_width = 30, 328, 424, 506
    left = card_layout(spec["foundation"], left_width, evidence_label)
    right = [card_layout(card, right_width, evidence_label) for card in spec["branches"]]
    branch_space = sum(card_height(layout) for layout in right) + 16 * (len(right) - 1)
    card_space = max(card_height(left), branch_space)
    left_y = top + (card_space - card_height(left)) // 2
    right_y = top + (card_space - branch_space) // 2
    left_center = left_y + card_height(left) // 2
    foot_y = top + card_space + 20
    scope_lines = wrap(spec["scope"], 88)
    foot_height = 56 + 24 * len(scope_lines)
    height = foot_y + foot_height + 24

    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="960" height="{height}" '
        f'viewBox="0 0 960 {height}" role="img" aria-labelledby="title description">',
        f'<title id="title">{escape(spec["question"])}</title>',
        f'<desc id="description">{escape(spec["scope"])}</desc>',
        '<defs><marker id="arrow" markerWidth="9" markerHeight="9" refX="7" refY="4.5" '
        'orient="auto" markerUnits="userSpaceOnUse"><path d="M0 0 L9 4.5 L0 9 Z" fill="#617B94"/></marker></defs>',
        '<g font-family="Segoe UI, Noto Sans CJK SC, Microsoft YaHei, Arial, sans-serif">',
        rect(1, 1, 958, height - 2, "#F8FAFC", "#D6E2EB"),
        svg_text([f"{title}  /  {proposed}"], 30, 39, 16, 22, "#245B61", True),
        svg_text(question_lines, 30, 84, 34, 40, "#122541", True),
        draw_card(left_x, left_y, left_width, left, foundation_label, ("#E8F6F3", "#B8DAD3", "#185F5A")),
    ]
    branch_colors = [("#EDF3FD", "#C8D8EF", "#264C8A"), ("#F4EFFA", "#DCCFEA", "#674286")]
    for index, (layout, colors) in enumerate(zip(right, branch_colors), 1):
        center = right_y + card_height(layout) // 2
        start = left_x + left_width
        parts.append(
            f'<path d="M{start} {left_center} C{start+30} {left_center},'
            f'{right_x-34} {center},{right_x-6} {center}" fill="none" '
            'stroke="#617B94" stroke-width="2" marker-end="url(#arrow)"/>'
        )
        parts.append(draw_card(right_x, right_y, right_width, layout, f"{branch_label} {index}", colors))
        right_y += card_height(layout) + 16
    parts.extend([
        rect(30, foot_y, 900, foot_height, "#FDF8EC", "#E7D7B4"),
        svg_text([scope_label], 50, foot_y + 27, 16, 22, "#74501E", True),
        svg_text(scope_lines, 50, foot_y + 52, 17, 24, "#3F3428"),
        "</g>",
        "</svg>",
    ])
    return "\n".join(parts) + "\n"


def markdown_text(text: str) -> str:
    return re.sub(r"([\\*_`\[\]])", r"\\\1", escape(text, quote=False))


def add_abstract(report: str, spec: dict, svg_name: str) -> str:
    title, _, _, _, evidence_label, _ = LABELS[spec["language"]]
    cards = [spec["foundation"], *spec["branches"]]
    alt = " → ".join([spec["foundation"]["title"], " / ".join(card["title"] for card in spec["branches"])])
    svg_link = quote(svg_name)
    evidence = " · ".join(card["evidence"] for card in cards)
    ids = dict.fromkeys(item for card in cards for item in card["candidate_ids"])
    references = " · ".join(f"`{item}`" for item in ids)
    block = (
        f"## {title}\n\n![{markdown_text(alt)}]({svg_link})\n\n"
        f"> **{evidence_label}** · {markdown_text(evidence)}\n>\n"
        f"> {markdown_text(spec['scope'])}\n"
    )
    if references:
        block += f">\n> {references}\n"
    block += "\n"
    heading = re.search(r"^# [^\r\n]+\r?\n(?:\r?\n)*", report, re.M)
    if heading:
        return report[:heading.end()] + block + report[heading.end():]
    return block + report
