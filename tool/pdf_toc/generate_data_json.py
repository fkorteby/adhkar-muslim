"""Rebuild assets/data.json (the app's index) from the adhkar PDF.

    python tool/pdf_toc/generate_data_json.py            # writes assets/data.json + tool/pdf_toc/check.md
    python tool/pdf_toc/generate_data_json.py --check    # only checks, writes nothing but check.md
    python tool/pdf_toc/generate_data_json.py --pdf other.pdf --new-titles   # a new edition: see below

Needs Python 3.9+ and PyMuPDF (pip install pymupdf).

What data.json is (unchanged from the first version of the app):
    {"data": [ {"id": 1, "name": <chapter>, "sous_chp": [ {"name": <entry>, "page": <n>, "offset": 0}, ... ]}, ... ]}
The app lists the chapters, opens a chapter, and a tap on an entry calls
PdfViewerController.jumpToPage(page): page is the PDF page number (1 = first page of the file).
In this book the printed page number in the header is the same as the PDF page number.

Where each part comes from:
  * The rows, their order, and which rows are chapter headings: the book's own index (الفهرس) at
    the end of the PDF - one table row per entry, chapter headings printed in the bold heading font.
  * The page of each row: the index gives a page, then the script finds the row's heading on the
    body pages (the headings are printed in their own heading fonts) and uses the page where it
    really is. The index of the 29-01-1447 edition has a few stale numbers (e.g. the sacrifice
    chapter says 133, it starts on 129) - every difference is listed in check.md.
  * The Arabic text of each row: titles.json, one reviewed title per index row, read from the
    index page images. The PDF's text layer can't be used as is: the body/index font of this
    Word export has a broken character map (letters come out swapped), and the heading font has
    lam ligatures in visual order ("امل" for "الم", "ال" for "لا"). So the script only uses the
    extracted text to CHECK each reviewed title against the heading on its page (same letters).
    Each title carries a fingerprint of the index row it belongs to; a new edition with other
    rows is detected and those rows are flagged.

The structure rules are the ones the first data.json followed:
  * rows before the first part heading (المقدمة) are not in the app;
  * a bold row followed by normal rows is a chapter; a bold row followed by another bold row
    (e.g. "ما يعصم من الدجال") is an entry of the current chapter;
  * a chapter whose own page comes before its first entry (e.g. أذكار الصباح والمساء) also gets
    itself as the first entry, so its first pages can be opened;
  * extra chapters from titles.json "extra_chapters" (e.g. أذكار متفرقة, a group the index does
    not print but the first app had) are inserted before the row they name.

A new edition: run with --new-titles first. It writes titles.new.json with every row, the
reviewed title kept where the fingerprint still matches and the best guess from the PDF text
(marked "review": true) elsewhere. Read those rows against the index page images, fix them,
drop the "review" flag, rename it to titles.json, run again.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import unicodedata
from collections import Counter
from pathlib import Path

try:
    import pymupdf
except ImportError:  # older PyMuPDF
    import fitz as pymupdf  # type: ignore

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent

# Fonts of the normal (not bold) index text. Anything else in a title cell = a bold heading row.
REGULAR_FONTS = {"adwa-assalaf", "mylotus"}
# Fonts the body pages use for headings (the bold heading font has no name in this PDF).
HEADING_FONTS = {"", "PTBoldHeading", "SKR-HEAD1"}
HEADING_MIN_SIZE = 12.5
PAGE_HEADER_BOTTOM = 40  # running header (book title + page number) is above this y


# ---------------------------------------------------------------- text helpers
def strip_marks(s: str) -> str:
    return "".join(ch for ch in s if not unicodedata.category(ch).startswith("M"))


def letters(s: str) -> str:
    """Arabic letters only, hamza carriers / ta marbuta / alef maqsura folded."""
    s = strip_marks(s).replace("ـ", "")
    s = re.sub("[أإآٱ]", "ا", s).replace("ى", "ي").replace("ة", "ه")
    return re.sub(r"[^ء-ي]", "", s)


def letter_bag(s: str) -> Counter:
    """Letters without alef and lam: the ligature swaps of the PDF text only move those around,
    and ي / ر / ن / م swaps inside a word do not change the bag."""
    return Counter(c for c in letters(s) if c not in "اله")


SALLA = "صلى الله عليه وسلم"  # printed as the ﷺ symbol font in the PDF, so not in its text


def similarity(title: str, heading: str) -> float:
    a, b = letter_bag(title.replace(SALLA, "")), letter_bag(heading)
    if not a or not b:
        return 0.0
    common = sum((a & b).values())
    dice = 2 * common / (sum(a.values()) + sum(b.values()))
    contained = common / sum(a.values())  # the title inside a longer heading line
    return max(dice, contained * 0.95)


def fingerprint(raw: str) -> str:
    return letters(raw)[:16]


def clean_heading(s: str) -> str:
    """Best effort fix of the heading font's visual-order ligatures, for --new-titles guesses."""
    s = re.sub(r"\s+", " ", s).strip()
    for a, b in (("اهلل", "الله"), ("امل", "الم"), ("األ", "الأ"), ("اإل", "الإ"), ("اال", "الا"),
                 ("اجل", "الج"), ("احل", "الح"), ("اخل", "الخ"), ("اهل", "اله")):
        s = s.replace(a, b)
    return s


