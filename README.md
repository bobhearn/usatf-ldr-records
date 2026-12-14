# American ultra records

Record progressions for USA Track & Field's American ultrarunning records, road and track, open and by masters age group: 50 km, 50 miles, 100 km, 100 miles, 200 km, 1,000 miles, 12 hours, 24 hours, 48 hours, and 6 days. Race walks are not included.

Site: https://bobhearn.github.io/usatf-ultra-records/

## Overall records

USATF ratifies road and track records separately and keeps no overall record. The site also shows an **overall** view: a mark is an overall record when it beat the best ratified record then standing on either surface. This is our own derived view, not an official USATF category. Track lists call the metric distances 50,000 m, 100,000 m, and 200,000 m; they are paired with road's 50 km, 100 km, and 200 km.

## Data

`data/records.csv` has one row per mark that USATF listed as an American record at some time. It was built from:

- every copy of USATF's record pages archived on the Wayback Machine: the 2002–2004 lists (`roadLDR/american.shtml`, `trackLDR/americanMasters.shtml`, and so on), the masters pages by event (`byEvent.asp`, 2007–2019), and the open lists (`view.asp`, 2007–2019);
- USATF records keeper Andy Carr's records files of December 2020 and December 2021 (`sources` = `andy-2020`, `andy-2021`), which list each group's records including ones since beaten; they filled the August 2019 to December 2021 gap and a few older records the archived lists missed;
- USATF's current list at usatfldrrecords.org (December 2026).

Columns: `surface`, `event` (as USATF names it), `sex`, `group` (`open` or a masters age group), `mark` (time, or meters for timed events), `value` (seconds or meters), `athlete`, `age`, `place`, `date`, `status`, `first_listed` and `last_listed` (dates of the first and last archived list showing it), `n_snapshots`, `sources`, `pending_seen` (shown as pending in some list), `women_only`, `variants` (other spellings of the mark, date, or name in USATF's lists), and `note`.

Statuses:

- `current`: on USATF's current list. Where that list still shows a mark after a better one in the same group was ratified, the build treats the older mark as superseded.
- `pending`: on the current list as pending ratification.
- `superseded`: later beaten.
- `removed`: dropped from USATF's lists without being beaten.
- `unratified`: shown as pending, then dropped without being beaten. Not shown on the site.
- `historical`: from before USATF's archived lists begin, from another source named in `note` (for example the 1980s 48-hour marks by Ray Krolewicz and Dan Brannen, from ultrarunninghistory.com and DUV). May not have been ratified.
- `anomaly`: listed as a record, though it does not beat an earlier mark on USATF's lists. Shown with a note.

Known gaps: records set and broken between two archived copies, or between December 2021 (Andy Carr's latest file so far) and December 2026, are missing. Records from before 2002 appear only if they were still standing in 2002 or are in Andy's file. Andy is sending his files for 2022 to 2025, which should close the remaining gap.

DUV runner and race ids are in `data/duv.json`, matched by name, race date, and mark (234 of 255 athletes, 732 marks; a mark set as a split links to its parent race).

Spelling variants of athletes' names are merged in `scripts/build.py` (`ALIAS`).

## Building

`python scripts/build.py` writes `site/index.html` from `src/page.html` and the data. GitHub Actions builds and publishes it on every push to `main`.
