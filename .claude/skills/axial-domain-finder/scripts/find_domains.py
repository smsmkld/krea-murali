"""Step 2: find each firm's website by guessing, with strict page checks. No paid API needed.

Order of attempts for every firm that has no confirmed domain yet:
  1. domain already known from our lists (written by flatten_axial.py)
  2. name + common endings: .com .io .inc .co .net .org .capital .partners .group .vc .us
  3. last word of the name used as the ending ("Mobility VC" -> mobility.vc, "Hyak Capital" -> hyak.capital)
A guess is kept only if the page loads, is not parked, and the FULL firm name plus investing language are on it.
Short or generic names are never "confirmed" (they match unrelated companies).

Usage: python find_domains.py IN.csv OUT.csv [--workers 32]
"""
import argparse, concurrent.futures as cf, re, socket
import pandas as pd, requests
from common import *

TLDS = ['.com', '.io', '.inc', '.co', '.net', '.org', '.capital', '.partners', '.group', '.vc', '.us']
WORDTLD = {'vc','capital','partners','group','holdings','ventures','fund','funds','equity','io','ai','co','us','net',
           'org','global','company','investments','finance','money','studio','inc','ltd','llc'}

def variants(name):
    t = toks(name); d = [x for x in t if x not in GEN]; v = []
    v.append(''.join(t))
    if d:
        dj = ''.join(d)
        v += [dj, dj + 'cap', dj + 'capital', dj + 'partners', dj + 'group']
    v.append(''.join('cap' if x == 'capital' else x for x in t))
    if t and t[-1] in GEN and d: v.append(''.join(t[:-1]))
    out = []
    for x in v:
        if x and len(x) >= 4 and x not in out: out.append(x)
    return [(x, 'short' if d and x == ''.join(d) else 'full') for x in out[:6]]

def word_as_tld(name):
    t = [x for x in re.sub(r'[^a-z0-9 ]', ' ', name.lower().replace('&', ' and ')).split() if x not in ('the', 'and', 'of')]
    out = []
    if len(t) >= 2 and t[-1] in WORDTLD:
        base = ''.join(t[:-1]); out.append(base + '.' + t[-1])
        nb = ''.join(x for x in t[:-1] if x not in GEN)
        if nb and nb != base: out.append(nb + '.' + t[-1])
    seen = []
    for x in out:
        if x not in seen and len(x.split('.')[0]) >= 3: seen.append(x)
    return seen

def check(dom, name, vtype):
    """Return (status, final_domain) or None."""
    if not resolves(dom): return None
    if not robots_ok(dom): return ('blocked by robots', dom)
    try:
        r = requests.get(f'https://{dom}/', timeout=9, headers=UA, allow_redirects=True)
    except Exception:
        return None
    if r.status_code != 200: return None
    final = re.sub(r'^www\.', '', requests.utils.urlparse(r.url).netloc.lower())
    if any(x in final for x in SALEHOST): return ('parked / for sale', '')
    h = r.text[:200000]
    ti = re.search(r'<title[^>]*>(.*?)</title>', h, re.S | re.I)
    import html as _h
    title = _h.unescape(ti.group(1)).lower() if ti else ''
    low = page_text(h).lower()
    if PARK.search(low[:3000]) and len(low) < 4000: return ('parked / for sale', '')
    d_t = distinctive(name)
    if sum(len(x) for x in d_t) < 5: return ('ambiguous: name too short to confirm', final)
    pr = phrase_re(name); phrase = bool(pr and (pr.search(title) or pr.search(low)))
    in_title = all(x in title for x in d_t); in_text = all(x in low for x in d_t)
    inv = bool(INV.search(low))
    if phrase and inv: return ('confirmed', final)
    if in_title and inv and vtype == 'full': return ('likely', final)
    if (in_title or in_text) and vtype == 'full': return ('weak: name on page, check it is the same firm', final)
    return None

def find(row):
    name = row['firm_name']
    best = (rank(row.get('domain_status', '')), row.get('domain_status', ''), row.get('domain', ''), row.get('domain_source', ''))
    cands = [(v + t, vt) for v, vt in variants(name) for t in TLDS][:44] + [(w, 'full') for w in word_as_tld(name)]
    for dom, vt in cands:
        res = check(dom, name, vt)
        if not res: continue
        st, fin = res; fin = fin or dom
        if rank(st) > best[0]:
            best = (rank(st), st, fin, 'guessed ' + dom)
        if st == 'confirmed': break
    return best

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('inp'); ap.add_argument('out'); ap.add_argument('--workers', type=int, default=32)
    a = ap.parse_args()
    socket.setdefaulttimeout(5)
    df = pd.read_csv(a.inp, dtype=str).fillna('')
    for c in ('domain', 'alt_domain', 'domain_status', 'domain_source', 'have_domain', 'website'):
        if c not in df: df[c] = ''
    # step 1: domains we already hold
    for i, r in df.iterrows():
        if not r.domain and r.get('domain_from_our_lists', ''):
            d0 = r.domain_from_our_lists.split(', ')[0]
            df.loc[i, ['domain', 'domain_status', 'domain_source']] = [d0, 'from our lists', 'our lists']
    todo = [i for i in df.index if rank(df.loc[i, 'domain_status']) < 3]
    print('trying', len(todo), 'firms', flush=True)
    with cf.ThreadPoolExecutor(a.workers) as ex:
        res = dict(zip(todo, ex.map(lambda i: find(df.loc[i]), todo)))
    for i, b in res.items():
        if b[2] and (b[2] != df.loc[i, 'domain']) and df.loc[i, 'domain']: df.loc[i, 'alt_domain'] = df.loc[i, 'domain']
        df.loc[i, ['domain_status', 'domain', 'domain_source']] = [b[1] or 'not found', b[2], b[3]]
    df['have_domain'] = df.domain_status.map(have_domain_from_status)
    df['website'] = df.apply(lambda r: ('https://' + r.domain) if r.have_domain in ('yes', 'yes (likely)') and r.domain else '', axis=1)
    df.to_csv(a.out, index=False)
    print(df.have_domain.value_counts().to_dict())

if __name__ == '__main__':
    main()
