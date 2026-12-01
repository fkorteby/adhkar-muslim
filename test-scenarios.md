# Adhkar Muslim - test scenarios

Every flow a user can reach, normal path first, then the edge cases. Each scenario says what must
be true and its re-check (leave and come back, or restart, then read it again).

Run rules: Android (debug or release APK) on a phone-size emulator or phone, and iOS on the
simulator (an iPhone with a Dynamic Island: its status bar is ~60pt, Android's ~25-50). No server,
no account, no money. "Isolated test" = the scenarios the change touches (table below); "full test" =
all of them in order.

## What each area touches

| Code area | Scenarios |
|---|---|
| assets/adhkar.pdf, assets/data.json, tool/pdf_toc | 2, 3, 4, 5, 9 |
| lib/ui/home (index, cards, PDF page) | 2, 3, 4, 5, 6 |
| lib/db, home_bloc (favorites) | 7, 8, 9 |
| android/ (Gradle, manifest) | 1, 6, 10 |
| lib/ui/home/pages/second_page.dart (PDF viewer) | 4, 5, 10 |

## Scenarios

1. **App starts** - cover for ~3 s, then the index; no crash in logcat. Re-check: kill and start again.
2. **Index lists the book** - header, chapter cards numbered ١..١٨ in the order of data.json, first
   chapter open, first and last cards dark. Re-check: scroll to the end, the footer is there.
   Scroll down: the header shrinks to ONE line "أذكار المسلم من صحيح البخاري و مسلم", fully under the
   status bar (on iOS nothing hidden behind the Dynamic Island); scroll back up: the big title again.
3. **Open a chapter** - tap a closed chapter: it opens and the open one closes; tap it again: it closes.
4. **Entry opens its page** - tap an entry: the PDF opens on data.json's page and that page shows the
   entry's heading. Check the first entry (فضل الذكر, p5), a middle one, the last one (p152), and the
   rows the index printed wrong (ذكر التشهد p83, الأضاحي p129). Re-check: back, tap another entry.
5. **Back from the PDF** - the bar arrow and the phone back button both return to the index, still
   scrolled where it was.
6. **Back on the index** - closes the app.
7. **Add / remove a favorite** - star an entry: it turns yellow and appears under المفضلة; tap it: the
   PDF opens on its page; swipe it: it is gone and the star is grey again. Re-check: restart the app,
   the favorites are as left.
8. **Footer link** - tap البصمات الذكية: the browser opens smartprints-ksa.com.
9. **Favorites from an older edition** - a favorite saved with the old data.json (old name / page)
   opens the new page of the same title after the update. (Setup: install the old build, star
   entries, install the new build over it.)
10. **Smooth reading (release build)** - scroll the index and the PDF fast, open 10+ entries in a
   row: no stutter you can feel, no "app isn't responding", no crash; logcat has no
   `Choreographer: Skipped N frames` above a few frames, no FATAL / ANR; memory stays flat.

## Run log (newest first)

- 2026-12-01 - Bug/adhkar-ios-header (first iOS run, iPhone 17 Pro simulator iOS 26): scenarios 1-5,
  7, 8 passed on iOS (6 has no iOS equivalent: no back button); fixed the collapsed header title
  hidden under the Dynamic Island. Android re-checked for scenario 2 after the fix.

- 2026-11-29 - chat-2026-11-29-adhkar-app (upgrade + edition 29-01-1447): see the worker report.
