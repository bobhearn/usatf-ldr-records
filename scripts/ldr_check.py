"""Weekly check of USATF's current LDR record lists (usatfldrrecords.org) against data/records.csv.

Lists, for every event we show: marks USATF lists that we don't have, pending claims USATF now lists as
ratified, new pending claims, and current or pending marks of ours that USATF no longer lists.
Exits 1 when there is anything to review (GitHub then emails the repository owner).
The site's HTTPS is broken, so this uses plain HTTP.

    python3 scripts/ldr_check.py            # fetch and compare
    python3 scripts/ldr_check.py --save F   # also save what was fetched, as JSON, to F
    python3 scripts/ldr_check.py --dump     # also print each fetched row (DATA {json})

USATF marks women-only records with #; those count only where no better mixed-race record is listed.
Marks flagged ^ are left out. A mark shaded silver was a world record when it was set.
"""
import csv, datetime, html, json, re, sys, time, urllib.parse, urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BASE = 'http://usatfldrrecords.org/cgi-bin/list{}records.php'
GROUPS = ['open', '40-44', '45-49', '50-54', '55-59', '60-64', '65-69', '70-74', '75-79', '80-84', '85-89',
          '90-94', '95-99', '100-104']
# USATF's event codes -> ours
ROAD = {'5km': '5km', '8km': '8km', '10km': '10km', '12km': '12km', '15km': '15km', '20km': '20km', '25km': '25km',
        '30km': '30km', '50km': '50km', '100km': '100km', '200km': '200km', '10mi': '10mi', '50mi': '50mi',
        '100mi': '100mi', '1000mi': '1000mi', '21.0975km': 'half', '42.195km': 'marathon', '12hr': '12hr',
        '24hr': '24hr', '48hr': '48hr', '144hr': '144hr'}
TRACK = {e: e for e in ['15000m', '20000m', '25000m', '30000m', '50000m', '100000m', '200000m', '10mi', '20mi',
                        '50mi', '100mi', '1hr', '2hr', '12hr', '24hr', '48hr', '144hr']}


def fetch(surf, sex, code):
    data = urllib.parse.urlencode({'Gender': sex, 'EventRequest': code}).encode()
    url = BASE.format('road' if surf == 'road' else 'track')
    for i in range(4):
        try:
            req = urllib.request.Request(url, data=data, headers={'User-Agent': 'Mozilla/5.0 (records check)'})
            return urllib.request.urlopen(req, timeout=60).read().decode('utf-8', 'replace')
        except Exception as e:
            err = e
            time.sleep(5 * (i + 1))
    raise RuntimeError(f'{surf} {sex} {code}: {err}')


def value(mark, ev):
    m = re.sub(r'[^\d:.,]', '', mark)
    if ev.endswith('hr'):
        return float(m.replace(',', '')) if m else None
    v = 0.0
    for p in m.split(':'):
        v = v * 60 + float(p or 0)
    return v


def parse(page, surf, ev, sex):
    rows = []
    # the pages leave rows and cells unclosed, so split on the opening tags
    for tr in re.split(r'<tr\b[^>]*>', page, flags=re.I)[1:]:
        tds = [(m[0], m[1]) for m in re.findall(r'<td\b([^>]*)>(.*?)(?=<td\b|</tr|<tr\b|</table|$)', tr, re.S | re.I)]
        if len(tds) < 6:
            continue
        cell = [html.unescape(re.sub(r'<[^>]+>', '', t)).strip() for _, t in tds]
        group = cell[0]
        if group not in GROUPS:
            continue
        m = re.match(r'(.*?)\s*\((\d+)\)\s*$', cell[1])
        name, age = (m[1].strip(), m[2]) if m else (cell[1], '')
        mark = cell[2]
        pend = '*' in mark
        wr = 'silver' in tds[2][0].lower()               # shaded silver: a world record when it was set
        sym = ''.join(ch for ch in mark if ch in '^#')   # USATF's marks for bests that are not records (see its key)
        mark = mark.replace('*', '').replace('^', '').replace('#', '').strip()
        d = re.search(r'(\d\d)/(\d\d)/(\d{4})', cell[5])
        rows.append(dict(surface=surf, event=ev, sex='M' if sex == 'men' else 'W', group=group, athlete=name, age=age,
                         mark=mark, value=value(mark, ev), place=cell[4], date=f'{d[3]}-{d[1]}-{d[2]}' if d else '',
                         pending=pend, sym=sym, wr=wr))
    return rows


def days(a, b):
    try:
        return abs((datetime.date.fromisoformat(a) - datetime.date.fromisoformat(b)).days)
    except ValueError:
        return 999


def last(n):
    return n.split()[-1].lower() if n.split() else ''


