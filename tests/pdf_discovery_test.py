"""PDF discovery: umlauts, look-alike names, LVP, district PDFs, safety, crawling, full flow."""
import asyncio
from datetime import date, datetime, timedelta
import sys
import types

from _pkg import load_package

try:  # tests run without aiohttp installed
    import aiohttp  # noqa: F401
except ImportError:
    stub = types.ModuleType("aiohttp")
    stub.ClientError = type("ClientError", (Exception,), {})
    stub.ClientSession = object
    stub.ClientTimeout = lambda **kw: None
    sys.modules["aiohttp"] = stub

load_package()

from aiohttp import ClientError  # noqa: E402
from zoneinfo import ZoneInfo  # noqa: E402

from custom_components.schoenmackers import calendar_source, source  # noqa: E402
from custom_components.schoenmackers.ics_parser import WasteEvent  # noqa: E402
from custom_components.schoenmackers.pdf_discovery import (  # noqa: E402
    PdfLink, extract_links, is_allowed_url, normalize_name, select_pdfs,
)

TZ = ZoneInfo("Europe/Berlin")
Y = datetime.now(TZ).year
BASE = "https://www.schoenmackers.de/app/uploads/2026/12/"


def anchor(file, name, county="Kreis Beispiel"):
    return (f'<li><a href="{BASE}{file}"><span>{name}</span><span>{county}</span>'
            f'<span class="sr">(öffnet in neuem Tab)</span></a></li>')


# Dateinamen wie auf der echten Seite: Umlaute ersetzt, Bindestrich, _LVP
FILES = [
    ("Abfallkalender_Brueggen_{y}.pdf", "Brüggen"),
    ("Abfallkalender_Bad-Muenstereifel_{y}.pdf", "Bad Münstereifel"),
    ("Abfallkalender_Uebach-Palenberg_{y}.pdf", "Übach-Palenberg"),
    ("Abfallkalender_Hueckelhoven_{y}.pdf", "Hückelhoven"),
    ("Abfallkalender_Vettweiss_{y}_LVP.pdf", "Vettweiß"),
    ("Abfallkalender_Neukirchen-Vluyn_{y}.pdf", "Neukirchen-Vluyn"),
    ("Abfallkalender_Bedburg_{y}_LVP.pdf", "Bedburg"),
    ("Abfallkalender_Bedburg-Hau_{y}.pdf", "Bedburg-Hau"),
    ("Abfallkalender_Musterdorf_{y}.pdf", "Musterdorf"),
]


def page(year, extra=""):
    items = "".join(anchor(f.format(y=year), n) for f, n in FILES)
    nav = ('<a href="/rund-um-service-abfallkalender/">Abfallkalender 2026</a>'
           f'<a href="/rund-um-service-abfallkalender-{Y + 1}/">Abfallkalender {Y + 1}</a>'
           '<a href="tel:08001747474">Telefon</a><a href="#top">oben</a>'
           '<a href="https://www.schoenmackers.de/downloads/">Downloads</a>')
    return f"<html><body><nav>{nav}</nav><ul>{items}{extra}</ul></body></html>"


def links_for(year, extra=""):
    pdfs, _ = extract_links(page(year, extra), "https://www.schoenmackers.de/rund-um-service-abfallkalender/")
    return pdfs


def pick(links, municipality, year=Y, hints=()):
    candidates, problem = select_pdfs(links, municipality, year, hints)
    return [c.url.rsplit("/", 1)[-1] for c in candidates], problem


# --- Normalisierung
assert normalize_name("Brüggen") == normalize_name("Brueggen") == "brueggen"
assert normalize_name("Vettweiß") == normalize_name("Vettweiss") == "vettweiss"
assert normalize_name("Bad  Münstereifel") == normalize_name("Bad-Muenstereifel") == "badmuenstereifel"
assert normalize_name("Übach-Palenberg") == "uebachpalenberg"

# --- Links extrahieren: nur Schönmackers-https, Navigation liefert Seiten, kein tel:/#
links = links_for(Y, extra=(
    '<a href="https://evil.example/Abfallkalender_Musterdorf_%d.pdf">x</a>'
    '<a href="http://www.schoenmackers.de/app/uploads/Abfallkalender_Musterdorf_%d.pdf">x</a>'
    '<div data-file="/app/uploads/2026/12/Abfallkalender_Datenattribut_%d.pdf"></div>' % (Y, Y, Y)))
pdfs, pages = extract_links(page(Y), "https://www.schoenmackers.de/rund-um-service-abfallkalender/")
assert len(pdfs) == len(FILES), len(pdfs)
assert "https://www.schoenmackers.de/rund-um-service-abfallkalender/" in pages
assert f"https://www.schoenmackers.de/rund-um-service-abfallkalender-{Y + 1}/" in pages
assert not any("downloads" in p or p.startswith("tel") for p in pages)
assert not any("evil.example" in l.url or l.url.startswith("http://") for l in links)
assert any("Datenattribut" in l.url for l in links)                 # auch ohne <a>
assert not is_allowed_url("https://schoenmackers.de.evil.example/x.pdf")
assert is_allowed_url("https://schoenmackers.de/x.pdf")

