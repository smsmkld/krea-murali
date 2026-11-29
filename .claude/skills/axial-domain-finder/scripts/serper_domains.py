"""Step 3: use Serper.dev (Google search + page reader) for firms still marked 'maybe' or 'no'.

Two phases, each merges into the file (rules below) and never removes a row:
  search : one Google search per firm ("NAME" hint acquisitions official website). Directories and news sites are
           skipped; the top 3 other results are opened and scored on the full firm name, investing language and how
           many words of the Axial description appear on the page.
  read   : for firms that still have a candidate domain marked 'maybe', read the home page through Serper's page
           reader and re-score it. Pages whose robots.txt blocks crawlers are NOT read through Serper either.

Acceptance rules (learned the hard way):
  * names whose distinctive letters total < 5 ("S", "MV", "TD") are never accepted from a search result
  * the domain must contain a distinctive word of the firm name, unless the page is 'confirmed' with a strong
    description match (>= 3 words)
  * .edu / .gov results are rejected
  * if a firm ends up with two good domains, keep the better one in `domain` and the other in `alt_domain`

The API key is NOT in any file. It is saved through the secure credential form for the hosts
google.serper.dev and scrape.serper.dev; the proxy adds the header, so requests are sent without a key.
Cost: 1 credit per search, 2 per page read.

Usage: python serper_domains.py search IN.csv OUT.csv
       python serper_domains.py read   IN.csv OUT.csv
"""
import argparse, concurrent.futures as cf, re, sys, time
from collections import Counter
import pandas as pd, requests
from common import *


def serp(q):
    for _ in range(3):
        try:
            r = requests.post('https://google.serper.dev/search', json={'q': q, 'num': 8, 'gl': 'us'},
                              headers={'Content-Type': 'application/json'}, timeout=20)
            if r.status_code == 200: return r.json().get('organic', [])
            time.sleep(2)
        except Exception:
            time.sleep(2)
    return []

def scrape(dom):
    for _ in range(2):
        try:
            r = requests.post('https://scrape.serper.dev', json={'url': f'https://{dom}/'},
                              headers={'Content-Type': 'application/json'}, timeout=45)
            if r.status_code == 200: return r.json().get('text', '') or ''
            if r.status_code in (429, 500, 502, 503): time.sleep(3)
            else: return None
        except Exception:
            time.sleep(2)
    return None

def keywords(desc):
    w = [x for x in re.sub(r'[^a-z ]', ' ', desc.lower()).split() if len(x) >= 7]
    return [x for x, _ in Counter(w).most_common(14)]

def score(low, name, desc):
    t = [x for x in toks(name)]
    dist = distinctive(name)
    pr = phrase_re(name)
    phrase = bool(pr and pr.search(low))
    dist_all = all(x in low for x in dist)
    ov = sum(1 for k in keywords(desc) if k in low)
    inv = bool(INV.search(low))
    short = sum(len(x) for x in dist) < 5
    if phrase and inv and ov >= 3 and not short: return 'confirmed', ov, 3
    if phrase and inv and ov >= 4 and short: return 'likely', ov, 2
    if (phrase or dist_all) and inv and not short and ov >= 1: return 'likely', ov, 2
    if phrase or dist_all: return 'weak', ov, 1
    return 'no match', ov, 0

def fetch_score(dom, name, desc):
    """Read the page directly (robots-aware) and score it. None if unreadable."""
    if not robots_ok(dom): return None
    try:
        r = requests.get(f'https://{dom}/', timeout=9, headers=UA, allow_redirects=True)
    except Exception:
        return None
    if r.status_code != 200: return None
    return score(page_text(r.text[:200000]).lower(), name, desc)

def host(u):
    return re.sub(r'^www\.', '', requests.utils.urlparse(u).netloc.lower())

def apex(h):
    p = h.split('.')
    return '.'.join(p[-3:]) if len(p) >= 3 and p[-2] in ('co', 'com', 'org', 'net') else '.'.join(p[-2:])

def search_one(row):
    name, desc = row['firm_name'], row['description']
    res = serp(f'"{name}" independent sponsor acquisitions official website')
    cands, seen = [], set()
    for rk, o in enumerate(res, 1):
        h = host(o.get('link', '')); a = apex(h)
        if not h or any(a == s or h.endswith('.' + s) for s in SKIP) or a in seen: continue
        seen.add(a); cands.append((rk, a, o.get('title', ''), o.get('snippet', '')))
    dist = distinctive(name); best = None
    for rk, a, title, snip in cands[:3]:
        sc = fetch_score(a, name, desc)
        ev = (title + ' ' + snip).lower(); serp_name = all(x in ev for x in dist)
        if sc is None:
            if serp_name and rk <= 2: cur = ('likely', a, rk, 0, 'Google result; page not read')
            else: continue
        else:
            lab, ov, pts = sc
            bonus = (1 if serp_name else 0) + (1 if rk == 1 else 0)
            if lab == 'confirmed' and pts + bonus < 3: lab = 'likely'
            if lab == 'no match': continue
            cur = (lab, a, rk, ov, f'Google rank {rk}, description match {ov}')
        if best is None or rank(cur[0]) > rank(best[0]) or (rank(cur[0]) == rank(best[0]) and cur[2] < best[2]): best = cur
    return best

