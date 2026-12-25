# American long-distance records

Record progressions for USA Track & Field's American long-distance running records, road and track, open and by masters age group: 5 km, 8 km, 10 km, 12 km, 15 km, 10 miles, 20 km, half marathon, 25 km, 30 km, 20 miles (track), marathon, 1 hour and 2 hours (track), and the ultras: 50 km, 50 miles, 100 km, 100 miles, 200 km, 1,000 miles, 12 hours, 24 hours, 48 hours, and 6 days. Race walks and relays are not included, nor are the track 5,000 m and 10,000 m, which USATF keeps as track and field records rather than in its long-distance running lists.

Site: https://bobhearn.github.io/usatf-ldr-records/

## Links

The part of the address before the `#` chooses which records are shown, as the two selectors at the top do: `?ultra` or `?shorter` (the marathon and under), and `?road` or `?track`, alone or together, as in `?ultra&track#24hr`. The part after the `#` names the page: an event (`#marathon`), an event's age group (`#100mi/M/55-59`), an age group (`#age-W60`), or an athlete (`#a-bob-hearn`). Changing a selector rewrites the address to match; an address with no `?` shows the visitor's last selection.

## Overall records

USATF ratifies road and track records separately and keeps no overall record. The site also shows an **overall** view: a mark is an overall record when it beat the best ratified record then standing on either surface. This is our own derived view, not an official USATF category. Track lists call the metric distances 15,000 m, 20,000 m, and so on; they are paired with road's 15 km, 20 km, and so on. The marathon, half marathon, and the 5 to 12 km distances are road events only; 20 miles and the 1- and 2-hour runs are track events only.

## Data

`data/records.csv` has one row per mark that USATF listed as an American record at some time. It was built from:

- every copy of USATF's record pages archived on the Wayback Machine: the 2002–2004 lists (`roadLDR/american.shtml`, `trackLDR/americanMasters.shtml`, and so on), the masters pages by event (`byEvent.asp`, 2007–2019), and the open lists (`view.asp`, 2007–2019);
- USATF records keeper Andy Carr's records files of December 2020 through 2025 (`sources` = `andy-2020` ... `andy-2025`), which list each group's records including ones since beaten; they filled the August 2019 to December 2025 gap and a few older records the archived lists missed;
- USATF's current lists: for the ultras, usatfldrrecords.org (December 2026); for 5 km to the marathon and the 1- and 2-hour runs, USATF's records database at usatf.org/record-views/records (`usatf-db`, 14 December 2026).

The ultra rows were assembled and checked by hand. The rows for the shorter events are built by `scripts/ldr.py` from the raw sources in `data/raw/` (the Wayback copies and the records database export) and Andy Carr's files: each source is one listing of USATF's records on its date, and a mark's status follows from which listings show it. A women-only record is kept only if it was the best mark of its day.

Columns: `surface`, `event` (as USATF names it), `sex`, `group` (`open` or a masters age group), `mark` (time, or meters for timed events), `value` (seconds or meters), `athlete`, `age`, `place`, `date`, `status`, `first_listed` and `last_listed` (dates of the first and last archived list showing it), `n_snapshots`, `sources`, `pending_seen` (shown as pending in some list), `women_only`, `variants` (other spellings of the mark, date, or name in USATF's lists), and `note`.

Statuses:

- `current`: on USATF's current list. Where that list still shows a mark after a better one in the same group was ratified, the build treats the older mark as superseded.
- `pending`: on the current list as pending ratification.
- `superseded`: later beaten.
- `removed`: dropped from USATF's lists without being beaten.
- `unratified`: shown as pending, then dropped without being beaten. Not shown on the site.
- `historical`: from before USATF's archived lists begin, from another source named in `note` (for example the 1980s 48-hour marks by Ray Krolewicz and Dan Brannen, from ultrarunninghistory.com and DUV). May not have been ratified.
- `anomaly`: listed as a record, though it does not beat an earlier mark on USATF's lists. Shown with a note.

Known gaps: records set and broken between two archived copies, or between December 2025 (Andy Carr's latest file) and December 2026, are missing. Records from before 2002 appear only if they were still standing in 2002 or are in Andy's files. Where Andy's latest file has a ratified record that USATF's online lists do not yet show, the record is shown as current with a note.

DUV runner and race ids (ultras only) are in `data/duv.json`, matched by name, race date, and mark (234 of 255 athletes, 732 marks; a mark set as a split links to its parent race).

Spelling variants of athletes' names are merged in `scripts/build.py` (`ALIAS`).

## Weekly check

`python scripts/ldr_check.py` reads USATF's LDR records site (usatfldrrecords.org, over plain HTTP, since its HTTPS is broken) and compares it with `data/records.csv`: new pending claims, pending claims now listed as records, records we don't have, and current or pending marks of ours the site no longer lists. It runs every Monday on GitHub; a failed run means there is something to review, listed on the run's summary page. With `--dump` it also prints every row it read; saved as `data/raw/usatfldrrecords-DATE.jsonl`, those rows are the latest listing `scripts/ldr.py` uses for the shorter events. The site marks pending claims with `*` and women-only records with `#`, and shades a mark silver when it was a world record (open or age group) at the time it was set; that sets `world_record` = `Y` in records.csv, shown on the site as a "WR when set" tag.

## Current world records

`python scripts/iau_wr.py` reads IAU's records page and writes `data/iau_wr.csv`: the American records that IAU lists as the current world record, open or for an age group (40 to 85), in the ultras IAU keeps (50 km, 50 miles, 100 km, 100 miles, 12, 24, and 48 hours, and 6 days; IAU keeps one record whatever the surface). The site tags those records "current WR" while they stand. The weekly check also runs it with `--check` and reports any change; then run it without `--check` and push.

## Building

`python scripts/ldr.py --andy DIR` rebuilds the rows for the shorter events (DIR holds Andy Carr's files, converted to JSON; they are not in the repository). `python scripts/build.py` writes `site/index.html` from `src/page.html` and the data. GitHub Actions builds and publishes it on every push to `main`.