# --- Umlaut-Gemeinden werden gefunden (vorher unmöglich)
for muni, expected in [
    ("Brüggen", "Abfallkalender_Brueggen_%d.pdf"), ("Brueggen", "Abfallkalender_Brueggen_%d.pdf"),
    ("Bad Münstereifel", "Abfallkalender_Bad-Muenstereifel_%d.pdf"),
    ("Übach-Palenberg", "Abfallkalender_Uebach-Palenberg_%d.pdf"),
    ("Hückelhoven", "Abfallkalender_Hueckelhoven_%d.pdf"),
    ("Neukirchen-Vluyn", "Abfallkalender_Neukirchen-Vluyn_%d.pdf"),
    ("Musterdorf", "Abfallkalender_Musterdorf_%d.pdf"),
]:
    names, problem = pick(links_for(Y), muni)
    assert problem is None and names == [expected % Y], (muni, names, problem)

# --- Ähnliche Namen werden nicht verwechselt
assert pick(links_for(Y), "Bedburg-Hau") == ([f"Abfallkalender_Bedburg-Hau_{Y}.pdf"], None)
names, _ = pick(links_for(Y), "Bedburg")
assert names == [f"Abfallkalender_Bedburg_{Y}_LVP.pdf"]            # nicht Bedburg-Hau
candidates, _ = select_pdfs(links_for(Y), "Bedburg", Y)
assert candidates[0].partial and "Leichtverpackungen" in candidates[0].note
candidates, _ = select_pdfs(links_for(Y), "Vettweiß", Y)
assert candidates[0].partial

# --- Unbekannte Gemeinde / falsches Jahr: klare Ablehnung statt Raten
names, problem = pick(links_for(Y), "Beispielstadt")
assert names == [] and "kein PDF-Kalender" in problem
names, problem = pick(links_for(Y), "Brüggen", year=Y + 5)
assert names == [] and problem
assert pick(links_for(Y), "Bed")[0] == []                          # Präfix allein reicht nicht

# --- Vollständiges PDF vor LVP-PDF derselben Gemeinde
both = [PdfLink(BASE + f"Abfallkalender_Testheim_{Y}_LVP.pdf"), PdfLink(BASE + f"Abfallkalender_Testheim_{Y}.pdf")]
names, _ = pick(both, "Testheim")
assert names == [f"Abfallkalender_Testheim_{Y}.pdf", f"Abfallkalender_Testheim_{Y}_LVP.pdf"], names

# --- Neuere Version derselben Datei gewinnt, keine Mehrdeutigkeit
versions = [
    PdfLink(f"https://www.schoenmackers.de/app/uploads/2026/11/Abfallkalender_Testheim_{Y}.pdf"),
    PdfLink(f"https://www.schoenmackers.de/app/uploads/2026/12/Abfallkalender_Testheim_{Y}_v2.pdf"),
]
names, problem = pick(versions, "Testheim")
assert problem is None and names[0] == f"Abfallkalender_Testheim_{Y}_v2.pdf", names

# --- Ältere Namensschemata (AK-Name-Jahr)
old = [PdfLink("https://www.schoenmackers.de/wp-content/uploads/2021/12/AK-Musterdorf-2022.pdf")]
assert pick(old, "Musterdorf", year=2022)[0] == ["AK-Musterdorf-2022.pdf"]

# --- Mehrere Bezirks-PDFs: ohne Hinweis nicht raten, mit Hinweis eindeutig
districts = [PdfLink(BASE + f"Abfallkalender_Beispielstadt-Bezirk-1_{Y}.pdf"),
             PdfLink(BASE + f"Abfallkalender_Beispielstadt-Bezirk-2_{Y}.pdf")]
names, problem = pick(districts, "Beispielstadt")
assert names == [] and "Bezirk" in problem and "nicht eindeutig" in problem, problem
assert pick(districts, "Beispielstadt", hints=("Bezirk 2",)) == ([f"Abfallkalender_Beispielstadt-Bezirk-2_{Y}.pdf"], None)
assert pick(districts, "Beispielstadt", hints=("Nordstraße", "Ortsteil Süd"))[0] == []
assert pick(districts[:1], "Beispielstadt")[0] == [f"Abfallkalender_Beispielstadt-Bezirk-1_{Y}.pdf"]   # einziger Bezirk


# --- Netzwerk: begrenzter Crawl über Navigationslinks
class Response:
    def __init__(self, url, body):
        self.url, self._body = url, body

    def raise_for_status(self):
        if self._body is None:
            raise ClientError("404")

    async def text(self):
        return self._body

    async def read(self):
        return self._body


class Ctx:
    def __init__(self, response):
        self.response = response

    async def __aenter__(self):
        return self.response

    async def __aexit__(self, *exc):
        return False