def accept(name, dom, lab, ov):
    dist = distinctive(name)
    if sum(len(x) for x in dist) < 5: return False
    apx = dom.split('.')[0].replace('-', '')
    has_tok = any(len(x) >= 4 and x in apx for x in dist)
    if dom.endswith(('.edu', '.gov')) or '.edu.' in dom: return False
    return has_tok or (lab == 'confirmed' and ov >= 3)

def apply(df, i, dom, lab, source):
    status = {'confirmed': 'confirmed (Google search)', 'likely': 'likely (Google search)',
              'weak': 'weak (Google search, check it is the same firm)'}[lab]
    cur = df.loc[i]
    if cur.domain and cur.domain != dom and lab == 'confirmed': df.loc[i, 'alt_domain'] = cur.domain
    elif cur.domain and cur.domain != dom and not cur.alt_domain:
        df.loc[i, 'alt_domain'] = dom; return
    df.loc[i, ['domain', 'domain_status', 'domain_source']] = [dom, status, source]

def phase_search(df, workers):
    todo = [i for i in df.index if df.loc[i, 'have_domain'] in ('no', 'maybe')]
    print('searching', len(todo), 'firms', flush=True)
    with cf.ThreadPoolExecutor(workers) as ex:
        res = dict(zip(todo, ex.map(lambda i: search_one(df.loc[i]), todo)))
    n = 0
    for i, b in res.items():
        if not b: continue
        lab, dom, rk, ov, note = b
        if not accept(df.loc[i, 'firm_name'], dom, lab, ov): continue
        if rank(df.loc[i, 'domain_status']) >= rank(lab) and df.loc[i, 'domain'] == dom: continue
        apply(df, i, dom, lab, 'serper: ' + note); n += 1
    print('applied', n)

def read_one(row):
    out = []
    for dom in [x for x in (row['domain'], row['alt_domain']) if x]:
        if not robots_ok(dom): out.append((dom, 'blocked', 0, 0)); continue
        txt = scrape(dom)
        if txt is None or len(re.sub(r'\s+', ' ', txt)) < 200: out.append((dom, 'unreadable', 0, 0)); continue
        lab, ov, pts = score(re.sub(r'\s+', ' ', txt).lower(), row['firm_name'], row['description'])
        out.append((dom, lab, ov, pts))
    return out

def phase_read(df, workers):
    todo = [i for i in df.index if df.loc[i, 'have_domain'] == 'maybe' and (df.loc[i, 'domain'] or df.loc[i, 'alt_domain'])]
    print('reading pages for', len(todo), 'firms', flush=True)
    with cf.ThreadPoolExecutor(workers) as ex:
        res = dict(zip(todo, ex.map(lambda i: read_one(df.loc[i]), todo)))
    up = rej = 0
    for i, r in res.items():
        best = sorted(r, key=lambda x: -x[3])[0]
        dom, lab, ov, pts = best
        if pts >= 2:
            other = [x for x in (df.loc[i, 'domain'], df.loc[i, 'alt_domain']) if x and x != dom]
            df.loc[i, ['domain', 'alt_domain', 'domain_status', 'domain_source']] = [
                dom, other[0] if other else '', ('confirmed' if pts == 3 else 'likely') + ' (page read via Serper)', f'serper page read: {lab}, description match {ov}']
            up += 1
        elif all(x[1] == 'no match' for x in r):
            df.loc[i, ['alt_domain', 'domain', 'domain_status', 'domain_source']] = [
                r[0][0], '', 'rejected candidate: its page does not mention the firm', 'serper page read']
            rej += 1
    print('upgraded', up, '| rejected', rej)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('phase', choices=['search', 'read']); ap.add_argument('inp'); ap.add_argument('out')
    ap.add_argument('--workers', type=int, default=8)
    a = ap.parse_args()
    df = pd.read_csv(a.inp, dtype=str).fillna('')
    for c in ('domain', 'alt_domain', 'domain_status', 'domain_source', 'have_domain', 'website'):
        if c not in df: df[c] = ''
    (phase_search if a.phase == 'search' else phase_read)(df, a.workers)
    df['have_domain'] = df.domain_status.map(have_domain_from_status)
    df['website'] = df.apply(lambda r: ('https://' + r.domain) if r.have_domain in ('yes', 'yes (likely)') and r.domain else '', axis=1)
    df.to_csv(a.out, index=False)
    print(df.have_domain.value_counts().to_dict())

if __name__ == '__main__':
    main()
