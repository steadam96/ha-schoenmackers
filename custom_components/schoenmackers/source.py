"""Discover and download Schönmackers' official ICS export.

The site exposes a municipality selection form instead of a stable documented
ICS endpoint. An optional direct ICS URL is supported as an override for users
who obtain a stable download URL from the website.
"""

from __future__ import annotations

from html.parser import HTMLParser
import logging
import re

from aiohttp import ClientError, ClientSession, ClientTimeout

from .const import CALENDAR_INDEX_PAGES, MAX_INDEX_PAGES
from .pdf_discovery import PdfLink, extract_links, is_allowed_url

_LOGGER = logging.getLogger(__name__)


class _FormParser(HTMLParser):
    """Extract ordinary HTML forms, fields, select options and links."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.forms: list[dict] = []
        self.links: list[tuple[str, str]] = []
        self._form: dict | None = None
        self._select: dict | None = None
        self._option: dict | None = None
        self._button: dict | None = None
        self._in_anchor = False
        self._anchor_href = ""
        self._anchor_text = ""

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attrs_dict = {key.lower(): value or "" for key, value in attrs}
        if tag == "form":
            self._form = {
                "action": attrs_dict.get("action", ""),
                "method": attrs_dict.get("method", "get").lower(),
                "fields": [],
                "selects": [],
            }
            self.forms.append(self._form)
        elif tag == "input" and self._form is not None:
            kind = attrs_dict.get("type", "text").lower()
            name = attrs_dict.get("name", "")
            if name and kind not in {"file", "image", "reset"}:
                if kind in {"checkbox", "radio"} and "checked" not in attrs_dict:
                    return
                self._form["fields"].append((name, attrs_dict.get("value", "")))
        elif tag == "select" and self._form is not None:
            self._select = {
                "name": attrs_dict.get("name", ""),
                "options": [],
            }
            self._form["selects"].append(self._select)
        elif tag == "option" and self._select is not None:
            self._option = {
                "value": attrs_dict.get("value", ""),
                "text": "",
                "selected": "selected" in attrs_dict,
            }
        elif tag == "button" and self._form is not None and attrs_dict.get("name"):
            self._button = {
                "name": attrs_dict.get("name", ""),
                "value": attrs_dict.get("value", ""),
                "text": "",
            }
        elif tag == "a":
            self._in_anchor = True
            self._anchor_href = attrs_dict.get("href", "")
            self._anchor_text = ""

    def handle_data(self, data: str) -> None:
        if self._option is not None:
            self._option["text"] += data
        if self._in_anchor:
            self._anchor_text += data
        if self._button is not None:
            self._button["text"] += data

    def handle_endtag(self, tag: str) -> None:
        if tag == "option" and self._option is not None and self._select is not None:
            self._option["text"] = self._option["text"].strip()
            if not self._option["value"]:
                self._option["value"] = self._option["text"]
            self._select["options"].append(self._option)
            self._option = None
        elif tag == "select":
            self._select = None
        elif tag == "button" and self._button is not None and self._form is not None:
            button_value = self._button["value"] or self._button["text"].strip()
            self._form["fields"].append((self._button["name"], button_value))
            self._button = None
        elif tag == "form":
            self._form = None
            self._select = None
            self._option = None
        elif tag == "a":
            self.links.append((self._anchor_href, self._anchor_text.strip()))
            self._in_anchor = False
            self._anchor_href = ""
            self._anchor_text = ""


def _norm(value: str) -> str:
    return re.sub(r"[^a-z0-9]", "", value.casefold())


def _find_matching_form(forms: list[dict], municipality: str) -> tuple[dict, str] | None:
    target = _norm(municipality)
    for form in forms:
        for select in form["selects"]:
            for option in select["options"]:
                if _norm(option["text"]) == target or _norm(option["value"]) == target:
                    return form, select["name"]
    return None


def _form_payload(form: dict, selected_name: str, municipality: str) -> dict[str, str]:
    payload: dict[str, str] = {}
    for name, value in form["fields"]:
        payload[name] = value
    for select in form["selects"]:
        if not select["name"] or not select["options"]:
            continue
        option = next((o for o in select["options"] if o["selected"]), select["options"][0])
        payload[select["name"]] = option["value"]
    payload[selected_name] = next(
        option["value"]
        for select in form["selects"] if select["name"] == selected_name
        for option in select["options"]
        if _norm(option["text"]) == _norm(municipality) or _norm(option["value"]) == _norm(municipality)
    )
    return payload


def _looks_like_ics(body: bytes, content_type: str, disposition: str) -> bool:
    head = body[:256].lstrip(b"\xef\xbb\xbf \r\n").upper()
    return (
        b"BEGIN:VCALENDAR" in head
        or "text/calendar" in content_type.lower()
        or (".ics" in disposition.lower() and len(body) > 50)
    )


async def async_download_ics(
    session: ClientSession,
    municipality: str,
    direct_url: str | None = None,
    selections: dict[str, str] | None = None,
) -> list[str]:
    """Download generated ICS calendar files using the official Abfall.IO form."""
    if direct_url:
        async with session.get(direct_url, timeout=ClientTimeout(total=35)) as response:
            response.raise_for_status()
            body = await response.read()
            if not _looks_like_ics(
                body,
                response.headers.get("Content-Type", ""),
                response.headers.get("Content-Disposition", ""),
            ):
                raise ValueError("Die angegebene URL hat keine ICS-Kalenderdatei geliefert.")
            return [body.decode("utf-8-sig", errors="replace")]

    if not selections:
        raise ValueError(
            "Der Schönmackers-ICS-Export benötigt Gemeinde, Ortsteil, Straße und Hausnummer."
        )

    from .abfall_io import async_download_calendars

    return await async_download_calendars(session, selections)


async def _async_fetch_text(session: ClientSession, url: str) -> tuple[str, str]:
    async with session.get(url, timeout=ClientTimeout(total=25)) as response:
        response.raise_for_status()
        return str(response.url), await response.text()


async def async_collect_pdf_links(session: ClientSession, years: tuple[int, ...]) -> list[PdfLink]:
    """Read the public calendar overview pages and return all PDF links found.

    The pages link to each other (one page per year), so starting from a few known
    addresses is enough to discover the page of another year. The number of
    fetched pages is capped.
    """
    queue: list[str] = []
    for template in CALENDAR_INDEX_PAGES:
        for year in years:
            url = template.format(year=year)
            if url not in queue:
                queue.append(url)

    visited: set[str] = set()
    links: dict[str, PdfLink] = {}
    fetched = 0
    last_error: Exception | None = None
    while queue and fetched < MAX_INDEX_PAGES:
        url = queue.pop(0)
        if url in visited or not is_allowed_url(url):
            continue
        visited.add(url)
        try:
            final_url, html = await _async_fetch_text(session, url)
        except (ClientError, TimeoutError) as err:
            last_error = err
            _LOGGER.debug("Kalenderseite %s nicht abrufbar: %s", url, err)
            continue
        fetched += 1
        visited.add(final_url)
        pdf_links, page_links = extract_links(html, final_url)
        for link in pdf_links:
            links.setdefault(link.url, link)
        for page in page_links:
            if page not in visited and page not in queue:
                queue.append(page)

    if not links:
        raise ValueError(
            "Auf den Schönmackers-Kalenderseiten wurden keine PDF-Kalender gefunden"
            + (f" ({last_error})." if last_error else ".")
        )
    return list(links.values())


async def async_download_pdf(session: ClientSession, url: str) -> bytes:
    """Download one PDF calendar (https, Schönmackers domain only)."""
    if not is_allowed_url(url):
        raise ValueError(f"Die PDF-Adresse {url} liegt nicht auf der Schönmackers-Domain.")
    async with session.get(url, timeout=ClientTimeout(total=40)) as response:
        response.raise_for_status()
        content = await response.read()
    if not content.startswith(b"%PDF"):
        raise ValueError("Schönmackers hat keine gültige PDF-Datei geliefert.")
    return content
