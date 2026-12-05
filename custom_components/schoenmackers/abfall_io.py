"""Client for the Abfall.IO widget embedded on Schönmackers' website.

The ICS export is a generated POST response, not a permanent calendar URL.
This module follows the same selection cascade as the official widget:
municipality -> district -> street -> house number -> waste fractions -> ICS.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from html import unescape
from html.parser import HTMLParser
import logging
import re
from typing import Any
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from aiohttp import ClientError, ClientSession, ClientTimeout

from .const import ICS_LANDING_PAGE

_LOGGER = logging.getLogger(__name__)
_API_HOST = "api.abfall.io"
_SITE_ORIGIN = "https://www.schoenmackers.de"
_API_REFERER = f"{_SITE_ORIGIN}/"
_API_USER_AGENT = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10.15; rv:160.0) "
    "Gecko/20100101 Firefox/160.0"
)
_API_HEADERS = {
    "Referer": _API_REFERER,
    "User-Agent": _API_USER_AGENT,
    "Accept": "*/*",
}
_FALLBACK_WIDGET_URL = (
    "https://api.abfall.io/?key=e5543a3e190cb8d91c645660ad60965f"
    "&modus=d6c5855a62cf32a4dadbc2831f0f295f"
)
_TIMEOUT = ClientTimeout(total=35)

_SELECTION_STEPS = (
    ("f_id_kommune", "auswahl_kommune_set"),
    ("f_id_bezirk", "auswahl_bezirk_set"),
    ("f_id_strasse", "auswahl_strasse_set"),
    ("f_id_strasse_hnr", "auswahl_hnr_set"),
)


@dataclass
class _Option:
    label: str
    value: str
    selected: bool = False


@dataclass
class _ParsedPage:
    scripts: list[str] = field(default_factory=list)
    inputs: list[dict[str, str]] = field(default_factory=list)
    selects: dict[str, list[_Option]] = field(default_factory=dict)
    _current_select: str | None = None
    _current_option: dict[str, Any] | None = None


class _WidgetHTMLParser(HTMLParser):
    """Extract the small subset of HTML controls used by the widget."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.page = _ParsedPage()

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attr = {key.lower(): (value or "") for key, value in attrs}
        if tag == "script" and attr.get("src"):
            self.page.scripts.append(unescape(attr["src"]))
        elif tag == "input":
            self.page.inputs.append(attr)
        elif tag == "select":
            name = attr.get("name")
            if name:
                self.page.selects[name] = []
                self.page._current_select = name
        elif tag == "option" and self.page._current_select:
            self.page._current_option = {
                "value": attr.get("value", ""),
                "label": "",
                "selected": "selected" in attr,
            }

    def handle_data(self, data: str) -> None:
        if self.page._current_option is not None:
            self.page._current_option["label"] += data

    def handle_endtag(self, tag: str) -> None:
        if tag == "option" and self.page._current_option is not None:
            current = self.page._current_option
            label = " ".join(str(current["label"]).split())
            value = str(current["value"]) or label
            if self.page._current_select:
                self.page.selects[self.page._current_select].append(
                    _Option(label=label, value=value, selected=bool(current["selected"]))
                )
            self.page._current_option = None
        elif tag == "select":
            self.page._current_select = None


def _parse_html(html: str) -> _ParsedPage:
    parser = _WidgetHTMLParser()
    parser.feed(html)
    return parser.page


def _select_options(page: _ParsedPage, field_name: str) -> list[_Option]:
    return [
        option
        for option in page.selects.get(field_name, [])
        if option.value not in {"", "0"} and option.label.casefold() not in {
            "bitte auswählen", "bitte auswählen..."
        }
    ]


def _input_value(page: _ParsedPage, name: str) -> str | None:
    for item in page.inputs:
        if item.get("name") == name:
            return item.get("value", "")
    return None


def _input_values(page: _ParsedPage, name: str) -> list[str]:
    return [
        item.get("value", "")
        for item in page.inputs
        if item.get("name") == name
    ]


