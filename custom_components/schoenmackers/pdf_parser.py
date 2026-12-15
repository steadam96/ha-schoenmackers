"""Parser for text-based Schönmackers waste-calendar PDFs.

The supported layouts are the annual municipal calendars published by
Schönmackers (verified with generated sample PDFs). The
parser uses the PDF text layer (not OCR), correlates month headings and daily
rows, and deliberately fails closed when it cannot confidently identify dates.
"""

from __future__ import annotations

from collections import defaultdict
from datetime import date, datetime, time, timedelta, tzinfo
from io import BytesIO
import re
import unicodedata
import logging

from pypdf import PdfReader

from .const import WASTE_TYPES
from .ics_parser import WasteEvent

_LOGGER = logging.getLogger(__name__)

MONTHS = {
    "januar": 1,
    "februar": 2,
    "maerz": 3,
    "marz": 3,
    "april": 4,
    "mai": 5,
    "juni": 6,
    "juli": 7,
    "august": 8,
    "september": 9,
    "oktober": 10,
    "november": 11,
    "dezember": 12,
}
WEEKDAYS = r"MO|DI|MI|DO|FR|SA|SO"
ROW_RE = re.compile(rf"(?<!\d)(0?[1-9]|[12]\d|3[01])\s+({WEEKDAYS})\b(.*)", re.IGNORECASE)
DAY_ONLY_RE = re.compile(r"^(0?[1-9]|[12]\d|3[01])$")
WEEKDAY_ONLY_RE = re.compile(rf"^{WEEKDAYS}(?:\b|\s)", re.IGNORECASE)


def _normalize(value: str) -> str:
    value = unicodedata.normalize("NFKD", value.casefold())
    value = "".join(char for char in value if not unicodedata.combining(char))
    return re.sub(r"[^a-z]", "", value)


def _month_mentions(text: str) -> list[tuple[int, int]]:
    """Return (month, character-index) pairs from a text fragment."""
    found = []
    normalized = _normalize(text)
    for name, month in MONTHS.items():
        start = 0
        while (position := normalized.find(name, start)) >= 0:
            found.append((month, position))
            start = position + len(name)
    return found


def _classify_all_waste_types(text: str) -> list[str]:
    """Return every matching waste type in a calendar-cell label."""
    normalized = text.casefold()
    return [
        key
        for key, definition in WASTE_TYPES.items()
        if any(pattern.casefold() in normalized for pattern in definition["patterns"])
    ]


def _parse_lines(lines: list[tuple[int, str]]) -> list[WasteEvent]:
    """Parse ordered text lines containing month headings and day rows.

    This is also used as a fallback for PDFs whose extraction order is linear.
    """
    events: dict[tuple[date, str], WasteEvent] = {}
    current_month: int | None = None
    year: int | None = None

    for _page, line in lines:
        clean = " ".join(line.replace("\u2013", "-").split())
        month_matches = _month_mentions(clean)
        if month_matches:
            if len(month_matches) == 1:
                current_month = month_matches[0][0]
            year_match = re.search(r"\b(20\d{2})\b", clean)
            if year_match:
                year = int(year_match.group(1))
            continue

        if current_month is None or year is None:
            continue
        match = ROW_RE.search(clean)
        if not match:
            continue
        day = int(match.group(1))
        try:
            event_date = date(year, current_month, day)
        except ValueError:
            continue
        details = match.group(3)
        for waste_type in _classify_all_waste_types(details):
            key = (event_date, waste_type)
            events[key] = WasteEvent(
                uid=f"schoenmackers-{event_date.isoformat()}-{waste_type}",
                summary=_summary_for(waste_type),
                description="Aus dem offiziellen Schönmackers-PDF-Kalender übernommen.",
                start=event_date,
                end=event_date + timedelta(days=1),
                waste_type=waste_type,
            )
    return sorted(events.values(), key=lambda event: event.sort_key)


