"""Build site/index.html from data/records.csv.

Each row of records.csv is a mark that USATF listed as an American record (road or track) at some
time. The build works out, for each event, sex, and age group:
  - the surface record progressions, as USATF listed them, and
  - the "overall" progression: a mark is an overall record when it beat the best record then
    standing on either surface. USATF keeps no overall record; this is our own derived view.
"""
import csv, json, re, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# Track lists name the metric distances in meters; road lists in km. They are the same events.
FORMAT = {'15000m': '15km', '20000m': '20km', '25000m': '25km', '30000m': '30km',
          '50000m': '50km', '100000m': '100km', '200000m': '200km'}
# the event bar's two rows: distances up to the marathon (and the hour runs), then the ultras
ROWS = [['5km', '8km', '10km', '12km', '15km', '10mi', '20km', 'half', '25km', '30km', '20mi', 'marathon', '1hr', '2hr'],
        ['50km', '50mi', '100km', '100mi', '200km', '1000mi', '12hr', '24hr', '48hr', '144hr']]
ORDER = ROWS[0] + ROWS[1]

# Spelling variants of the same athlete in USATF's lists.
ALIAS = {
    'Beverley Anderson-abbs': 'Beverley Anderson-Abbs', 'Beverly Anderson-Abbs': 'Beverley Anderson-Abbs',
    "Janice O'grady": "Janice O'Grady", 'Olivier Leblond': 'Olivier LeBlond',
    'Pamela Chapman-markle': 'Pamela Chapman-Markle', 'Jimmy Barnes': 'Jimmie Barnes',
    'Edward Rousseau': 'Ed Rousseau', 'Pamela Smith': 'Pam Smith', 'Steven Stowers': 'Steve Stowers',
    'Manuel Lovorde': 'Manuel Loverde', 'Cj Albertson': 'CJ Albertson', 'Andrea Mccarter': 'Andrea McCarter',
    'Marty Kanter-cronin': 'Marty Kanter-Cronin', 'C.Dipali Cunningham': 'Dipali Cunningham',
    'Meghan Arbogast': 'Meghan Canfield', 'Meghan Laws': 'Meghan Canfield', 'Connor Mantz': 'Conner Mantz', 'Linda Somers': 'Linda Somers Smith', 'Linda Somers-Smith': 'Linda Somers Smith',
}
# other names an athlete has raced under; shown on the athlete page and found by search
AKA = {'Linda Somers Smith': ['Linda Somers'], 'Meghan Canfield': ['Meghan Arbogast', 'Meghan Laws']}
SHOWN = {'current', 'superseded', 'removed', 'pending', 'anomaly', 'historical'}


def slug(name):
    return re.sub(r'[^a-z0-9]+', '-', name.lower()).strip('-')


def better(fmt, a, b):
    return a > b if fmt.endswith('hr') else a < b


rows = list(csv.DictReader(open(ROOT / 'data' / 'records.csv')))
# DUV runner ids by athlete name, and DUV event ids by mark (surface|event|sex|group|date|value)
duv = json.load(open(ROOT / 'data' / 'duv.json')) if (ROOT / 'data' / 'duv.json').exists() else {'athletes': {}, 'events': {}}
# current IAU world records (open or age group), from scripts/iau_wr.py
iau = set()
if (ROOT / 'data' / 'iau_wr.csv').exists():
    iau = {(r['surface'], r['event'], r['sex'], r['group'], r['date'], r['mark']) for r in csv.DictReader(open(ROOT / 'data' / 'iau_wr.csv'))}
marks, ath = [], {}
for r in rows:
    if r['status'] not in SHOWN:
        continue
    name = ALIAS.get(r['athlete'], r['athlete'])
    aid = slug(name)
    ath[aid] = dict(name=name, sex=r['sex'], duv=duv['athletes'].get(name, ''), **({'aka': AKA[name]} if name in AKA else {}))
    key = '|'.join([r['surface'], r['event'], r['sex'], r['group'], r['date'], r['value']])
    marks.append(dict(f=FORMAT.get(r['event'], r['event']), sex=r['sex'], g=r['group'], surf=r['surface'],
                      v=float(r['value']), mark=r['mark'], a=aid, age=int(r['age']) if r['age'] else None,
                      place=r['place'], date=r['date'], st=r['status'], last=r['last_listed'],
                      wo=r['women_only'] == 'Y', wr=r.get('world_record') == 'Y',
                      cwr=(r['surface'], r['event'], r['sex'], r['group'], r['date'], r['mark']) in iau, note=r['note'], ev=duv['events'].get(key, '').rstrip('?')))

# USATF's current list sometimes still shows a record after a better one in the same group was
# ratified (for example both Pam Smith's and Marisa Lizak's W45 road 24 hours). Only the best
# current mark per surface and group stays current; the others count as superseded.
cur = {}
for m in marks:
    if m['st'] == 'current':
        cur.setdefault((m['f'], m['sex'], m['g'], m['surf']), []).append(m)
stale = []
for (fmt, sex, g, surf), ms in cur.items():
    best = ms[0]
    for m in ms[1:]:
        if better(fmt, m['v'], best['v']):
            best = m
    for m in ms:
        if m is not best:
            m['st'] = 'superseded'
            stale.append(f"{surf} {fmt} {sex} {g}: {ath[m['a']]['name']} {m['mark']} ({m['date']})")
if stale:
    print('Still on USATF\'s current list but beaten:', *stale, sep='\n  ')

# Overall progression: walk each group in date order. A pending mark never counts as the standing
# record; a mark USATF later removed from its list stops counting after it was last listed.
groups = {}
for m in marks:
    groups.setdefault((m['f'], m['sex'], m['g']), []).append(m)
def walk(ms, fmt, key):
    """Flag each mark (in date order) that beat every record then standing among ms."""
    standing = []
    for m in ms:
        live = [s for s in standing if not (s['st'] == 'removed' and s['last'] and s['last'] < m['date'])]
        best = None
        for s in live:
            if best is None or better(fmt, s['v'], best['v']):
                best = s
        m[key] = best is None or better(fmt, m['v'], best['v'])
        if m['st'] != 'pending':
            standing.append(m)


for (fmt, sex, g), ms in groups.items():
    ms.sort(key=lambda m: (m['date'], m['v'] if fmt.endswith('hr') else -m['v']))
    walk(ms, fmt, 'ov')                       # overall: best on either surface
    for surf in ('road', 'track'):
        walk([m for m in ms if m['surf'] == surf], fmt, 'sv')   # step on its own surface's line

for m in marks:
    m.pop('last')
order = [f for f in ORDER if any(m['f'] == f for m in marks)]
data = dict(marks=marks, ath=ath, order=order, rows=ROWS, updated=datetime.date.today().strftime('%-d %b %Y'))
html = open(ROOT / 'src' / 'page.html').read().replace('/*DATA*/null', json.dumps(data, ensure_ascii=False, separators=(',', ':')))
(ROOT / 'site').mkdir(exist_ok=True)
open(ROOT / 'site' / 'index.html', 'w').write(html)
print(len(marks), 'marks,', len(ath), 'athletes,', sum(m['ov'] for m in marks), 'overall steps,', len(html), 'bytes')