# ---------------------------------------------------------------- PDF reading
def find_index_pages(doc) -> list[int]:
    """0-based pages of the index table: from the page titled الفهرس to the end of the table."""
    start = None
    for i in range(doc.page_count - 1, doc.page_count // 2, -1):
        t = doc[i].get_text()
        if "الصفحة" in t and ("فهرس" in t.replace(" ", "")):
            start = i
    if start is None:
        raise SystemExit("index page (الفهرس) not found")
    pages = [start]
    for i in range(start + 1, doc.page_count):
        if "الصفحة" in doc[i].get_text():
            pages.append(i)
        else:
            break
    return pages


def read_index_rows(doc, index_pages: list[int]) -> list[dict]:
    rows = []
    for pi in index_pages:
        page = doc[pi]
        width = page.rect.width
        rules = sorted({round(d["rect"].y0, 1) for d in page.get_drawings()
                        if d["rect"].height < 2 and d["rect"].width > width * 0.4})
        chars = []
        for b in page.get_text("rawdict")["blocks"]:
            for line in b.get("lines", []):
                for sp in line["spans"]:
                    for c in sp["chars"]:
                        chars.append((c["bbox"], c["c"], sp["font"]))
        # the page-number column is the narrow left column of the table
        num_col_right = width * 0.25
        for top, bottom in zip(rules, rules[1:]):
            if bottom - top < 5:
                continue
            cell = [x for x in chars if top <= (x[0][1] + x[0][3]) / 2 < bottom]
            text_all = "".join(c for _, c, _ in cell)
            if "الصفحة" in text_all or "الموضوع" in text_all:
                continue  # table header
            num = "".join(c for bb, c, _ in sorted((x for x in cell if x[0][0] < num_col_right),
                                                   key=lambda x: x[0][0]) if c.isdigit())
            title = [x for x in cell if x[0][0] >= num_col_right]
            raw = "".join(c for _, c, _ in title)
            if not letters(raw) or letters(raw) == "الفهرس":
                continue  # empty row at a page break, or the page title above the table
            fonts = Counter(f for _, c, f in title if c.strip())
            regular = sum(n for f, n in fonts.items() if f in REGULAR_FONTS)
            rows.append({
                "index_page": pi + 1,
                "printed_page": int(num) if num else None,
                "bold": regular < sum(fonts.values()) / 2,
                "raw": re.sub(r"\s+", " ", raw).strip(),
                "fp": fingerprint(raw),
            })
    return rows


def read_body_headings(doc, last_page: int) -> list[dict]:
    """Heading lines of pages 1..last_page (1-based), in reading order, wrapped lines merged."""
    heads = []
    for pi in range(last_page):
        lines: dict[int, list] = {}
        for b in doc[pi].get_text("dict")["blocks"]:
            for line in b.get("lines", []):
                for sp in line["spans"]:
                    if (sp["font"] in HEADING_FONTS and sp["size"] >= HEADING_MIN_SIZE
                            and sp["text"].strip() and sp["bbox"][1] > PAGE_HEADER_BOTTOM):
                        lines.setdefault(round(sp["bbox"][1] / 4) * 4, []).append(sp)
        prev = None
        for y in sorted(lines):
            spans = sorted(lines[y], key=lambda s: -s["bbox"][0])  # right to left
            text = " ".join(s["text"].strip() for s in spans)
            font = spans[0]["font"]
            if prev and prev["page"] == pi + 1 and prev["font"] == font and y - prev["y_end"] <= 24:
                prev["text"] += " " + text  # second line of the same heading
                prev["y_end"] = y
                continue
            prev = {"page": pi + 1, "y": y, "y_end": y, "font": font, "text": text, "used": False}
            heads.append(prev)
    return heads


# ---------------------------------------------------------------- main work
def locate(rows: list[dict], heads: list[dict]) -> None:
    """Find each row's heading on the body pages, in order (both lists follow the book)."""
    j = 0
    for r in rows:
        want = r["title"]
        hint = r["printed_page"] or (heads[j]["page"] if j < len(heads) else 1)
        best, best_k = 0.0, None
        for k in range(j, min(j + 6, len(heads))):
            h = heads[k]
            if not (hint - 6 <= h["page"] <= hint + 3):
                continue
            s = similarity(want, h["text"])
            if s > best:
                best, best_k = s, k
        r["match"] = round(best, 2)
        if best_k is not None and best >= 0.6:
            h = heads[best_k]
            h["used"] = True
            r["page"], r["heading"] = h["page"], h["text"]
            j = best_k + 1
        else:
            r["page"], r["heading"] = r["printed_page"], None


def build(rows: list[dict], extra: list[dict]) -> list[dict]:
    first_part = next(i for i, r in enumerate(rows) if r["bold"] and r.get("part"))
    rows = rows[first_part:]
    extra_before = {e["before"]: e["name"] for e in extra}
    chapters: list[dict] = []
    for i, r in enumerate(rows):
        nxt = rows[i + 1] if i + 1 < len(rows) else None
        if r["title"] in extra_before:
            chapters.append({"name": extra_before[r["title"]], "page": r["page"], "entries": []})
        if r["bold"] and nxt is not None and not nxt["bold"]:
            chapters.append({"name": r["title"], "page": r["page"], "entries": []})
        else:
            chapters[-1]["entries"].append({"name": r["title"], "page": r["page"]})
    out = []
    for n, c in enumerate(chapters, 1):
        entries = c["entries"]
        if entries and c["page"] < entries[0]["page"]:
            entries.insert(0, {"name": c["name"], "page": c["page"]})
        out.append({"id": n, "name": c["name"],
                    "sous_chp": [{"name": e["name"], "page": e["page"], "offset": 0} for e in entries]})
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--pdf", default=str(ROOT / "assets" / "adhkar.pdf"))
    ap.add_argument("--titles", default=str(HERE / "titles.json"))
    ap.add_argument("--out", default=str(ROOT / "assets" / "data.json"))
    ap.add_argument("--report", default=str(HERE / "check.md"))
    ap.add_argument("--check", action="store_true", help="check only, do not write data.json")
    ap.add_argument("--new-titles", action="store_true", help="write titles.new.json for a new edition")
    a = ap.parse_args()

    doc = pymupdf.open(a.pdf)
    index_pages = find_index_pages(doc)
    rows = read_index_rows(doc, index_pages)
    heads = read_body_headings(doc, index_pages[0])

    tfile = json.loads(Path(a.titles).read_text(encoding="utf-8")) if Path(a.titles).exists() else {"rows": [], "extra_chapters": []}
    reviewed = tfile["rows"]
    problems: list[str] = []
    for i, r in enumerate(rows):
        t = reviewed[i] if i < len(reviewed) else None
        if t and t["fp"] == r["fp"]:
            r["title"], r["part"], r["review"] = t["title"], t.get("part", False), False
        else:
            r["title"], r["part"], r["review"] = clean_heading(r["raw"]), False, True
            problems.append(f"row {i + 1}: no reviewed title for this index row (fingerprint {r['fp']})")
    if len(reviewed) != len(rows):
        problems.append(f"titles.json has {len(reviewed)} rows, the PDF index has {len(rows)}")

    locate(rows, heads)

    if a.new_titles:
        new = {"rows": [{"fp": r["fp"], "title": r["title"] if not r["review"] else clean_heading(r["heading"] or r["raw"]),
                         **({"part": True} if r["part"] else {}), **({"review": True} if r["review"] else {})}
                        for r in rows], "extra_chapters": tfile.get("extra_chapters", [])}
        p = Path(a.titles).with_name("titles.new.json")
        p.write_text(json.dumps(new, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"wrote {p} - review the rows marked review:true against the index page images")
        return 0

    data = build(rows, tfile.get("extra_chapters", []))
    entries = [(c["name"], e["name"], e["page"]) for c in data for e in c["sous_chp"]]

    # ---------------- checks
    last_content = index_pages[0]  # 1-based page before the index
    pages_in_order = [e[2] for e in entries]
    for k in range(1, len(pages_in_order)):
        if pages_in_order[k] < pages_in_order[k - 1]:
            problems.append(f"page order goes back: '{entries[k - 1][1]}' p{pages_in_order[k - 1]} then '{entries[k][1]}' p{pages_in_order[k]}")
    for c, e, p in entries:
        if not (1 <= p <= last_content):
            problems.append(f"'{e}' page {p} is outside 1..{last_content}")
    not_found = [r for r in rows if r["heading"] is None and r.get("printed_page")]
    index_wrong = [r for r in rows if r["heading"] is not None and r["printed_page"] != r["page"]]
    unused = [h for h in heads if not h["used"]]
    starts = sorted(set(pages_in_order))
    covered = {}
    for n, p in enumerate(starts):
        end = (starts[n + 1] - 1) if n + 1 < len(starts) else last_content
        for q in range(p, end + 1):
            covered[q] = p
    front = list(range(1, starts[0]))
    uncovered = [q for q in range(starts[0], last_content + 1) if q not in covered]

    # ---------------- report
    L = ["# data.json check", "",
         f"PDF: `{Path(a.pdf).name}` - {doc.page_count} pages; index (الفهرس) on pages "
         f"{index_pages[0] + 1}-{index_pages[-1] + 1}; content pages 1-{last_content}.", "",
         f"- index rows read: **{len(rows)}** (titles.json rows: {len(reviewed)})",
         f"- chapters: **{len(data)}**, entries: **{len(entries)}**",
         f"- rows whose heading was found on the body page: **{sum(1 for r in rows if r['heading'])}/{len(rows)}**"
         f" (lowest letter match {min((r['match'] for r in rows if r['heading']), default=0)})",
         f"- page coverage: front matter (cover, title, introduction) pages {front[0]}-{front[-1]} not in the app"
         if front else "- page coverage: no front matter",
         f"- pages {starts[0]}-{last_content}: every page belongs to an entry"
         + ("" if not uncovered else f" EXCEPT {uncovered}"),
         f"- index pages {index_pages[0] + 1}-{index_pages[-1] + 1} not in the app (the app's own list replaces them)",
         f"- problems: **{len(problems)}**", ""]
    for p in problems:
        L.append(f"  - {p}")
    L += ["", "## Index page numbers corrected from the body pages", "",
          "| Index row | Index says | Heading really on |", "|---|---|---|"]
    L += [f"| {r['title']} | {r['printed_page']} | {r['page']} |" for r in index_wrong] or ["| none | | |"]
    L += ["", "## Rows whose heading was not found on a body page (index page kept)", ""]
    L += [f"- {r['title']} - index page {r['printed_page']} (best letter match {r['match']})" for r in not_found] or ["- none"]
    L += ["", "## Body headings not used by any index row", ""]
    L += [f"- page {h['page']}: {h['text']}" for h in unused] or ["- none"]
    L += ["", "## Every row", "", "| # | Kind | Title (data.json) | Index p. | App p. | Heading found on the page (PDF text, raw) | Match |",
          "|---|---|---|---|---|---|---|"]
    for i, r in enumerate(rows, 1):
        kind = "part" if r["part"] else ("bold" if r["bold"] else "entry")
        L.append(f"| {i} | {kind} | {r['title']} | {r['printed_page']} | {r['page']} | {r['heading'] or '-'} | {r['match']} |")
    Path(a.report).write_text("\n".join(L) + "\n", encoding="utf-8")

    if not a.check:
        text = json.dumps({"data": data}, ensure_ascii=False, indent=2).replace("\n", "\r\n")
        Path(a.out).write_bytes(text.encode("utf-8"))
    print(f"rows {len(rows)}, chapters {len(data)}, entries {len(entries)}, "
          f"found on page {sum(1 for r in rows if r['heading'])}/{len(rows)}, "
          f"index corrected {len(index_wrong)}, not found {len(not_found)}, problems {len(problems)}"
          + ("" if a.check else f" -> {a.out}"))
    print(f"report: {a.report}")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