def _summary_for(waste_type: str) -> str:
    return {
        "restmuell": "Restmüll",
        "bio": "Bioabfall",
        "gelb": "Gelbe Tonne / Leichtverpackungen",
        "papier": "Papierabfall",
        "schadstoffe": "Schadstoffsammlung",
        "tannenbaum": "Tannenbaumabholung",
        "gruenschnitt": "Grünschnitt",
        "sperrmuell": "Sperrmüll",
    }.get(waste_type, waste_type)


def _group_fragments(fragments: list[tuple[float, float, str]]) -> list[dict]:
    """Group positioned PDF text fragments by baseline."""
    groups: list[dict] = []
    for x, y, text in sorted(fragments, key=lambda item: (-item[1], item[0])):
        if not text.strip():
            continue
        group = next((item for item in groups if abs(item["y"] - y) <= 2.0), None)
        if group is None:
            group = {"y": y, "parts": []}
            groups.append(group)
        group["parts"].append((x, text.strip()))
    for group in groups:
        group["parts"].sort(key=lambda item: item[0])
    return groups


def _parse_positioned_page(page, page_number: int) -> list[WasteEvent]:
    """Parse calendar tables using PDF text coordinates.

    Schönmackers PDFs can arrange months in multiple columns and rows. A
    simple left-to-right split fails when month blocks are vertically stacked.
    Instead, each date row is assigned to the closest month heading above it,
    preferring headings aligned with the row's left edge.
    """
    fragments: list[tuple[float, float, str]] = []

    def visitor(text, cm, tm, font_dict, font_size):  # noqa: ANN001, ANN202
        if text and text.strip():
            fragments.append((float(tm[4]), float(tm[5]), text))

    page.extract_text(visitor_text=visitor)
    groups = _group_fragments(fragments)
    headings: list[tuple[int, float, float]] = []
    rows: list[tuple[float, float, str]] = []
    year: int | None = None

    for group in groups:
        joined = " ".join(text for _, text in group["parts"])
        year_match = re.search(r"\b(20\d{2})\b", joined)
        if year_match:
            candidate_year = int(year_match.group(1))
            year = candidate_year if year is None else max(year, candidate_year)

        if year_match:
            for x, fragment in group["parts"]:
                mentions = _month_mentions(fragment)
                if len(mentions) == 1:
                    headings.append((mentions[0][0], x, group["y"]))

        parts = group["parts"]
        starts: list[int] = []
        for index, (_x, fragment) in enumerate(parts):
            if ROW_RE.search(fragment):
                starts.append(index)
            elif (
                DAY_ONLY_RE.fullmatch(fragment.strip())
                and index + 1 < len(parts)
                and WEEKDAY_ONLY_RE.match(parts[index + 1][1].strip())
            ):
                starts.append(index)

        for start_index, part_index in enumerate(starts):
            end_index = starts[start_index + 1] if start_index + 1 < len(starts) else len(parts)
            segment = parts[part_index:end_index]
            line = " ".join(text for _, text in segment)
            if ROW_RE.search(line):
                rows.append((segment[0][0], group["y"], line))

    if not headings or not rows or year is None:
        return []

    headings = sorted(
        {(month, round(x, 1), round(y, 1)) for month, x, y in headings},
        key=lambda item: (-item[2], item[1]),
    )

    events: dict[tuple[date, str], WasteEvent] = {}
    for row_x, row_y, line in rows:
        candidates = [
            (month, heading_x, heading_y)
            for month, heading_x, heading_y in headings
            if heading_y >= row_y - 2.0
        ]
        if not candidates:
            continue
        month, _heading_x, _heading_y = min(
            candidates,
            key=lambda item: (
                abs(item[1] - row_x) * 8.0 + (item[2] - row_y),
                item[2] - row_y,
            ),
        )
        match = ROW_RE.search(line)
        if not match:
            continue
        day = int(match.group(1))
        try:
            event_date = date(year, month, day)
        except ValueError:
            continue
        for waste_type in _classify_all_waste_types(match.group(3)):
            events[(event_date, waste_type)] = WasteEvent(
                uid=f"schoenmackers-{event_date.isoformat()}-{waste_type}",
                summary=_summary_for(waste_type),
                description="Aus dem offiziellen Schönmackers-PDF-Kalender übernommen.",
                start=event_date,
                end=event_date + timedelta(days=1),
                waste_type=waste_type,
            )
    return sorted(events.values(), key=lambda event: event.sort_key)