def _with_action(url: str, action: str) -> str:
    parts = urlsplit(url)
    query = [(key, value) for key, value in parse_qsl(parts.query, keep_blank_values=True) if key != "waction"]
    query.append(("waction", action))
    return urlunsplit((parts.scheme, parts.netloc, parts.path, urlencode(query), parts.fragment))


async def _response_text(response) -> str:
    response.raise_for_status()
    raw = await response.read()
    return raw.decode(response.charset or "utf-8", errors="replace")


async def _discover_widget_url(session: ClientSession) -> str:
    """Discover the live widget endpoint from the official page scripts."""
    async with session.get(
        ICS_LANDING_PAGE,
        headers={"User-Agent": _API_USER_AGENT},
        timeout=_TIMEOUT,
    ) as response:
        html = await _response_text(response)

    page = _parse_html(html)
    script_url = next(
        (
            src for src in page.scripts
            if urlsplit(src).hostname == _API_HOST and parse_qsl(urlsplit(src).query)
        ),
        None,
    )
    if not script_url:
        _LOGGER.warning(
            "Das Widget-Script wurde auf der Schönmackers-Seite nicht erkannt; "
            "verwende den bestätigten Widget-Endpunkt als Fallback."
        )
        return _FALLBACK_WIDGET_URL

    async with session.get(script_url, headers=_API_HEADERS, timeout=_TIMEOUT) as response:
        if response.status == 403:
            _LOGGER.warning(
                "Abfall.IO blockiert den Bootstrap-GET (HTTP 403). "
                "Verwende den im offiziellen Schönmackers-Browserrequest bestätigten Widget-Endpunkt."
            )
            return _FALLBACK_WIDGET_URL
        bootstrap_js = await _response_text(response)

    candidates = re.findall(
        r"""https://api\.abfall\.io/\?[^'"<>\\\s]+""",
        unescape(bootstrap_js),
        flags=re.IGNORECASE,
    )
    widget_loader_url = next(
        (url for url in candidates if "modus=" in url),
        None,
    )
    if not widget_loader_url:
        raise ValueError("Die Abfall.IO-Widget-Konfiguration konnte nicht geladen werden.")

    async with session.get(widget_loader_url, headers=_API_HEADERS, timeout=_TIMEOUT) as response:
        if response.status == 403:
            _LOGGER.warning(
                "Abfall.IO blockiert den Widget-Loader (HTTP 403). "
                "Verwende den bestätigten Schönmackers-Widget-Endpunkt als Fallback."
            )
            return _FALLBACK_WIDGET_URL
        loader_js = await _response_text(response)

    match = re.search(
        r"""['"]wurl['"]\s*:\s*['"]([^'"]+)['"]""",
        loader_js,
        flags=re.IGNORECASE,
    )
    if not match:
        _LOGGER.warning(
            "Die dynamische Abfall.IO-Formularadresse fehlt; verwende den "
            "bestätigten Schönmackers-Widget-Endpunkt als Fallback."
        )
        return _FALLBACK_WIDGET_URL

    widget_url = unescape(match.group(1))
    parsed = urlsplit(widget_url)
    if parsed.scheme != "https" or parsed.hostname != _API_HOST:
        raise ValueError("Das Schönmackers-Widget hat eine unerwartete API-Adresse geliefert.")
    return widget_url


@dataclass
class _WidgetState:
    widget_url: str
    token_name: str
    token_value: str
    page: _ParsedPage
    history: list[tuple[str, str, str]] = field(default_factory=list)


async def _async_initialize(session: ClientSession) -> _WidgetState:
    widget_url = await _discover_widget_url(session)
    init_url = _with_action(widget_url, "init")
    headers = {
        **_API_HEADERS,
        "Origin": _SITE_ORIGIN,
    }
    async with session.post(init_url, headers=headers, timeout=_TIMEOUT) as response:
        html = await _response_text(response)

    page = _parse_html(html)
    token = next(
        (
            item for item in page.inputs
            if item.get("type") == "hidden"
            and item.get("name")
            and item.get("name") != "f_posts_json[]"
            and len(item.get("value", "")) == 32
        ),
        None,
    )
    if token is None:
        raise ValueError("Das Schönmackers-Formular enthält kein gültiges Sitzungstoken.")
    if not _select_options(page, "f_id_kommune"):
        raise ValueError("Die Gemeindeliste konnte nicht aus dem Schönmackers-Formular gelesen werden.")

    return _WidgetState(
        widget_url=widget_url,
        token_name=token["name"],
        token_value=token["value"],
        page=page,
    )


