"""Find the official municipal PDF calendars on Schönmackers' overview pages.

Pure helpers (no Home Assistant / aiohttp imports) so they can be tested offline.

What the public pages look like (checked against the live site):

* One overview page per year; every page links to the others in its navigation.
* Each municipality is a link to ``Abfallkalender_<Name>_<Jahr>[_<Zusatz>].pdf``.
* Umlauts are transliterated in file names (``Brueggen``, ``Bad-Muenstereifel``),
  several words are joined with hyphens (``Bedburg-Hau``).
* ``_LVP`` in the file name marks a calendar that only contains the yellow bin
  (Leichtverpackungen); the other fractions are not covered by that PDF.
* Some municipalities may publish one PDF per district ("Bezirk").

Matching is deliberately strict: a wrong municipality or an ambiguous district
would silently give wrong pickup dates, so such cases are rejected with a reason.
"""

from __future__ import annotations

from dataclasses import dataclass
from html.parser import HTMLParser
import re
import unicodedata
from urllib.parse import unquote, urljoin, urlparse

ALLOWED_HOST_SUFFIX = "schoenmackers.de"
_UMLAUTS = str.maketrans({"ä": "ae", "ö": "oe", "ü": "ue"})

# <prefix>_<name>_<year>[_<rest>]  e.g. Abfallkalender_Bedburg-Hau_2027_LVP, AK-Name-2022
_FILENAME_RE = re.compile(
    r"^(?:abfall[-_ ]?kalender|ak)[_\-\s]+(?P<name>.+?)[_\-\s]+(?P<year>20\d{2})(?P<rest>[_\-\s].*)?$",
    re.IGNORECASE,
)
# Suffix after the municipality name that denotes a district/part of the same municipality
_QUALIFIER_RE = re.compile(r"^(?:bezirk|teil|nord|sued|ost|west|mitte|ortsteile?)[a-z0-9]*$")
# County/region text that follows the municipality in link labels
_COUNTY_PREFIXES = ("kreis", "rhein", "kreisfreie")
_PDF_URL_RE = re.compile(r"""(?:https?://[^\s"'<>()]+|/[^\s"'<>()]*)\.pdf""", re.IGNORECASE)
_UPLOAD_DATE_RE = re.compile(r"/(20\d{2})/(\d{2})/")


def normalize_name(value: str) -> str:
    """Lower-case ASCII key: 'Brüggen' and 'Brueggen' both become 'brueggen'."""
    text = value.casefold().translate(_UMLAUTS)
    text = unicodedata.normalize("NFKD", text)
    text = "".join(char for char in text if not unicodedata.combining(char))
    return re.sub(r"[^a-z0-9]", "", text)


@dataclass(frozen=True, slots=True)
class PdfLink:
    url: str
    label: str = ""


@dataclass(frozen=True, slots=True)
class PdfCandidate:
    url: str
    score: int
    partial: bool
    note: str = ""


