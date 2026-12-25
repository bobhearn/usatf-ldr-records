"""Build the record rows for the non-ultra long-distance events (5 km to the marathon, 1 and 2 hours).

The ultra rows in data/records.csv were curated by hand; this script leaves them alone and
rewrites only the rows for the events in EVENTS. Sources, oldest first:
  - Wayback copies of USATF's record lists: the 2002-2003 .shtml pages (open and masters),
    the view.asp open lists (2007-2019), and the byEvent.asp masters pages (2009-2019);
  - Andy Carr's records files of December 2020 to 2025;
  - USATF's records database (usatf.org/record-views/records), read on the date in its file name;
  - USATF's LDR records site (usatfldrrecords.org), read on the date in its file name: the most current.
Each source is a "listing": the marks USATF showed as records (and as pending) on that date.
A mark's status follows from the listings: current or pending if the latest listing shows it,
superseded if a later listed record beat it, removed if it simply dropped off. Pending claims that
never became records and are no longer pending are left out.

Usage: python3 scripts/ldr.py [--andy DIR]   (Andy's files: DIR/n2020.json ... DIR/n2025.json)
"""
import csv, json, re, sys, datetime, collections
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / 'data' / 'raw'
ANDY = Path(sys.argv[sys.argv.index('--andy') + 1]) if '--andy' in sys.argv else None

EVENTS = {'road': ['5km', '8km', '10km', '12km', '15km', '10mi', '20km', 'half', '25km', '30km', 'marathon'],
          'track': ['15000m', '10mi', '20000m', '25000m', '30000m', '20mi', '1hr', '2hr']}
GROUPS = ['open', '40-44', '45-49', '50-54', '55-59', '60-64', '65-69', '70-74', '75-79', '80-84', '85-89',
          '90-94', '95-99', '100-104']
MON = {m: i + 1 for i, m in enumerate('Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec'.split())}


