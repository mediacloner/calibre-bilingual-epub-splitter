#!/usr/bin/env python3
"""Engine smoke test: builds a small bilingual EPUB in a temp dir, runs
splitter.process_epub with several option combinations, and asserts on the
output. No test framework needed — just run it with any Python that has
beautifulsoup4:

    python3 test_splitter.py

Exits non-zero on the first failed assertion.
"""

import os
import sys
import tempfile
import zipfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from bs4 import BeautifulSoup

import splitter
from splitter import SplitterOptions, process_epub

MARKER = splitter.SPLIT_CONTINUATION_MARKER

# A long pair (English > 70 words, >= 2 sentences on both sides) so it splits
# into several chunks, plus a short pair that must NOT split.
EN_SENTS = [
    "The old lighthouse keeper watched the grey waves roll in from the north "
    "every single morning without fail.",
    "He kept a careful journal of the tides and the passing ships that drifted "
    "along the distant horizon line.",
    "On stormy nights the lamp above him turned steadily and threw its beam far "
    "across the churning black water.",
    "Sailors far out at sea trusted that light more than any chart or compass "
    "they carried aboard their vessels.",
    "When morning finally came he would climb down the long stairs and brew a "
    "strong pot of bitter coffee.",
]
ES_SENTS = [
    "El viejo farero observaba las olas grises llegar desde el norte cada sola "
    "mañana sin falta alguna nunca.",
    "Llevaba un diario cuidadoso de las mareas y de los barcos que pasaban a lo "
    "largo de la línea del horizonte.",
    "En las noches de tormenta la lámpara sobre él giraba sin cesar y lanzaba su "
    "haz muy lejos sobre el agua negra.",
    "Los marineros mar adentro confiaban en esa luz más que en cualquier carta o "
    "brújula que llevaran a bordo.",
    "Cuando por fin llegaba la mañana bajaba la larga escalera y preparaba una "
    "olla de café amargo y fuerte.",
]

CHAPTER = """<?xml version='1.0' encoding='utf-8'?>
<html xmlns="http://www.w3.org/1999/xhtml"><head><title>t</title></head><body>
<p class="p">{en_long}</p>
<p lang="es" class="p1">{es_long}</p>
<p class="p">A short line.</p>
<p lang="es" class="p1">Una línea corta.</p>
</body></html>""".format(en_long=" ".join(EN_SENTS), es_long=" ".join(ES_SENTS))

CONTAINER = """<?xml version="1.0" encoding="UTF-8"?>
<container version="1.0" xmlns="urn:oasis:names:tc:opendocument:xmlns:container">
  <rootfiles><rootfile full-path="OEBPS/content.opf" media-type="application/oebps-package+xml"/></rootfiles>
</container>"""

OPF = """<?xml version="1.0" encoding="UTF-8"?>
<package xmlns="http://www.idpf.org/2007/opf" version="3.0" unique-identifier="uid">
  <metadata xmlns:dc="http://purl.org/dc/elements/1.1/">
    <dc:identifier id="uid">test-book-1</dc:identifier>
    <dc:title>Test Book</dc:title>
    <dc:language>en</dc:language>
  </metadata>
  <manifest><item id="ch1" href="ch1.xhtml" media-type="application/xhtml+xml"/></manifest>
  <spine><itemref idref="ch1"/></spine>
</package>"""


def build_fixture_epub(path):
    with zipfile.ZipFile(path, "w") as zf:
        zf.writestr("mimetype", "application/epub+zip", compress_type=zipfile.ZIP_STORED)
        zf.writestr("META-INF/container.xml", CONTAINER)
        zf.writestr("OEBPS/content.opf", OPF)
        zf.writestr("OEBPS/ch1.xhtml", CHAPTER)


def read_chapter(epub_path):
    with zipfile.ZipFile(epub_path) as zf:
        return zf.read("OEBPS/ch1.xhtml").decode("utf-8")


def run(opts):
    tmp = tempfile.mkdtemp(prefix="splitter_test_")
    src = os.path.join(tmp, "test.epub")
    out = os.path.join(tmp, "test (split).epub")
    build_fixture_epub(src)
    log = []
    stats = process_epub(src, out, opts, log)
    return src, out, stats, log


failures = []


def check(name, cond):
    tag = "ok" if cond else "FAIL"
    print("  [%s] %s" % (tag, name))
    if not cond:
        failures.append(name)


print("defaults (wrap / grey / marker on):")
src, out, stats, log = run(SplitterOptions())
check("output written", os.path.exists(out))
check("original untouched", read_chapter(src) == CHAPTER)
check("1 pair split", stats["split"] == 1)
check("pairs kept together", stats["kept"] >= 2)
check("Spanish paras styled", stats["es"] >= 2)