def _normalise_rgb(colour: tuple[float, ...] | None) -> tuple[float, float, float] | None:
    if not colour or len(colour) < 3:
        return None
    return tuple(round(float(value), 3) for value in colour[:3])


def _pdfplumber_word_lines(page) -> list[list[dict]]:
    """Group pdfplumber words into visual text lines, including adjacent cells."""
    words = page.extract_words()
    groups: list[dict] = []
    for word in sorted(words, key=lambda item: ((item["top"] + item["bottom"]) / 2, item["x0"])):
        centre_y = (word["top"] + word["bottom"]) / 2
        group = next((g for g in groups if abs(g["y"] - centre_y) <= 2.5), None)
        if group is None:
            group = {"y": centre_y, "words": []}
            groups.append(group)
        group["words"].append(word)
    return [sorted(group["words"], key=lambda item: item["x0"]) for group in groups]


def _legend_colours(document) -> dict[str, tuple[float, float, float]]:
    """Find the colour swatch next to each waste-type label in PDF legends."""
    colour_map: dict[str, tuple[float, float, float]] = {}
    for page in document.pages:
        lines = _pdfplumber_word_lines(page)
        for words in lines:
            line_text = " ".join(str(word["text"]) for word in words)
            types = _classify_all_waste_types(line_text)
            if len(types) != 1:
                continue
            text_x0 = min(word["x0"] for word in words)
            text_y0 = min(word["top"] for word in words)
            text_y1 = max(word["bottom"] for word in words)
            candidates = []
            for rect in page.rects:
                fill = _normalise_rgb(rect.get("non_stroking_color"))
                if fill is None or not rect.get("fill"):
                    continue
                if not (4 <= rect["width"] <= 70 and 3 <= rect["height"] <= 24):
                    continue
                vertical_gap = max(0.0, text_y0 - rect["bottom"], rect["top"] - text_y1)
                horizontal_gap = min(abs(text_x0 - rect["x1"]), abs(rect["x0"] - text_x0))
                if vertical_gap <= 8 and horizontal_gap <= 55:
                    candidates.append((vertical_gap * 4 + horizontal_gap, fill))
            if candidates:
                fill = min(candidates, key=lambda item: item[0])[1]
                colour_map.setdefault(types[0], fill)
    return colour_map


