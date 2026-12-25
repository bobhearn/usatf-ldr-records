"""Which American records are current IAU world records, open or age group?

Reads IAU's records page (iau-ultramarathon.org/iau-records.html), matches each current IAU world
record (open, and the 5-year age groups 35 to 85) to our marks by event, sex, age group, athlete, and
mark, and writes data/iau_wr.csv. build.py reads it to tag those records "current WR".
IAU keeps one record per event, whatever the surface. 200 km and 1000 miles have none.

    python3 scripts/iau_wr.py           # update data/iau_wr.csv
    python3 scripts/iau_wr.py --check   # report changes without writing; exit 1 if any
"""
import csv, re, sys, urllib.request
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
URL = 'https://iau-ultramarathon.org/iau-records.html'
OUT = ROOT / 'data' / 'iau_wr.csv'
EVENTS = {'50 km': ['50km', '50000m'], '50 miles': ['50mi'], '100 km': ['100km', '100000m'], '100 miles': ['100mi'],
          '12 hours': ['12hr'], '24 hours': ['24hr'], '48 hours': ['48hr'], '6 days': ['144hr']}


class Tables(HTMLParser):
    def __init__(self):
        super().__init__()
        self.tables, self.row, self.cell = [], None, None

    def handle_starttag(self, tag, attrs):
        if tag == 'table':
            self.tables.append([])
        elif tag == 'tr' and self.tables:
            self.row = []
        elif tag in ('td', 'th') and self.row is not None:
            self.cell = []

    def handle_endtag(self, tag):
        if tag in ('td', 'th') and self.cell is not None:
            self.row.append(re.sub(r'\s+', ' ', ''.join(self.cell)).strip())
            self.cell = None
        elif tag == 'tr' and self.row is not None:
            if any(self.row):
                self.tables[-1].append(self.row)
            self.row = None

    def handle_data(self, data):
        if self.cell is not None:
            self.cell.append(data)


def iau_value(s, timed):
    s = s.strip().replace(' ', '')
    if timed:                                           # distance in km: '278.621', '153,600', '1.036,800'
        if re.fullmatch(r'\d{1,3}\.\d{3},\d+', s):
            s = s.replace('.', '').replace(',', '.')
        else:
            s = s.replace(',', '.')
        try:
            return float(s) * 1000
        except ValueError:
            return None
    parts = re.split(r'[.:]', s)                        # '2.59.54', '12:19.34', '6:33:11'
    if not all(p.isdigit() for p in parts):
        return None
    v = 0.0
    for p in parts:
        v = v * 60 + int(p)
    return v


def iau_records(html):
    p = Tables()
    p.feed(html)
    out = []
    for t in p.tables:
        if not t:
            continue
        m = re.fullmatch(r'(.*?) (women|men)', t[0][0].lower().strip(' *'))
        if not m or m[1] not in EVENTS:
            continue
        sex = 'W' if m[2] == 'women' else 'M'
        timed = 'hour' in m[1] or 'day' in m[1]
        for row in t[2:]:
            if len(row) < 9:
                continue
            cat, status, mark, athlete, date = row[0], row[1], row[2], row[3], row[8]
            if status.lower() not in ('current', 'initial', 'new'):
                continue
            if re.fullmatch(r'(IAU )?(WR|WBP)', cat):
                group = 'open'
            elif re.fullmatch(r'\d\d', cat) and int(cat) >= 40:
                group = f'{cat}-{int(cat) + 4}'
            else:
                continue                                # 35 and the continental records: no American equivalent
            v = iau_value(mark, timed)
            if v:
                out.append(dict(event=m[1], sex=sex, group=group, value=v, mark=mark, athlete=athlete, date=date))
    return out


def norm(s):
    return re.sub(r'[^a-z ]', ' ', s.lower())


def matches(rec, ours):
    """Our marks (any status, either surface) that are this IAU record."""
    names = set(norm(rec['athlete']).split())
    tol = 600 if rec['event'] in ('12 hours', '24 hours', '48 hours', '6 days') else 3   # meters; seconds
    return [o for o in ours if o['event'] in EVENTS[rec['event']] and o['sex'] == rec['sex'] and o['group'] == rec['group']
            and o['status'] in ('current', 'superseded', 'pending') and abs(float(o['value']) - rec['value']) <= tol
            and norm(o['athlete']).split()[-1] in names]


def main():
    html = urllib.request.urlopen(urllib.request.Request(URL, headers={'User-Agent': 'Mozilla/5.0'}), timeout=60).read().decode('utf-8', 'replace')
    recs = iau_records(html)
    if len(recs) < 50:
        sys.exit(f'Only {len(recs)} IAU records read; the page may have changed.')
    ours = list(csv.DictReader(open(ROOT / 'data' / 'records.csv')))
    rows = []
    for r in recs:
        for o in matches(r, ours):
            rows.append(dict(surface=o['surface'], event=o['event'], sex=o['sex'], group=o['group'], date=o['date'],
                             mark=o['mark'], athlete=o['athlete'], iau_mark=r['mark'], iau_date=r['date']))
    rows.sort(key=lambda r: (r['event'], r['sex'], r['group'], r['surface']))
    old = list(csv.DictReader(open(OUT))) if OUT.exists() else []
    k = lambda r: (r['surface'], r['event'], r['sex'], r['group'], r['date'], r['mark'])
    gained = [r for r in rows if k(r) not in {k(x) for x in old}]
    lost = [r for r in old if k(r) not in {k(x) for x in rows}]
    for r in gained:
        print(f"Now a current IAU world record: {r['surface']} {r['event']} {r['sex']} {r['group']} {r['mark']} {r['athlete']}")
    for r in lost:
        print(f"No longer a current IAU world record: {r['surface']} {r['event']} {r['sex']} {r['group']} {r['mark']} {r['athlete']}")
    print(f'{len(rows)} American records are current IAU world records ({len(recs)} IAU records read).')
    if '--check' in sys.argv:
        sys.exit(1 if gained or lost else 0)
    with open(OUT, 'w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)


if __name__ == '__main__':
    main()