def _history_payload(state: _WidgetState) -> list[tuple[str, str]]:
    payload: list[tuple[str, str]] = [(state.token_name, state.token_value)]
    for field_name, selected_value, snapshot in state.history:
        payload.append((field_name, selected_value))
        payload.append(("f_posts_json[]", snapshot))
    return payload


async def _async_post_form(
    session: ClientSession,
    state: _WidgetState,
    action: str,
    payload: list[tuple[str, str]],
) -> _ParsedPage:
    url = _with_action(state.widget_url, action)
    headers = {
        **_API_HEADERS,
        "Origin": _SITE_ORIGIN,
    }
    async with session.post(url, data=payload, headers=headers, timeout=_TIMEOUT) as response:
        html = await _response_text(response)

    page = _parse_html(html)
    if not page.selects and not page.inputs:
        raise ValueError(f"Abfall.IO hat für den Schritt {action} keine Formularfelder geliefert.")
    return page


async def _async_choose(
    session: ClientSession,
    state: _WidgetState,
    field_name: str,
    value: str,
    action: str,
) -> _ParsedPage:
    payload = _history_payload(state)
    payload.append((field_name, value))
    page = await _async_post_form(session, state, action, payload)

    snapshots = _input_values(page, "f_posts_json[]")
    if not snapshots:
        raise ValueError(f"Die Abfall.IO-Antwort für {field_name} enthält keinen Formularstatus.")
    state.history.append((field_name, value, snapshots[0]))
    state.page = page
    return page


async def async_get_municipality_options(session: ClientSession) -> list[_Option]:
    state = await _async_initialize(session)
    return _select_options(state.page, "f_id_kommune")


async def async_get_next_options(
    session: ClientSession,
    selections: dict[str, str],
    target_field: str,
) -> list[_Option]:
    """Replay earlier choices and return the next dynamic dropdown options."""
    state = await _async_initialize(session)
    for field_name, action in _SELECTION_STEPS:
        if field_name == target_field:
            return _select_options(state.page, target_field)
        value = selections.get(field_name)
        if value is None:
            raise ValueError(f"Für den Formularschritt {target_field} fehlt die Auswahl {field_name}.")
        page = await _async_choose(session, state, field_name, value, action)
        if target_field in page.selects:
            return _select_options(page, target_field)

    raise ValueError(f"Das Feld {target_field} wurde im Schönmackers-Formular nicht gefunden.")


def _checked_checkboxes(page: _ParsedPage) -> list[tuple[str, str]]:
    values = []
    for item in page.inputs:
        if (
            item.get("type") == "checkbox"
            and item.get("name", "").startswith("f_id_abfalltyp_")
            and "checked" in item
            and item.get("value")
        ):
            values.append((item["name"], item["value"]))
    return values


def _selected_option_value(page: _ParsedPage, field_name: str) -> str | None:
    options = page.selects.get(field_name, [])
    selected = next((option for option in options if option.selected), None)
    if selected:
        return selected.value
    return options[0].value if options else None