def _parse_vector_calendar(document) -> list[WasteEvent]:
    """Read pickup dates from the coloured vector markers used by Schönmackers PDFs."""
    colour_map = _legend_colours(document)
    if not colour_map:
        return []

    events: dict[tuple[date, str], WasteEvent] = {}
    for page in document.pages:
        words = page.extract_words()
        if not words:
            continue
        page_text = page.extract_text() or ""
        years = [int(value) for value in re.findall(r"\b(20\d{2})\b", page_text)]
        if not years:
            continue
        year = max(years)

        headings: list[tuple[int, float, float]] = []
        lines = _pdfplumber_word_lines(page)
        for line in lines:
            for word in line:
                mentions = _month_mentions(str(word["text"]))
                for month, _position in mentions:
                    headings.append((month, (word["x0"] + word["x1"]) / 2, (word["top"] + word["bottom"]) / 2))

        if not headings:
            continue

        rows: list[tuple[int, float, float, float]] = []
        for line in lines:
            date_words = [word for word in line if re.fullmatch(r"0?[1-9]|[12]\d|3[01]", str(word["text"]))]
            weekday_words = [word for word in line if re.fullmatch(WEEKDAYS, str(word["text"]), re.IGNORECASE)]
            for date_word in date_words:
                after = [word for word in weekday_words if word["x0"] >= date_word["x1"] - 1 and word["x0"] - date_word["x1"] <= 45]
                if not after:
                    continue
                weekday_word = min(after, key=lambda word: word["x0"] - date_word["x1"])
                row_y = ((date_word["top"] + date_word["bottom"]) / 2 + (weekday_word["top"] + weekday_word["bottom"]) / 2) / 2
                rows.append((int(date_word["text"]), date_word["x0"], row_y, weekday_word["x1"]))

        for day, row_x, row_y, weekday_x1 in rows:
            candidates = [heading for heading in headings if heading[2] < row_y + 1]
            if not candidates:
                continue
            month, heading_x, _heading_y = min(
                candidates,
                key=lambda item: (abs(item[1] - row_x) * 5 + (row_y - item[2]) * 0.08),
            )
            try:
                event_date = date(year, month, day)
            except ValueError:
                continue

            next_columns = [heading[1] for heading in headings if heading[1] > heading_x + 5]
            column_right = min(next_columns) - 4 if next_columns else page.width - 80
            row_types: set[str] = set()
            for rect in page.rects:
                fill = _normalise_rgb(rect.get("non_stroking_color"))
                if fill is None or not rect.get("fill"):
                    continue
                waste_type = next((key for key, colour in colour_map.items() if colour == fill), None)
                if waste_type is None:
                    continue
                if not (3 <= rect["height"] <= 18 and 3 <= rect["width"] <= 90):
                    continue
                centre_y = (rect["top"] + rect["bottom"]) / 2
                if abs(centre_y - row_y) > 5.0:
                    continue
                if rect["x0"] < weekday_x1 - 1 or rect["x0"] >= column_right:
                    continue
                row_types.add(waste_type)

            for line in lines:
                if not any(abs(((w["top"] + w["bottom"]) / 2) - row_y) <= 2.5 for w in line):
                    continue
                row_text = " ".join(str(w["text"]) for w in line)
                row_match = ROW_RE.search(row_text)
                if row_match and int(row_match.group(1)) == day:
                    row_types.update(_classify_all_waste_types(row_match.group(3)))

            for waste_type in row_types:
                event = WasteEvent(
                    uid=f"schoenmackers-{event_date.isoformat()}-{waste_type}",
                    summary=_summary_for(waste_type),
                    description="Aus dem offiziellen Schönmackers-PDF-Kalender übernommen.",
                    start=event_date,
                    end=event_date + timedelta(days=1),
                    waste_type=waste_type,
                )
                events[(event_date, waste_type)] = event

    return sorted(events.values(), key=lambda event: event.sort_key)


def parse_pdf_calendar(content: bytes, default_tz: tzinfo | None = None) -> list[WasteEvent]:
    """Extract pickup dates from text labels and coloured calendar markers."""
    if not content.startswith(b"%PDF"):
        raise ValueError("Die heruntergeladene Datei ist kein PDF-Kalender.")

    try:
        import pdfplumber

        with pdfplumber.open(BytesIO(content)) as document:
            vector_events = _parse_vector_calendar(document)
    except Exception as err:  # noqa: BLE001 - text fallback remains available
        _LOGGER.warning("Vektor-Auswertung des PDF-Kalenders fehlgeschlagen: %s", err)
        vector_events = []

    reader = PdfReader(BytesIO(content))
    all_events: dict[tuple[date, str], WasteEvent] = {
        (event.start, event.waste_type): event for event in vector_events
    }
    fallback_lines: list[tuple[int, str]] = []

    for page_number, page in enumerate(reader.pages):
        for event in _parse_positioned_page(page, page_number):
            all_events[(event.start, event.waste_type)] = event
        try:
            layout_text = page.extract_text(extraction_mode="layout") or ""
        except TypeError:
            layout_text = page.extract_text() or ""
        fallback_lines.extend((page_number, line) for line in layout_text.splitlines())

    for event in _parse_lines(fallback_lines):
        all_events[(event.start, event.waste_type)] = event

    result = sorted(all_events.values(), key=lambda event: event.sort_key)
    if not result:
        raise ValueError(
            "Im PDF wurden keine Abfuhrtermine erkannt. Der Kalender verwendet "
            "grafische Markierungen, die nicht zur Textauswertung passten."
        )
    return result
