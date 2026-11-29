"""Step 4: last double check of every domain before the list is used.

For each firm with a domain (and alt_domain) it checks:
  * the domain resolves and the site answers
  * the domain accepts email (MX record, looked up over DNS-over-HTTPS)
  * the page is not parked / for sale
  * the site does not redirect to a different company
  * the firm's name (and investing language) is on the page
  * no other firm in the list uses the same domain
Adds: final_check ('ok' or the problem), has_mail, final_domain (after redirects). Firms with a problem and
have_domain 'yes' / 'yes (likely)' are downgraded to 'maybe'. Nothing is removed.

Usage: python final_check.py IN.csv OUT.csv [--workers 24]
"""
import argparse, concurrent.futures as cf, re, socket, html as _h
import pandas as pd, requests
from common import *

def has_mail(dom):
    try:
        j = requests.get('https://cloudflare-dns.com/dns-query', params={'name': dom, 'type': 'MX'},
                         headers={'accept': 'application/dns-json'}, timeout=8).json()
        return 'yes' if j.get('Answer') else 'no'
    except Exception:
        return 'unknown'

def serper_read(dom, name):
    """Fallback for sites that answer a browser but not our crawler (bot blocks, JavaScript pages).
    Uses Serper's page reader (2 credits). Only called when robots.txt allows the page."""
    try:
        r = requests.post('https://scrape.serper.dev', json={'url': f'https://{dom}/'},
                          headers={'Content-Type': 'application/json'}, timeout=45)
        if r.status_code != 200: return None
        low = re.sub(r'\s+', ' ', r.json().get('text', '') or '').lower()
    except Exception:
        return None
    if len(low) < 200: return None
    dist = distinctive(name); pr = phrase_re(name)
    on = bool((pr and pr.search(low)) or all(x in low for x in dist))
    if not on: return 'problem: firm name not on the home page (read via Serper)'
    if not INV.search(low): return 'check: name on page but no investing language (read via Serper)'
    return 'ok (read via Serper)'

USE_SERPER = False

def check_one(dom, name):
    res = _check_one(dom, name)
    if USE_SERPER and res[0].startswith(('dead', 'problem: firm name', 'problem: site returned')) and dom and robots_ok(dom):
        fb = serper_read(dom, name)
        if fb: return (fb, res[1] or dom, res[2])
    return res

def _check_one(dom, name):
    if not dom: return ('', '', '')
    if not resolves(dom): return ('dead: domain does not resolve', '', has_mail(dom))
    mail = has_mail(dom)
    if not robots_ok(dom): return ('ok (page not read: robots.txt blocks crawlers)', dom, mail)
    try:
        r = requests.get(f'https://{dom}/', timeout=10, headers=UA, allow_redirects=True)
    except Exception:
        return ('dead: site does not answer', '', mail)
    if r.status_code != 200: return (f'problem: site returned {r.status_code}', '', mail)
    final = re.sub(r'^www\.', '', requests.utils.urlparse(r.url).netloc.lower())
    if any(x in final for x in SALEHOST): return ('problem: parked / for sale page', final, mail)
    h = r.text[:200000]; low = page_text(h).lower()
    if PARK.search(low[:3000]) and len(low) < 4000: return ('problem: parked / for sale page', final, mail)
    dist = distinctive(name)
    pr = phrase_re(name)
    ti = re.search(r'<title[^>]*>(.*?)</title>', h, re.S | re.I)
    title = _h.unescape(ti.group(1)).lower() if ti else ''
    name_on_page = bool((pr and (pr.search(title) or pr.search(low))) or all(x in low for x in dist))
    fa = final.split('.')[0].replace('-', ''); da = dom.split('.')[0].replace('-', '')
    if fa != da and not any(len(x) >= 4 and x in fa for x in dist):
        return (f'problem: redirects to a different name ({final})', final, mail)
    if not name_on_page: return ('problem: firm name not on the home page', final, mail)
    if not INV.search(low): return ('check: name on page but no investing language', final, mail)
    return ('ok', final, mail)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('inp'); ap.add_argument('out'); ap.add_argument('--workers', type=int, default=24)
    ap.add_argument('--serper-fallback', action='store_true', help='re-read flagged pages through Serper (2 credits each)')
    a = ap.parse_args()
    global USE_SERPER
    USE_SERPER = a.serper_fallback
    socket.setdefaulttimeout(5)
    df = pd.read_csv(a.inp, dtype=str).fillna('')
    for c in ('alt_domain', 'final_check', 'has_mail', 'final_domain', 'alt_final_check'):
        if c not in df: df[c] = ''
    idx = [i for i in df.index if df.loc[i, 'domain'] or df.loc[i, 'alt_domain']]
    print('checking', len(idx), 'firms', flush=True)
    def work(i):
        r = df.loc[i]
        return check_one(r.domain, r.firm_name), check_one(r.alt_domain, r.firm_name)
    with cf.ThreadPoolExecutor(a.workers) as ex: res = dict(zip(idx, ex.map(work, idx)))
    for i, (m, alt) in res.items():
        df.loc[i, ['final_check', 'final_domain', 'has_mail']] = list(m)
        df.loc[i, 'alt_final_check'] = alt[0]
    used = df[df.domain != ''].groupby('domain').firm_name.nunique()
    dup = set(used[used > 1].index)
    for i in df.index:
        if df.loc[i, 'domain'] in dup:
            df.loc[i, 'final_check'] = ('problem: same domain used by another firm; ' + df.loc[i, 'final_check']).strip('; ')
    bad = df.final_check.str.startswith(('dead', 'problem')) & df.have_domain.isin(['yes', 'yes (likely)'])
    df.loc[bad, 'have_domain'] = 'maybe'; df.loc[bad, 'website'] = ''
    df.to_csv(a.out, index=False)
    print('firms with a domain:', len(idx), '| ok:', (df.final_check.str.startswith('ok')).sum(),
          '| problems:', df.final_check.str.startswith(('dead', 'problem')).sum(),
          '| downgraded to maybe:', int(bad.sum()))
    print('mail records: yes', (df.has_mail == 'yes').sum(), '| no', (df.has_mail == 'no').sum())

if __name__ == '__main__':
    main()