def event(label, surf):
    """USATF's event label (in any of its spellings) -> our event code, or None."""
    s = label.lower().replace(',', '').replace('.', '').strip()
    s = re.sub(r'\s+', ' ', s)
    if s in ('half-marathon', 'half marathon', 'half mar', '210975 km'):
        e = 'half'
    elif s in ('marathon', '42195 km'):
        e = 'marathon'
    elif m := re.fullmatch(r'(\d+) ?(km|k)', s):
        e = m[1] + 'km'
    elif m := re.fullmatch(r'(\d+) ?(m)', s):
        e = m[1] + 'm' if surf == 'track' else str(int(m[1]) // 1000) + 'km'
    elif m := re.fullmatch(r'(\d+) ?(mi|miles|mile)', s):
        e = m[1] + 'mi'
    elif m := re.fullmatch(r'(\d+) ?(hr|hour|hours)', s):
        e = m[1] + 'hr'
    else:
        return None
    if surf == 'track' and e.endswith('km'):
        e = str(int(e[:-2]) * 1000) + 'm'
    return e if e in EVENTS[surf] else None


def value(mark, ev):
    """Seconds for a time, meters for an hour run; flags for suffixes (a aided, u unvalidatable, p pending)."""
    s = mark.replace('(p)', 'p').replace('(f)', 'f').strip()
    flags = set(re.findall(r'[a-z*]', re.sub(r'\bm\b', '', s)))
    if ev.endswith('hr'):
        v = re.sub(r'[^\d.]', '', s.split(' m')[0].replace(',', ''))
        return (float(v) if v else None), flags
    t = re.sub(r'[^\d:.]', '', s)
    if not re.fullmatch(r'[\d:.]+', t or 'x'):
        return None, flags
    v = 0.0
    for part in t.split(':'):
        v = v * 60 + float(part)
    return v, flags


def fmt_mark(v, ev, raw):
    if ev.endswith('hr'):
        return str(int(round(v)))
    return re.sub(r'\s*\([pf]\)|[a-z*]+$', '', raw.strip()).strip()


def name_age(s):
    m = re.match(r'(.*?)\s*\(([^)]*)\)\s*$', s)
    if not m:
        return s.strip(), ''
    age = m[2].split('/')[-1]
    return m[1].strip(), age if age.isdigit() else ''


def fixcase(name):
    return ' '.join(w[0].upper() + w[1:] if w[:1].islower() and w not in ('de', 'da', 'van', 'von', 'la', 'le', 'del') else w for w in name.split())


def nice_place(p):
    if not p.isupper():
        return p
    parts = [x.strip() for x in p.split(',')]
    return ', '.join(x if len(x) <= 3 else nice(x) for x in parts)


def nice(name):
    if name.isupper():
        name = ' '.join(w.capitalize() if not w.startswith('MC') else 'Mc' + w[2:].capitalize() for w in name.split())
        name = re.sub(r"(?<=[-'])(\w)", lambda m: m[1].upper(), name)
    return name


# ---- listings ----------------------------------------------------------------------------------
# a listing: dict(date, src, obs=[dict(surf, ev, sex, group, v, mark, athlete, age, place, date, pend, wo)])
listings = []


def wb_date(s):
    m = re.fullmatch(r'(\d{4})-(\w{3})-(\d{1,2})', s.strip())
    if m:
        return f'{m[1]}-{MON[m[2]]:02d}-{int(m[3]):02d}'
    m = re.fullmatch(r'\((\d\d)(\d\d)(\d\d)\)', s.strip())
    if m:
        y = int(m[3])
        return f'{1900 + y if y > 25 else 2000 + y}-{m[1]}-{m[2]}'
    return None


def parse_open_view(text, surf):
    obs, sex, ev = [], None, None
    for line in text.split('\n'):
        if line.startswith('#Men'):
            sex = 'M'
        elif line.startswith('#Women'):
            sex = 'W'
        if not sex or line.startswith('#') or line.startswith('{headerRow}'):
            continue
        pend = line.startswith('{p}')
        c = re.sub(r'^\{[^}]*\}', '', line).split('\t')
        if len(c) < 5:
            continue
        if c[0].strip():
            ev = event(c[0], surf)
        if not ev:
            continue
        v, fl = value(c[1], ev)
        if v is None or (fl & {'a', 'u', 'w'}):
            continue
        nm, age = name_age(c[2])
        obs.append(dict(surf=surf, ev=ev, sex=sex, group='open', v=v, mark=fmt_mark(v, ev, c[1]), athlete=nm, age=age,
                        place=c[3].strip().rstrip(','), date=wb_date(c[4]), pend=pend or 'p' in fl, wo='f' in fl))
    return obs


def parse_shtml(text, surf, masters):
    """2002-2003 pages: several marks per event; the record is the one with no suffix letter."""
    obs, sex, group = [], None, None if masters else 'open'
    for line in text.split('\n'):
        if line.startswith('#Men'):
            sex = 'M'
        elif line.startswith('#Women'):
            sex = 'W'
        if m := re.fullmatch(r'(?:Men|Women) (\d+) to (\d+)', line.strip()):
            group = f'{m[1]}-{m[2]}'
            continue
        if line.strip() in ('All-Comers',):
            group = None
            continue
        c = line.split('\t')
        if not sex or not group or len(c) < 5:
            continue
        ev = event(c[0], surf)
        if not ev:
            continue
        v, fl = value(c[1], ev)
        if v is None or (fl & {'a', 'u', 'w', '*'}):
            continue
        nm, age = name_age(c[2])
        obs.append(dict(surf=surf, ev=ev, sex=sex, group=group, v=v, mark=fmt_mark(v, ev, c[1]), athlete=nice(nm), age=age,
                        place=nice_place(c[3].strip()), date=wb_date(c[4]), pend='p' in fl, wo=False))
    return obs


def parse_masters_byevent(text, surf, ev):
    """byEvent.asp masters pages, one event: a men's block then a women's block."""
    obs, sex = [], None
    for line in text.split('\n'):
        if line.startswith('#Men'):
            sex = 'M'
            continue
        if line.startswith('#Women'):
            sex = 'W'
            continue
        if line.startswith('{headerRow}'):
            sex = {None: 'M', 'M': 'W'}.get(sex, sex) if '#Men' not in text else sex
            continue
        pend = line.startswith('{p}')
        c = re.sub(r'^\{[^}]*\}', '', line).split('\t')
        if not sex or len(c) < 5 or not re.fullmatch(r'\d+-\d+', c[0].strip()):
            continue
        v, fl = value(c[1], ev)
        if v is None or (fl & {'a', 'u', 'w'}):
            continue
        nm, age = name_age(c[2])
        obs.append(dict(surf=surf, ev=ev, sex=sex, group=c[0].strip(), v=v, mark=fmt_mark(v, ev, c[1]), athlete=nm, age=age,
                        place=c[3].strip().rstrip(','), date=wb_date(c[4]), pend=pend or 'p' in fl, wo='f' in fl))
    return obs


def ts_date(ts):
    return f'{ts[:4]}-{ts[4:6]}-{ts[6:8]}'


for line in open(RAW / 'wayback-usatf-open-lists.jsonl'):
    r = json.loads(line)
    surf = 'road' if 'road' in r['url'].lower() and 'track' not in r['url'].lower() else 'track'
    if 'view.asp' in r['url']:
        obs = parse_open_view(r['text'], surf)
    else:
        obs = parse_shtml(r['text'], surf, 'Masters' in r['url'])
        if 'Masters' in r['url']:
            # the masters page carries no open marks; keep it as its own listing (masters groups only)
            pass
    listings.append(dict(date=ts_date(r['ts']), src='wayback', scope='masters' if 'Masters' in r['url'] or 'masters' in r['url'] else 'open',
                         surf=surf, obs=obs))

mp = RAW / 'wayback-usatf-masters-byevent.jsonl'
if mp.exists():
    for line in open(mp):
        r = json.loads(line)
        u = r['url']
        surf = 'road' if 'location=road' in u else 'track'
        d = re.search(r'distance=([\d.]+)&distanceUnits=(\w+)', u)
        num, unit = d[1], d[2]
        lab = {'21.0975km': 'half marathon', '42.195km': 'marathon'}.get(num + unit, f'{num} {unit}')
        ev = event(lab, surf)
        if not ev:
            continue
        listings.append(dict(date=ts_date(r['ts']), src='wayback', scope='masters', surf=surf, ev=ev,
                             obs=parse_masters_byevent(r['text'], surf, ev)))


# rows of Andy's files that are not records of the group they are filed under
ANDY_SKIP = {('road', 'marathon', 'M', 'open', 'Elkanah Kibet')}   # 2:10:02 (2024 Trials), filed as the open record


def andy_listing(path, date, src):
    obs = []
    for r in json.load(open(path)):
        if r['rectype'] != 'record' or not r['athlete'].strip() or r['value'] is None:
            continue
        st = r['status']
        if st not in ('ratified', 'ratified-s', '', 'pending'):
            continue
        if r['group'] not in GROUPS or r['event'] not in EVENTS[r['surface']]:
            continue
        if (r['surface'], r['event'], r['sex'], r['group'], r['athlete']) in ANDY_SKIP:
            continue
        place = r['place'].strip(', ').replace(' ,', '')
        place = re.sub(r'^, ', '', place)
        obs.append(dict(surf=r['surface'], ev=r['event'], sex=r['sex'], group=r['group'], v=float(r['value']),
                        mark=fmt_mark(float(r['value']), r['event'], r['mark']), athlete=r['athlete'], age=r['age'],
                        place=place, date=r['date'], pend=st == 'pending', wo=r['wo'].lower().startswith('y')))
    return dict(date=date, src=src, scope='all', obs=obs)


if ANDY:
    # the date of each file, from its name (2020 and 2021: mid-December)
    for y, d in (('2020', '2020-12-15'), ('2021', '2021-12-15'), ('2022', '2022-12-31'), ('2023', '2023-12-25'),
                 ('2024', '2024-12-21'), ('2025', '2025-12-22')):
        if (ANDY / f'n{y}.json').exists():
            listings.append(andy_listing(ANDY / f'n{y}.json', d, f'andy-{y}'))

dbf = sorted(RAW.glob('usatf-records-db-*.tsv'))[-1]
dbdate = re.search(r'(\d{4}-\d\d-\d\d)', dbf.name)[1]
obs = []
for r in csv.DictReader(open(dbf), delimiter='\t'):
    surf = {'road': 'road', 'outdoor': 'track'}[r['Indoor Outdoor Road']]
    num = r['Distance'].rstrip('0').rstrip('.') if '.' in r['Distance'] else r['Distance']
    lab = {'21.0975km': 'half marathon', '42.195km': 'marathon'}.get(num + r['Units'], f"{num} {r['Units']}")
    ev = event(lab, surf)
    if not ev or r['Group'] not in GROUPS or 'aided' in r['Comment'].lower() or r['performance'] != 'record':
        continue
    v, fl = value(r['Marks'], ev)
    if v is None:
        continue
    m, d, y = r['Event Date'].split()[0].split('/')
    loc = ', '.join(x for x in [r['Event Name'], r['Event City'], r['Event State'] if r['Event Country'] in ('US', 'USA', '') else r['Event Country']] if x)
    obs.append(dict(surf=surf, ev=ev, sex={'men': 'M', 'women': 'W'}[r['Gender']], group=r['Group'], v=v,
                    mark=fmt_mark(v, ev, r['Marks']), athlete=fixcase(f"{r['First Name']} {r['Last Name']}".strip()), age=r['Age'],
                    place=loc, date=f'{y}-{int(m):02d}-{int(d):02d}', pend=r['status_ratified_pending'] == 'pending',
                    wo=r['women_only'] == 'yes'))
listings.append(dict(date=dbdate, src='usatf-db', scope='all', obs=obs))

# usatfldrrecords.org (USATF's LDR committee list, fetched by scripts/ldr_check.py --dump): the most current
# list, one record per group plus pending claims. # marks a women-only record; marks flagged ^ are left out.
for f in sorted(RAW.glob('usatfldrrecords-*.jsonl')):
    obs = []
    for line in open(f):
        r = json.loads(line)
        if '^' in r['sym'] or r['event'] not in EVENTS[r['surface']] or r['group'] not in GROUPS or not r['date']:
            continue
        v = float(r['value'])
        obs.append(dict(surf=r['surface'], ev=r['event'], sex=r['sex'], group=r['group'], v=v,
                        mark=fmt_mark(v, r['event'], r['mark']), athlete=fixcase(r['athlete'].replace('  ', ' ')),
                        age=r['age'], place=r['place'], date=r['date'], pend=r['pending'], wo='#' in r['sym'], wr=bool(r.get('wr'))))
    listings.append(dict(date=re.search(r'(\d{4}-\d\d-\d\d)', f.name)[1], src='usatfldr', scope='all', obs=obs))
listings.sort(key=lambda l: l['date'])


def covers(l, surf, ev, group):
    """Does listing l show this event and group at all (so that absence from it means something)?"""
    if l.get('surf') and l['surf'] != surf:
        return False
    if l.get('ev') and l['ev'] != ev:
        return False
    if l['scope'] == 'open' and group != 'open':
        return False
    if l['scope'] == 'masters' and group == 'open':
        return False
    return True


# ---- marks -------------------------------------------------------------------------------------
def days(a, b):
    return abs((datetime.date.fromisoformat(a) - datetime.date.fromisoformat(b)).days)


def last(n):
    return n.split()[-1].lower().replace('-', '') if n.split() else ''


marks = collections.defaultdict(list)   # (surf, ev, sex, group) -> [mark]
for li, l in enumerate(listings):
    for o in l['obs']:
        if not o['date']:
            continue
        key = (o['surf'], o['ev'], o['sex'], o['group'])
        tol = 1.0 if not o['ev'].endswith('hr') else 2.0
        hit = None
        for m in marks[key]:
            if (abs(m['v'] - o['v']) <= tol and (days(m['date'], o['date']) <= 7 or last(m['athlete']) == last(o['athlete']))
                    # the same race, reported a few seconds apart by two sources
                    or (last(m['athlete']) == last(o['athlete']) and days(m['date'], o['date']) <= 1 and abs(m['v'] - o['v']) <= .01 * m['v'])):
                hit = m
                break
        if not hit:
            hit = dict(o, seen=[], pseen=[], srcs=[], variants=set())
            hit['wr'] = False
            marks[key].append(hit)
        (hit['pseen'] if o['pend'] else hit['seen']).append(li)
        if l['src'] not in hit['srcs']:
            hit['srcs'].append(l['src'])
        if o.get('wr'):
            hit['wr'] = True
        if o['mark'] != hit['mark']:
            hit['variants'].add(o['mark'])
        # later and more detailed sources win for the descriptive fields
        if l['src'] != 'wayback' or len(o['place']) > len(hit['place']):
            hit['place'] = o['place'] or hit['place']
        if l['src'] != 'wayback':
            hit.update(athlete=o['athlete'], mark=o['mark'], v=o['v'], date=o['date'], age=o['age'] or hit['age'], wo=o['wo'])

better = lambda ev, a, b: a > b if ev.endswith('hr') else a < b
rows = []
for (surf, ev, sex, group), ms in marks.items():
    cov = [li for li, l in enumerate(listings) if covers(l, surf, ev, group)]
    latest = cov[-1]
    andys = [li for li in cov if listings[li]['src'].startswith('andy-')]
    lastandy = andys[-1] if andys else None
    for m in ms:
        if m['seen']:
            first, lastl = listings[m['seen'][0]]['date'], listings[m['seen'][-1]]['date']
        else:
            first = lastl = ''
        note = ''
        if latest in m['seen']:
            st = 'current'
        elif lastandy is not None and lastandy in m['seen'] and not any(
                x is not m and latest in x['seen'] and better(ev, x['v'], m['v']) for x in ms):
            # ratified in Andy Carr's latest file and beaten by nothing on USATF's (older) online list
            st = 'current'
            note = ("Ratified, per USATF records keeper Andy Carr's December " + listings[lastandy]['src'][-4:]
                    + " records file; USATF's online lists have not yet been updated.")
        elif latest in m['pseen']:
            st = 'pending'
        elif not m['seen']:
            continue        # a pending claim that never became a record
        elif any(x is not m and x['seen'] and not x['wo'] and x['date'] < m['date'] and better(ev, x['v'], m['v'])
                 and listings[x['seen'][0]]['date'] <= first for x in ms) and not m['wo']:
            st = 'anomaly'  # listed as a record, though an earlier listed record was better
        else:
            beaten = any(x is not m and x['seen'] and better(ev, x['v'], m['v']) and x['date'] >= m['date']
                         and listings[x['seen'][-1]]['date'] >= lastl for x in ms)
            st = 'superseded' if beaten else 'removed'
        rows.append(dict(surface=surf, event=ev, sex=sex, group=group, mark=m['mark'],
                         value=str(int(m['v'])) if m['v'] == int(m['v']) else str(m['v']),
                         athlete=m['athlete'], age=m['age'], place=m['place'], date=m['date'], status=st,
                         first_listed=first, last_listed=lastl, n_snapshots=str(len(m['seen'])),
                         sources=' '.join(m['srcs']), pending_seen='Y' if m['pseen'] else '',
                         women_only='Y' if m['wo'] else '', variants=' '.join(sorted(m['variants'])), note=note,
                         world_record='Y' if m['wr'] else ''))

# USATF also lists women-only records, a separate category. Keep a women-only mark only if it was the
# best mark of its day: leave it out when a mixed-race record no later than it was better.
grp = collections.defaultdict(list)
for r in rows:
    grp[(r['surface'], r['event'], r['sex'], r['group'])].append(r)
drop = []
for k, rs in grp.items():
    for r in rs:
        if r['women_only'] and any(not x['women_only'] and x['status'] != 'pending' and x['date'] <= r['date']
                                   and better(k[1], float(x['value']), float(r['value'])) for x in rs):
            drop.append(r)
rows = [r for r in rows if r not in drop]
# A mark USATF once filed under the wrong age group and then moved shows up as "removed" in the first;
# leave that copy out.
seen = {(r['surface'], r['event'], r['sex'], r['group'], r['date'], r['value']) for r in rows if r['status'] != 'removed'}
moved = [r for r in rows if r['status'] == 'removed' and any((r['surface'], r['event'], r['sex'], g, r['date'], r['value']) in seen
                                                              for g in GROUPS if g != r['group'])]
rows = [r for r in rows if r not in moved]

path = ROOT / 'data' / 'records.csv'
old = list(csv.DictReader(open(path)))
fields = list(old[0].keys())
if 'world_record' not in fields:
    fields.append('world_record')
ours = {(s, e) for s, es in EVENTS.items() for e in es}
keep = [r for r in old if (r['surface'], r['event']) not in ours]
rows.sort(key=lambda r: (r['surface'], r['event'], r['sex'], r['group'], r['date']))
with open(path, 'w', newline='') as f:
    w = csv.DictWriter(f, fieldnames=fields)
    w.writeheader()
    w.writerows(keep + rows)
print(len(listings), 'listings;', len(rows), 'rows for', len(ours), 'events;', collections.Counter(r['status'] for r in rows), ';', len(drop), 'women-only dropped')