def same(a, b):
    tol = 2 if a['event'].endswith('hr') else 1.5
    return ((abs(float(a['value']) - b['value']) <= tol and days(a['date'], b['date']) <= 7)
            or (last(a['athlete']) == last(b['athlete']) and days(a['date'], b['date']) <= 3))


def main():
    site, unread = [], []
    for surf, codes in (('road', ROAD), ('track', TRACK)):
        for code, ev in codes.items():
            for sex in ('men', 'women'):
                rows = []
                for attempt in range(4):        # the site sometimes answers with an empty page
                    try:
                        rows = parse(fetch(surf, sex, code), surf, ev, sex)
                    except RuntimeError:
                        rows = []
                    if rows:
                        break
                    time.sleep(10 * (attempt + 1))
                if not rows:
                    unread.append((surf, ev, 'M' if sex == 'men' else 'W'))
                site += rows
                time.sleep(1.5)
    if '--dump' in sys.argv:
        for r in site:
            print('DATA ' + json.dumps(r, separators=(',', ':')))
    listed = site    # everything listed, for the "no longer lists" check
    # ^ marks are left out; a women-only (#) record counts only where no better mixed-race record is listed
    better = lambda ev, a, b: a > b if ev.endswith('hr') else a < b
    site = [r for r in site if '^' not in r['sym'] and not ('#' in r['sym'] and any(
        x is not r and not x['sym'] and not x['pending'] and (x['surface'], x['event'], x['sex'], x['group']) ==
        (r['surface'], r['event'], r['sex'], r['group']) and better(r['event'], x['value'], r['value']) for x in site))]
    if '--save' in sys.argv:
        Path(sys.argv[sys.argv.index('--save') + 1]).write_text(json.dumps(site, indent=0))
    ours = list(csv.DictReader(open(ROOT / 'data' / 'records.csv')))
    ignore = set()
    ig = ROOT / 'data' / 'ldr_check_ignore.csv'
    if ig.exists():
        ignore = {(r['surface'], r['event'], r['sex'], r['group'], r['date'], r['mark']) for r in csv.DictReader(open(ig))}
    key = lambda r: (r['surface'], r['event'], r['sex'], r['group'])
    new, ratified, pending, gone, wrs = [], [], [], [], []
    for s in site:
        if (s['surface'], s['event'], s['sex'], s['group'], s['date'], s['mark']) in ignore:
            continue
        hit = [o for o in ours if key(o) == key(s) and same(o, s)]
        if not hit:
            (pending if s['pending'] else new).append((s, None))
        elif s['pending'] and not any(o['status'] in ('pending', 'current') for o in hit):
            pending.append((s, hit[0]))
        elif not s['pending'] and all(o['status'] == 'pending' for o in hit):
            ratified.append((s, hit[0]))
        if hit and s['wr'] and not any(o.get('world_record') == 'Y' for o in hit):
            wrs.append((s, hit[0]))
    for o in ours:
        if o['status'] not in ('current', 'pending') or 'online lists' in o['note']:
            continue
        if (o['surface'], o['event'], o['sex']) in unread:
            continue
        if not any(key(s) == key(o) and same(o, s) for s in listed):
            gone.append(o)
    fmt = lambda s: f"{s['surface']} {s['event']} {s['sex']} {s['group']}: {s['mark']} {s['athlete']} ({s['age']}), {s['place']}, {s['date']}"
    out = []
    if pending:
        out.append(f'## New pending claims ({len(pending)})')
        out += ['- ' + fmt(s) + (f" (we have it as {o['status']})" if o else '') for s, o in pending]
    if ratified:
        out.append(f'## Pending claims now listed as records ({len(ratified)})')
        out += ['- ' + fmt(s) for s, o in ratified]
    if new:
        out.append(f'## Records USATF lists that we do not have ({len(new)})')
        out += ['- ' + fmt(s) for s, o in new]
    if wrs:
        out.append(f'## Marks USATF flags as world records when set ({len(wrs)})')
        out += ['- ' + fmt(s) for s, o in wrs]
    if gone:
        out.append(f'## Our current or pending marks that USATF no longer lists ({len(gone)})')
        out += [f"- {o['surface']} {o['event']} {o['sex']} {o['group']}: {o['mark']} {o['athlete']}, {o['date']} ({o['status']})" for o in gone]
    if unread:
        out.append(f'## Lists the site did not return, not checked ({len(unread)})')
        out += [f'- {a} {b} {c}' for a, b, c in unread]
    print(f'Checked {len(site)} rows on usatfldrrecords.org.\n')
    print('\n'.join(out) if out else 'No differences.')
    sys.exit(1 if out else 0)


if __name__ == '__main__':
    main()
