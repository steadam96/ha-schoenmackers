"""Discover and download Schönmackers' official ICS export.

The site exposes a municipality selection form instead of a stable documented
ICS endpoint. An optional direct ICS URL is supported as an override for users
who obtain a stable download URL from the website.
"""

from __future__ import annotations

from html.parser import HTMLParser
import re
from urllib.parse import unquote, urljoin, urlparse

from aiohttp import ClientError, ClientSession, ClientTimeout

from .const import CALENDAR_INDEX_PAGE, FALLBACK_MUNICIPALITIES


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


class _CalendarLinkParser(HTMLParser):
    """Collect PDF links and their visible/accessibility labels."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.links: list[tuple[str, str]] = []
        self._href: str | None = None
        self._label = ""

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attrs_dict = {key.lower(): value or "" for key, value in attrs}
        if tag == "a":
            self._href = attrs_dict.get("href", "")
            self._label = attrs_dict.get("title", "")
        elif tag == "img" and self._href is not None:
            self._label += " " + attrs_dict.get("alt", "")

    def handle_data(self, data: str) -> None:
        if self._href is not None:
            self._label += " " + data

    def handle_endtag(self, tag: str) -> None:
        if tag == "a" and self._href is not None:
            self.links.append((self._href, " ".join(self._label.split())))
            self._href = None
            self._label = ""


def _norm(value: str) -> str:
    return re.sub(r"[^a-z0-9]", "", value.casefold())


def _municipalities_from_html(html: str, parser: _FormParser) -> list[str]:
    options: list[str] = []
    for form in parser.forms:
        for select in form["selects"]:
            labels = [o["text"] for o in select["options"] if o["text"]]
            if any(_norm(label) == "alpen" for label in labels):
                options = labels
                break
        if options:
            break

    if options:
        ignored = {"bitte auswählen", "bitte auswählen...", "stadt/gemeinde"}
        result = sorted({item for item in options if item.casefold() not in ignored}, key=str.casefold)
        if result:
            return result

    match = re.search(
        r"Diesen Service können Sie für folgende Abfuhrorte nutzen\s*:\s*(.*?)\.",
        re.sub(r"<[^>]+>", " ", html),
        flags=re.IGNORECASE | re.DOTALL,
    )
    if match:
        names = [name.strip() for name in match.group(1).split(",") if name.strip()]
        if len(names) >= 5:
            return sorted(set(names), key=str.casefold)
    return FALLBACK_MUNICIPALITIES


async def async_get_municipalities(session: ClientSession) -> list[str]:
    """Return all municipality names offered by the live Abfall.IO widget."""
    from .abfall_io import async_get_municipality_options

    return [option.label for option in await async_get_municipality_options(session)]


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


async def async_get_pdf_calendar_url(
    session: ClientSession, municipality: str, year: int
) -> str:
    """Find the official PDF calendar link for a municipality and year."""
    wanted = _norm(municipality)

    if wanted == "alpen" and year == 2026:
        return (
            "https://www.schoenmackers.de/app/uploads/2026/11/"
            "Abfallkalender_Alpen_2026.pdf"
        )
    if wanted == "alpen" and year == 2027:
        return (
            "https://www.schoenmackers.de/app/uploads/2026/12/"
            "Abfallkalender_Alpen_2027.pdf"
        )

    try:
        async with session.get(
            CALENDAR_INDEX_PAGE, timeout=ClientTimeout(total=25)
        ) as response:
            response.raise_for_status()
            index_url = str(response.url)
            html = await response.text()
    except (ClientError, TimeoutError) as err:
        raise ValueError("Die Schönmackers-Kalenderübersicht ist nicht erreichbar.") from err

    parser = _CalendarLinkParser()
    parser.feed(html)
    for href, label in parser.links:
        absolute = urljoin(index_url, href)
        parsed = urlparse(absolute)
        path = unquote(parsed.path)
        if not path.casefold().endswith(".pdf") or str(year) not in path:
            continue

        filename = path.rsplit("/", 1)[-1]
        stem = re.sub(r"\.pdf$", "", filename, flags=re.IGNORECASE)
        match = re.search(
            rf"abfallkalender[_-](.+?)[_-]{year}(?:[_-].*)?$",
            stem,
            flags=re.IGNORECASE,
        )
        filename_municipality = match.group(1) if match else ""
        candidates = {_norm(filename_municipality), _norm(label)}
        candidates.discard("")
        if wanted in candidates or any(
            candidate.startswith(wanted) and len(candidate) <= len(wanted) + 10
            for candidate in candidates
        ):
            return absolute

    raise ValueError(
        f"Für {municipality} wurde auf der Schönmackers-Jahresübersicht "
        f"kein PDF-Abfallkalender für {year} gefunden."
    )


async def async_download_pdf_calendar(
    session: ClientSession, municipality: str, year: int
) -> bytes:
    """Download the official annual PDF calendar for a municipality."""
    url = await async_get_pdf_calendar_url(session, municipality, year)
    async with session.get(url, timeout=ClientTimeout(total=40)) as response:
        response.raise_for_status()
        content = await response.read()
    if not content.startswith(b"%PDF"):
        raise ValueError("Schönmackers hat keine gültige PDF-Datei geliefert.")
    return content
