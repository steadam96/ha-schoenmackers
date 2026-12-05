"""High-level calendar loader: generated Schönmackers ICS first, PDF fallback."""

from __future__ import annotations

from datetime import date, datetime
import logging
from zoneinfo import ZoneInfo

from aiohttp import ClientError, ClientSession

from .ics_parser import WasteEvent, parse_ics
from .pdf_parser import parse_pdf_calendar
from .source import async_download_ics, async_download_pdf_calendar

_LOGGER = logging.getLogger(__name__)


async def async_load_calendar(
    session: ClientSession,
    municipality: str,
    timezone: ZoneInfo,
    direct_ics_url: str | None = None,
    selections: dict[str, str] | None = None,
) -> tuple[list[WasteEvent], str]:
    """Load all available ICS years, merging them into one event collection.

    Schönmackers creates the ICS file on demand through its Abfall.IO form;
    there is no stable per-address ICS URL.  The PDF remains a fallback.
    """
    ics_error: Exception | None = None
    try:
        ics_documents = await async_download_ics(
            session, municipality, direct_ics_url, selections
        )
        merged_ics: dict[tuple[date, str | None, str], WasteEvent] = {}
        for document in ics_documents:
            for event in parse_ics(document, timezone):
                event_date = (
                    event.start.date()
                    if isinstance(event.start, datetime)
                    else event.start
                )
                merged_ics[(event_date, event.waste_type, event.uid)] = event
        ics_events = sorted(merged_ics.values(), key=lambda event: event.sort_key)
        if ics_events:
            return ics_events, "ICS"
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

    for year in years:
        try:
            pdf_content = await async_download_pdf_calendar(session, municipality, year)
            events = parse_pdf_calendar(pdf_content, timezone)
            for event in events:
                event_date = (
                    event.start.date()
                    if isinstance(event.start, datetime)
                    else event.start
                )
                if event_date.year == year:
                    merged[(event_date, event.waste_type)] = event
        except Exception as err:  # noqa: BLE001 - attempt next published year
            pdf_errors.append(f"{year}: {type(err).__name__}: {err}")
            _LOGGER.warning(
                "PDF-Kalender für %s/%s konnte nicht geladen oder gelesen werden: %s: %s",
                municipality,
                year,
                type(err).__name__,
                err,
            )

    events = sorted(merged.values(), key=lambda event: event.sort_key)
    if events:
        return events, "PDF"

    raise ValueError(
        f"Kein Kalender für {municipality} abrufbar. ICS: {ics_error}. "
        f"PDF: {'; '.join(pdf_errors) or 'keine PDF-Termine gefunden'}."
    )