class FakeSession:
    def __init__(self, files):
        self.files, self.requested = files, []

    def get(self, url, timeout=None):
        self.requested.append(url)
        body = self.files.get(url)
        if isinstance(body, Exception):
            raise body
        return Ctx(Response(url, body))


P26 = "https://www.schoenmackers.de/rund-um-service-abfallkalender/"
P27 = f"https://www.schoenmackers.de/rund-um-service-abfallkalender-{Y + 1}/"


async def crawl():
    # Nur die Basisseite (mit Jahr Y) ist bekannt; die Seite für Y+1 wird über die Navigation gefunden.
    session = FakeSession({P26: page(Y), P27: page(Y + 1)})
    links = await source.async_collect_pdf_links(session, (Y, Y + 1))
    urls = {l.url.rsplit("/", 1)[-1] for l in links}
    assert f"Abfallkalender_Brueggen_{Y}.pdf" in urls and f"Abfallkalender_Brueggen_{Y + 1}.pdf" in urls
    assert len(session.requested) <= 6, session.requested               # Crawl ist begrenzt
    assert len(set(session.requested)) == len(session.requested)         # keine Wiederholungen

    # Fehler einzelner Seiten brechen die Suche nicht ab
    session = FakeSession({P26: page(Y), P27: ClientError("down")})
    links = await source.async_collect_pdf_links(session, (Y, Y + 1))
    assert links
    # Alles unerreichbar -> klare Meldung
    try:
        await source.async_collect_pdf_links(FakeSession({}), (Y, Y + 1))
        raise AssertionError("ValueError erwartet")
    except ValueError as err:
        assert "keine PDF-Kalender" in str(err)

    # Download: nur Schönmackers-Domain und echtes PDF
    for bad in ("https://evil.example/a.pdf", "http://www.schoenmackers.de/a.pdf"):
        try:
            await source.async_download_pdf(FakeSession({}), bad)
            raise AssertionError("ValueError erwartet")
        except ValueError:
            pass
    try:
        await source.async_download_pdf(FakeSession({BASE + "x.pdf": b"<html>"}), BASE + "x.pdf")
        raise AssertionError("ValueError erwartet")
    except ValueError:
        pass


asyncio.run(crawl())


# --- Gesamtablauf: ICS fällt aus, richtige PDFs werden geladen, Hinweise kommen an
async def full_flow():
    pdfs = {BASE + f.format(y=y): f"%PDF-{f.format(y=y)}".encode()
            for y in (Y, Y + 1) for f, _ in FILES}

    async def ics_down(*args, **kwargs):
        raise ValueError("ICS kaputt")

    def fake_parse(content, tz):
        # Der Dateiname steckt im Inhalt; daraus wird das Jahr gelesen.
        year = int([t for t in content.decode().replace(".pdf", "").split("_") if t.isdigit()][0])
        day = date(year, 3, 1)
        return [WasteEvent(content.decode(), "Gelbe Tonne", "", day, day + timedelta(days=1), "gelb")]

    calendar_source.async_download_ics = ics_down
    calendar_source.parse_pdf_calendar = fake_parse

    def session():
        return FakeSession({P26: page(Y), P27: page(Y + 1), **pdfs})

    # Umlaut-Gemeinde, vollständiges PDF
    s = session()
    events, src, notes = await calendar_source.async_load_calendar(s, "Brüggen", TZ)
    assert src == "PDF" and notes == [] and {e.start.year for e in events} == {Y, Y + 1}, (src, notes, events)
    downloaded = [u for u in s.requested if u.endswith(".pdf")]
    assert all("Brueggen" in u for u in downloaded), downloaded        # nur die richtige Gemeinde

    # LVP-Gemeinde: Hinweis wird weitergereicht, nicht Bedburg-Hau geladen
    s = session()
    events, src, notes = await calendar_source.async_load_calendar(s, "Bedburg", TZ)
    assert src == "PDF" and len(notes) == 1 and "Leichtverpackungen" in notes[0], notes
    assert not any("Bedburg-Hau" in u for u in s.requested if u.endswith(".pdf"))

    # Unbekannte Gemeinde: verständlicher Fehler mit beiden Ursachen
    try:
        await calendar_source.async_load_calendar(session(), "Beispielstadt", TZ)
        raise AssertionError("ValueError erwartet")
    except ValueError as err:
        assert "ICS kaputt" in str(err) and "kein PDF-Kalender" in str(err), err

    # ICS verfügbar: PDF wird gar nicht angefasst
    async def ics_ok(*args, **kwargs):
        return [open(__file__.replace("pdf_discovery_test.py", "sample.ics"), encoding="utf-8").read()]
    calendar_source.async_download_ics = ics_ok
    s = session()
    events, src, notes = await calendar_source.async_load_calendar(s, "Brüggen", TZ)
    assert src == "ICS" and s.requested == []


asyncio.run(full_flow())
print("OK: PDF discovery handles umlauts, look-alike names, LVP, district PDFs, safety and crawling")