class _LinkParser(HTMLParser):
    """Collect anchors with their visible text, title and image alt text."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.links: list[tuple[str, str]] = []
        self._href: str | None = None
        self._label = ""

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        values = {key.lower(): value or "" for key, value in attrs}
        if tag == "a":
            self._href = values.get("href", "")
            self._label = values.get("title", "")
        elif tag == "img" and self._href is not None:
            self._label += " " + values.get("alt", "")

    def handle_data(self, data: str) -> None:
        if self._href is not None:
            self._label += " " + data

    def handle_endtag(self, tag: str) -> None:
        if tag == "a" and self._href is not None:
            self.links.append((self._href, " ".join(self._label.split())))
            self._href = None
            self._label = ""


def is_allowed_url(url: str) -> bool:
    """Only https downloads from the Schönmackers domain are followed."""
    parsed = urlparse(url)
    host = (parsed.hostname or "").casefold()
    return parsed.scheme == "https" and (
        host == ALLOWED_HOST_SUFFIX or host.endswith("." + ALLOWED_HOST_SUFFIX)
    )


def extract_links(html: str, base_url: str) -> tuple[list[PdfLink], list[str]]:
    """Return (PDF links, other calendar overview pages) found in ``html``."""
    parser = _LinkParser()
    parser.feed(html)

    pdfs: dict[str, PdfLink] = {}
    pages: list[str] = []
    for href, label in parser.links:
        if not href or href.startswith(("#", "tel:", "mailto:", "javascript:")):
            continue
        absolute = urljoin(base_url, href).split("#", 1)[0]
        if not is_allowed_url(absolute):
            continue
        path = unquote(urlparse(absolute).path)
        if path.casefold().endswith(".pdf"):
            pdfs.setdefault(absolute, PdfLink(absolute, label))
        elif "abfallkalender" in path.casefold() and absolute not in pages:
            pages.append(absolute)

    # Links that are not plain anchors (data attributes, scripts)
    for match in _PDF_URL_RE.finditer(html):
        absolute = urljoin(base_url, match.group(0))
        if is_allowed_url(absolute):
            pdfs.setdefault(absolute, PdfLink(absolute, ""))
    return list(pdfs.values()), pages


def _filename_parts(url: str) -> tuple[str, str, str] | None:
    """(name, year, rest) of an ``Abfallkalender_<Name>_<Jahr>[_…].pdf`` URL."""
    filename = unquote(urlparse(url).path).rsplit("/", 1)[-1]
    stem = re.sub(r"\.pdf$", "", filename, flags=re.IGNORECASE)
    match = _FILENAME_RE.match(stem)
    if not match:
        return None
    return match.group("name"), match.group("year"), match.group("rest") or ""


def _label_matches(label: str, wanted: str) -> bool:
    """'Musterstadt Kreis Beispiel (öffnet in neuem Tab)' matches 'musterstadt'; 'Bedburg-Hau …' does not match 'bedburg'."""
    cleaned = re.sub(r"\(.*?\)", "", label)
    normalized = normalize_name(cleaned)
    if not normalized.startswith(wanted):
        return False
    remainder = normalized[len(wanted):]
    return remainder == "" or remainder.startswith(_COUNTY_PREFIXES)


def _upload_date(url: str) -> tuple[int, int]:
    match = _UPLOAD_DATE_RE.search(url)
    return (int(match.group(1)), int(match.group(2))) if match else (0, 0)


def select_pdfs(
    links: list[PdfLink],
    municipality: str,
    year: int,
    hints: tuple[str, ...] = (),
) -> tuple[list[PdfCandidate], str | None]:
    """Choose the PDF(s) to try for a municipality and year.

    Returns ``(candidates, problem)``. Candidates are ordered best first; complete
    calendars come before partial ones (``_LVP``). If the choice would be a guess
    (several equally good PDFs, e.g. one per district without a matching hint),
    no candidates are returned and ``problem`` explains why.
    """
    wanted = normalize_name(municipality)
    if not wanted:
        return [], "Es ist keine Gemeinde angegeben."
    hint_keys = [key for key in (normalize_name(hint) for hint in hints) if key]

    found: dict[str, tuple[int, bool, str, str]] = {}  # url -> (score, partial, qualifier, note)
    for link in links:
        parts = _filename_parts(link.url)
        if parts is None or parts[1] != str(year):
            continue
        name_key = normalize_name(parts[0])
        rest_keys = [normalize_name(token) for token in re.split(r"[_\-\s]+", parts[2]) if token]
        partial = "lvp" in rest_keys

        qualifier = ""
        if name_key == wanted:
            score = 100
        elif _label_matches(link.label, wanted):
            score = 80
        elif name_key.startswith(wanted) and _QUALIFIER_RE.match(name_key[len(wanted):]):
            score = 60
            qualifier = name_key[len(wanted):]
            if any(qualifier in hint for hint in hint_keys):
                score += 20  # the district hint singles this PDF out
        else:
            continue

        note = (
            "Dieses PDF enthält nur die Leichtverpackungen (Gelbe Tonne/Sack); "
            "die übrigen Müllarten fehlen."
            if partial
            else ""
        )
        previous = found.get(link.url)
        if previous is None or score > previous[0]:
            found[link.url] = (score, partial, qualifier, note)

    if not found:
        return [], (
            f"Auf den Schönmackers-Übersichtsseiten wurde kein PDF-Kalender für "
            f"{municipality} ({year}) gefunden."
        )

    ordered = sorted(
        found.items(),
        key=lambda item: (item[1][1], -item[1][0], tuple(-v for v in _upload_date(item[0]))),
    )

    # Ambiguity check inside the best tier (same completeness, same score)
    best_partial, best_score = ordered[0][1][1], ordered[0][1][0]
    tier = [
        (url, data) for url, data in ordered if data[1] == best_partial and data[0] == best_score
    ]
    if len(tier) > 1:
        qualifiers = {data[2] for _, data in tier}
        if best_score < 100 or len(qualifiers) > 1:
            # several district PDFs and nothing identifies yours
            return [], (
                f"Für {municipality} ({year}) gibt es mehrere PDF-Kalender "
                f"({', '.join(sorted(q for q in qualifiers if q)) or 'mehrere Versionen'}), "
                "und der Bezirk lässt sich nicht eindeutig zuordnen."
            )
        # Same name, only differing in extra suffixes -> newest upload wins (already sorted)
        tier = tier[:1]

    candidates = [PdfCandidate(url, data[0], data[1], data[3]) for url, data in tier]
    candidates.extend(
        PdfCandidate(url, data[0], data[1], data[3])
        for url, data in ordered
        if (url, data) not in tier and data[0] >= 80 and data[1] != best_partial
    )
    return candidates, None
