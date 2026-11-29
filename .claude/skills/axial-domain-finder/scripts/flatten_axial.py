"""Step 1: flatten a raw Axial tile export into one clean row per firm.

The raw file has the same fields in different columns for different firms (a missing description or
tag shifts everything), so every cell is classified by what it contains, not by its column.

Usage: python flatten_axial.py RAW.csv CLEAN.csv [--repo /path/to/repo]
Nothing is removed. Problems are flagged in columns.
"""
import argparse, glob, json, re, sys
import pandas as pd
from common import cl

DATE = re.compile(r'^[A-Z][a-z]{2} \d{4}$')
VIA = re.compile(r'(\d+)\s+Closed Deals?\s+via Axial', re.I)
TOT = re.compile(r'(\d+)\s+Total Closed Deals?', re.I)
ACT = re.compile(r'^(Acquired|Invested in|Recapitalized|Merged|Partnered|Sold|Exited|Divested|Closed)\b', re.I)
STOP = r'\b(llc|inc|lp|l\.p|ltd|co|corp|corporation|the|and)\b'
NB = re.compile(r'\b(lender|lending|credit|debt|mezzanine|bank|mortgage|real estate|reit|venture capital|seed stage|'
                r'early[- ]stage|hedge fund|wealth management|asset management|crypto|fund of funds|broker|'
                r'investment bank|m&a advis|advisory)\b', re.I)
SF = re.compile(r'search fund|searcher|self-funded search|first[- ]time', re.I)

def key(s):
    return ' '.join(re.sub(STOP, '', re.sub(r'[^a-z0-9 ]', ' ', s.lower())).split())

def parse(raw):
    d = pd.read_csv(raw, dtype=str, header=None, keep_default_na=False).iloc[1:]
    rows = []
    for _, r in d.iterrows():
        o = dict(link='', name='', tag='', via='', total='', desc='', deals=[])
        pend = ''
        for c in [x.strip() for x in r.tolist()]:
            if not c: continue
            if c.startswith('https://www.axial.net/company/'): o['link'] = c; continue
            if c.startswith('http') and ('amazonaws' in c or '.svg' in c or c.endswith(('.png', '.jpg'))): continue
            if VIA.search(c): o['via'] = VIA.search(c).group(1); continue
            if TOT.search(c): o['total'] = TOT.search(c).group(1); continue
            if re.match(r'^(Actively Sourcing|Not Currently|Open to|Selectively)', c, re.I): o['tag'] = c; continue
            if DATE.match(c): pend = c; continue
            if ACT.match(c): o['deals'].append((pend, c)); pend = ''; continue
            if not o['name'] and len(c) < 80: o['name'] = c; continue
            if len(c) >= 60 and not o['desc']: o['desc'] = c
        rows.append(o)
    return rows

def known_domains(repo):
    """name-key -> {(domain, source)} from the lists we already hold."""
    idx = {}
    def add(n, dm, src):
        if n and dm: idx.setdefault(key(n), set()).add((cl(dm), src))
    try:
        m = pd.read_csv(f'{repo}/data/dream100-MASTER.csv', dtype=str).fillna('')
        for n, dm in zip(m.firm, m.domain): add(n, dm, 'Dream 100')
        for n, dm in zip(m.firm_short_name, m.domain): add(n, dm, 'Dream 100')
    except Exception: pass
    for f, tag in [('data/apollo-upload-domains.csv', 'Apollo list A'), ('data/apollo-upload-domains-2.csv', 'Apollo list B')]:
        try:
            u = pd.read_csv(f'{repo}/{f}', dtype=str).fillna('')
            for n, dm in zip(u.name, u.domain): add(n, dm, tag)
        except Exception: pass
    for f in glob.glob(f'{repo}/data/domain-lists/*.csv'):
        try: u = pd.read_csv(f, dtype=str).fillna('')
        except Exception: continue
        nc = [c for c in u.columns if c.lower() in ('name', 'firm')]
        dc = [c for c in u.columns if c.lower() in ('domain', 'website')]
        if nc and dc:
            for n, dm in zip(u[nc[0]], u[dc[0]]): add(n, dm, 'older lists')
    return idx

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('raw'); ap.add_argument('out'); ap.add_argument('--repo', default='.')
    a = ap.parse_args()
    idx = known_domains(a.repo)
    out = []
    for o in parse(a.raw):
        hit = idx.get(key(o['name']), set())
        srcs = sorted({s for _, s in hit}); doms = sorted({d for d, _ in hit})
        dl = o['deals']
        out.append(dict(
            firm_name=o['name'], axial_link=o['link'],
            actively_sourcing='yes' if o['tag'] else '', closed_deals_total=o['total'], closed_via_axial=o['via'],
            last_deal=dl[0][0] if dl else '',
            deal_1=' | '.join(dl[0]) if len(dl) > 0 else '', deal_2=' | '.join(dl[1]) if len(dl) > 1 else '',
            deal_3=' | '.join(dl[2]) if len(dl) > 2 else '',
            description=o['desc'], state='',
            in_dream_100='yes' if 'Dream 100' in srcs else '',
            in_our_other_lists=', '.join(s for s in srcs if s != 'Dream 100'),
            domain_from_our_lists=', '.join(doms[:2]),
            flag_non_buyer='yes' if NB.search(o['desc'] + ' ' + o['name']) else '',
            flag_search_fund='yes' if SF.search(o['desc']) else '',
            flag_no_description='yes' if not o['desc'] else ''))
    df = pd.DataFrame(out)
    df['flag_duplicate'] = df.axial_link.duplicated(keep=False).map({True: 'yes', False: ''})
    df.to_csv(a.out, index=False)
    print(f'{len(df)} firms | domain known from our lists: {(df.domain_from_our_lists != "").sum()}')

if __name__ == '__main__':
    main()