html = read_chapter(out)
soup = BeautifulSoup(html, "html.parser")
en_ps = [p for p in soup.find_all("p") if splitter.is_english_p(p)]
es_ps = [p for p in soup.find_all("p") if splitter.is_spanish_p(p)]
check("long pair split into several chunks", len(en_ps) > 2)
check("EN and ES chunk counts match", len(en_ps) == len(es_ps))
check("EN/ES strictly alternate",
      all(splitter.is_english_p(p) == (i % 2 == 0)
          for i, p in enumerate(soup.find_all("p"))))

split_en = en_ps[:-2] if len(en_ps) > 2 else []  # chunks of the long paragraph
check("marker on all non-final split EN chunks",
      all(p.get_text().rstrip().endswith(MARKER) for p in split_en[:-1]))
last_split_en = en_ps[len(en_ps) - 2]  # last chunk of the long paragraph
check("no marker on final split EN chunk",
      not last_split_en.get_text().rstrip().endswith(MARKER))
check("no marker on any Spanish chunk",
      all(MARKER not in p.get_text() for p in es_ps))
check("short pair not split", "A short line." in en_ps[-1].get_text())

wrappers = soup.find_all("div", class_="keeptogether")
check("pairs wrapped in keeptogether divs", len(wrappers) >= 2)
check("each wrapper holds exactly one EN+ES pair",
      all(len(w.find_all("p")) == 2 for w in wrappers))
check("wrappers carry ONLY the class, no inline style",
      all(not w.get("style") and list(w.attrs) == ["class"] for w in wrappers))
check("no inline page-break styles on the paragraphs",
      all("page-break" not in (p.get("style") or "") for p in en_ps + es_ps))
check("es-tandem class on all ES paras",
      all("es-tandem" in (p.get("class") or []) for p in es_ps))
styles = " ".join(s.get_text() for s in soup.find_all("style"))
check("keeptogether stylesheet rule injected",
      "div.keeptogether" in styles and "page-break-inside:avoid" in styles)
check("grey stylesheet injected", "color: #555;" in styles and "italic" not in styles)
check("xml declaration preserved", html.lstrip().startswith("<?xml"))

with zipfile.ZipFile(out) as zf:
    infos = zf.infolist()
    check("mimetype first in zip", infos[0].filename == "mimetype")
    check("mimetype stored uncompressed", infos[0].compress_type == zipfile.ZIP_STORED)

print("idempotency (re-run on already-processed output):")
log2 = []
out2 = out + ".2.epub"
stats2 = process_epub(out, out2, SplitterOptions(), log2)
check("second run changes nothing", not stats2["changed"] and not os.path.exists(out2))

print("italic / no marker:")
src, out, stats, log = run(SplitterOptions(es_style="italic",
                                           split_marker=False))
soup = BeautifulSoup(read_chapter(out), "html.parser")
check("no ⁂ marker anywhere", MARKER not in soup.get_text())
styles = " ".join(s.get_text() for s in soup.find_all("style"))
check("italic stylesheet injected", "font-style: italic;" in styles and "#555" not in styles)

print("flat keep-mode (CLI only):")
src, out, stats, log = run(SplitterOptions(keep_mode="flat"))
soup = BeautifulSoup(read_chapter(out), "html.parser")
en_ps = [p for p in soup.find_all("p") if splitter.is_english_p(p)]
es_ps = [p for p in soup.find_all("p") if splitter.is_spanish_p(p)]
check("flat: EN side has page-break-after:avoid",
      all("page-break-after:avoid" in (p.get("style") or "") for p in en_ps))
check("flat: ES side has page-break-before:avoid",
      all("page-break-before:avoid" in (p.get("style") or "") for p in es_ps))
check("flat: no wrapper divs", not soup.find_all("div", class_="keeptogether"))

print("keep-mode none / es-style none:")
src, out, stats, log = run(SplitterOptions(keep_mode="none", es_style="none"))
soup = BeautifulSoup(read_chapter(out), "html.parser")
check("still splits", stats["split"] == 1)
check("no keep-together styling", stats["kept"] == 0 and
      "page-break" not in read_chapter(out))
check("no es styling", stats["es"] == 0 and not soup.find_all("style", string=lambda s: s and "es-tandem" in s))

print("min_split_words respected:")
src, out, stats, log = run(SplitterOptions(min_split_words=1000))
check("nothing split when threshold too high", stats["split"] == 0)

if failures:
    print("\n%d FAILED: %s" % (len(failures), ", ".join(failures)))
    sys.exit(1)
print("\nAll checks passed.")
