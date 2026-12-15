"""High-level calendar loader: generated Schönmackers ICS first, PDF fallback."""

from __future__ import annotations

import asyncio
from datetime import date, datetime
import logging
from zoneinfo import ZoneInfo

from aiohttp import ClientError, ClientSession

from .ics_parser import WasteEvent, parse_ics
from .pdf_discovery import select_pdfs
from .pdf_parser import parse_pdf_calendar
from .source import async_collect_pdf_links, async_download_ics, async_download_pdf

_LOGGER = logging.getLogger(__name__)


async def async_load_calendar(
    session: ClientSession,
    municipality: str,
    timezone: ZoneInfo,
    direct_ics_url: str | None = None,
    selections: dict[str, str] | None = None,
    hints: tuple[str, ...] = (),
) -> tuple[list[WasteEvent], str, list[str]]:
    """Load all available ICS years, merging them into one event collection.

    Schönmackers creates the ICS file on demand through its Abfall.IO form;
    there is no stable per-address ICS URL. The municipal PDF calendars remain
    a fallback. ``hints`` (district/street names) help to pick the right PDF if
    a municipality publishes one per district.

    Returns ``(events, source, notes)``; ``notes`` explain limitations of the
    source (for example a PDF that does not cover all waste types).
    """
    ics_error: Exception | None = None
    try:
        ics_documents = await async_download_ics(
            session, municipality, direct_ics_url, selections
        )
        merged_ics: dict[tuple[date, str | None, str], WasteEvent] = {}
        for document in ics_documents:
            for event in await asyncio.to_thread(parse_ics, document, timezone):
                event_date = (
                    event.start.date()
                    if isinstance(event.start, datetime)
                    else event.start
                )
                merged_ics[(event_date, event.waste_type, event.uid)] = event
        ics_events = sorted(merged_ics.values(), key=lambda event: event.sort_key)
        if ics_events:
            return ics_events, "ICS", []
        ics_error = ValueError("Die ICS-Datei enthält keine Termine.")
    except (ClientError, TimeoutError, ValueError, OSError) as err:
        ics_error = err
        _LOGGER.warning(
            "ICS-Import für %s nicht verfügbar; PDF-Fallback wird versucht: %s",
            municipality,
            err,
        )

    current_year = datetime.now(timezone).year
    years = (current_year, current_year + 1)
    merged: dict[tuple[date, str | None], WasteEvent] = {}
    pdf_errors: list[str] = []
    notes: list[str] = []

    try:
        links = await async_collect_pdf_links(session, years)
    except (ClientError, TimeoutError, ValueError, OSError) as err:
        links = []
        pdf_errors.append(str(err))

    for year in years:
        if not links:
            break
        candidates, problem = select_pdfs(links, municipality, year, hints)
        if problem:
            pdf_errors.append(f"{year}: {problem}")
            _LOGGER.warning("PDF-Kalender %s/%s: %s", municipality, year, problem)
            continue

        for candidate in candidates:
            try:
                content = await async_download_pdf(session, candidate.url)
                # pypdf/pdfplumber arbeiten synchron und rechenintensiv: nicht im Event-Loop
                events = await asyncio.to_thread(parse_pdf_calendar, content, timezone)
            except Exception as err:  # noqa: BLE001 - try the next candidate/year
                pdf_errors.append(f"{year}: {type(err).__name__}: {err}")
                _LOGGER.warning(
                    "PDF-Kalender für %s/%s (%s) konnte nicht geladen oder gelesen werden: %s: %s",
                    municipality,
                    year,
                    candidate.url,
                    type(err).__name__,
                    err,
                )
                continue

            kept = 0
            for event in events:
                event_date = (
                    event.start.date()
                    if isinstance(event.start, datetime)
                    else event.start
                )
                if event_date.year == year:
                    merged[(event_date, event.waste_type)] = event
                    kept += 1
            if kept:
                _LOGGER.info("PDF-Kalender %s/%s verwendet: %s", municipality, year, candidate.url)
                if candidate.note and candidate.note not in notes:
                    notes.append(candidate.note)
                break

    events = sorted(merged.values(), key=lambda event: event.sort_key)
    if events:
        return events, "PDF", notes

    raise ValueError(
        f"Kein Kalender für {municipality} abrufbar. ICS: {ics_error}. "
        f"PDF: {'; '.join(pdf_errors) or 'keine PDF-Termine gefunden'}."
    )