async def _async_export_period(
    session: ClientSession,
    selections: dict[str, str],
    period: str,
) -> str:
    state = await _async_initialize(session)
    for field_name, action in _SELECTION_STEPS:
        value = selections.get(field_name)
        if value is None:
            raise ValueError(f"Für den ICS-Export fehlt die erforderliche Auswahl {field_name}.")
        await _async_choose(session, state, field_name, value, action)

    page = state.page
    checkboxes = _checked_checkboxes(page)
    if not checkboxes:
        raise ValueError("Für diese Adresse wurden keine auswählbaren Abfallarten zurückgegeben.")

    index_max = _input_value(page, "f_abfallarten_index_max")
    fractions = _input_value(page, "f_abfallarten")
    export_value = _selected_option_value(page, "f_export_als")
    if not index_max or not fractions or not export_value:
        raise ValueError("Die Abfallarten- oder ICS-Exportfelder fehlen im Schönmackers-Formular.")

    fraction_payload = _history_payload(state)
    fraction_payload.extend(checkboxes)
    fraction_payload.append(("f_abfallarten_index_max", index_max))
    fraction_payload.append(("f_abfallarten", fractions))
    fraction_payload.append(("f_zeitraum", period))
    fraction_payload.append(("f_export_als", export_value))

    updated_page = await _async_post_form(
        session, state, "auswahl_fraktionen_set", fraction_payload
    )
    updated_snapshots = _input_values(updated_page, "f_posts_json[]")
    if not updated_snapshots:
        raise ValueError("Abfall.IO hat den Abfallarten-Auswahlschritt nicht bestätigt.")

    updated_checkboxes = _checked_checkboxes(updated_page) or checkboxes
    updated_index_max = _input_value(updated_page, "f_abfallarten_index_max") or index_max
    updated_fractions = _input_value(updated_page, "f_abfallarten") or fractions
    updated_export_value = _selected_option_value(updated_page, "f_export_als") or export_value

    export_payload = _history_payload(state)
    export_payload.extend(updated_checkboxes)
    export_payload.append(("f_abfallarten_index_max", updated_index_max))
    export_payload.append(("f_posts_json[]", updated_snapshots[0]))
    export_payload.append(("f_abfallarten", updated_fractions))
    export_payload.append(("f_zeitraum", period))
    export_payload.append(("f_export_als", updated_export_value))

    url = _with_action(state.widget_url, "export_ics")
    headers = {
        **_API_HEADERS,
        "Origin": _SITE_ORIGIN,
        "Accept": "text/calendar,*/*",
    }
    async with session.post(url, data=export_payload, headers=headers, timeout=_TIMEOUT) as response:
        response.raise_for_status()
        body = await response.read()
        content_type = response.headers.get("Content-Type", "")
        disposition = response.headers.get("Content-Disposition", "")
    head = body[:256].lstrip(b"\xef\xbb\xbf \r\n").upper()
    if b"BEGIN:VCALENDAR" not in head and "text/calendar" not in content_type.casefold():
        raise ValueError(
            "Der Schönmackers-Export hat keine ICS-Datei zurückgegeben "
            f"(Content-Type: {content_type or 'unbekannt'}; Datei: {disposition or 'unbekannt'})."
        )
    return body.decode("utf-8-sig", errors="replace")


async def async_download_calendars(
    session: ClientSession,
    selections: dict[str, str],
) -> list[str]:
    """Download all years currently offered by the official ICS widget."""
    state = await _async_initialize(session)
    for field_name, action in _SELECTION_STEPS:
        value = selections.get(field_name)
        if value is None:
            raise ValueError(f"Für den ICS-Export fehlt die erforderliche Auswahl {field_name}.")
        await _async_choose(session, state, field_name, value, action)

    periods = [
        option.value
        for option in state.page.selects.get("f_zeitraum", [])
        if re.fullmatch(r"\d{8}-\d{8}", option.value)
    ]
    if not periods:
        raise ValueError("Schönmackers hat keine Kalenderjahre für den ICS-Export bereitgestellt.")

    calendars: list[str] = []
    errors: list[str] = []
    for period in periods:
        try:
            calendars.append(await _async_export_period(session, selections, period))
        except (ClientError, TimeoutError, ValueError) as err:
            errors.append(f"{period[:4]}: {err}")

    if not calendars:
        raise ValueError("Kein ICS-Kalender konnte geladen werden: " + "; ".join(errors))
    if errors:
        _LOGGER.warning("Einige Schönmackers-Jahreskalender konnten nicht geladen werden: %s", "; ".join(errors))
    return calendars
