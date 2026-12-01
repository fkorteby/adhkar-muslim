# Adhkar Muslim - user stories

How the app works by design. Keep it in line with the code: a change to how something works
updates its story here in the same branch.

App: Flutter (Android, and iOS checked on the simulator - iPhone with a Dynamic Island). One book, shipped
as a PDF in the app: `assets/adhkar.pdf` ("مختصر أذكار المسلم من صحيح البخاري ومسلم"), and its
table of contents `assets/data.json`, generated from the PDF by `tool/pdf_toc/generate_data_json.py`.

## Splash
- **Story**: the app opens on the book cover (three images) for 3 seconds, then the index.
- **Depends on**: nothing. **Affects**: Index.

## Index (الفهرس)
- **Story**: a collapsing header "أذكار المسلم من صحيح البخاري ومسلم", then one card per chapter
  of `data.json` with its number in Arabic digits. The first chapter is open at start; tapping a
  chapter opens it and closes the one that was open. The first and the last chapter (the book's
  two parts: الذكر and الدعاء) are drawn in the dark green colour, the others white.
- **Story**: scrolling down shrinks the header to one line "أذكار المسلم من صحيح البخاري و مسلم",
  fully visible under the status bar on every phone (notch / Dynamic Island included: the switch to
  the one-line title is measured without the status bar).
- **Story**: tapping an entry opens the PDF at that entry's page (`page` in data.json = PDF page
  number, the same as the printed page number of this book).
- **Story**: footer "برمجة وإعداد البصمات الذكية لتقنية المعلومات" - the Smart Prints name opens
  https://www.smartprints-ksa.com/ in the browser.
- **Depends on**: data.json, the Favorites table. **Affects**: PDF page, Favorites.

## PDF page
- **Story**: the whole book in a PDF viewer (pdfrx / PDFium: pages drawn on background threads,
  so scrolling and taps never wait for a page), pages one under the other at full width, opened
  with the top of the entry's page at the top. A page-number bubble on the right edge can be
  dragged to move through the book. The PDF is loaded once, right after the index appears, so
  the first entry opens without waiting. The bar "الرّجُوع إلَى الفَهرَس" and its arrow go back to
  the index; the phone's back button does the same; back on the index closes the app.
- **Depends on**: assets/adhkar.pdf.

## Favorites (المفضلة)
- **Story**: the star next to an entry adds it to the favorites (yellow star) or removes it.
  Favorites are listed above the index (newest first), numbered; tapping one opens its page;
  swiping it or tapping its star removes it. Stored on the phone (SQLite `adhkar.db`, table
  `Favorite`: id, name, page), kept across app restarts.
- **Story**: when the book is replaced by a new edition, a favorite saved with the old edition
  moves to the same title's page in the new data.json (matched on the title's letters, so a
  diacritic fixed in the new edition still matches). A favorite whose title no longer exists
  keeps its old page (the user can remove it).
- **Depends on**: data.json (names and pages). **Affects**: Index (stars).

## The book data (data.json)
- **Story**: `{"data": [{"id", "name", "sous_chp": [{"name", "page", "offset": 0}]}]}` - chapters
  and their entries in the book's order. Rebuilt with `python tool/pdf_toc/generate_data_json.py`
  from the PDF's own index pages, each page checked against the heading on the body page; the
  check is written to `tool/pdf_toc/check.md`. Edition 29-01-1447: 18 chapters, 99 entries.

## Interactions between modules
- data.json <-> Favorites: favorites store (name, page); a new data.json moves them (story above).
- data.json <-> PDF: every page in data.json must be a page of assets/adhkar.pdf; replacing the PDF
  means regenerating data.json.
- Index colours: first and last chapter dark - any chapter added or removed keeps that rule.
