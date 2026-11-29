"""Shared helpers for the Axial domain-finding scripts."""
import re, socket, html, requests, urllib.robotparser as rp

UA = {'User-Agent': 'Mozilla/5.0 (compatible; research-check)'}
SUF = r'\b(llc|inc|lp|l p|ltd|co|corp|corporation|company|the|and|of)\b'
# Words that appear in many investor names; a domain match on these alone proves nothing.
GEN = {'partners','capital','group','holdings','management','equity','investments','investment','ventures',
       'fund','funds','advisors','advisory','growth','strategic','private','principal','asset','family','office',
       'companies','associates','enterprises','international','global','us','usa','cap','investors','trust',
       'industries','llc','inc','ltd','co','corp','the','and','of','lp'}
INV = re.compile(r'invest|acqui|portfolio|private equity|sponsor|family office|buyout|lower middle|'
                 r'founder-owned|holding company|operating compan', re.I)
PARK = re.compile(r'domain (is )?for sale|buy this domain|this domain may be for sale|parked|godaddy|sedo|'
                  r'hugedomains|domain broker|website coming soon|under construction', re.I)
SALEHOST = ('premiumdomains','hugedomains','dan.com','sedo.com','afternic','godaddy','squadhelp','brandbucket','undeveloped')
# Directories, news and databases: never a firm's own website.
SKIP = ('axial.net','linkedin.com','crunchbase.com','pitchbook.com','cbinsights.com','mergr.com','privateequityinfo.com',
        'altss.com','zoominfo.com','facebook.com','twitter.com','x.com','instagram.com','bloomberg.com','dnb.com',
        'wikipedia.org','privsource.com','teaserclub.com','preqin.com','dealroom.co','tracxn.com','signalhire.com',
        'rocketreach.co','owler.com','glassdoor.com','mapquest.com','youtube.com','themiddlemarket.com','prnewswire.com',
        'businesswire.com','globenewswire.com','einpresswire.com','sec.gov','issuu.com','medium.com','substack.com',
        'bizjournals.com','forbes.com','reuters.com','superscout.co','yelp.com','bbb.org','opencorporates.com','manta.com',
        'buzzfile.com','clutch.co','angel.co','wellfound.com','peprofessional.com','pehub.com','citybiz.co','mondaq.com',
        'foundersuite.com','zolidar.com','kando.tech','startupintros.com','inforcapital.com','premieralts.com',
        'massinvestordatabase.com','fundcomb.com','unicorn-nest.com','caplight.com','openvc.app','pipeseed.com',
        'privateequitylist.com','angelspartners.com','connectsafely.ai','f4.fund','tiktok.com','pinterest.com',
        'reddit.com','quora.com','github.com')

def cl(d):
    """Clean a URL down to a bare host."""
    return re.sub(r'^(https?://)?(www\.)?', '', str(d).strip().lower()).split('/')[0]

def toks(name):
    return [t for t in re.sub(SUF, ' ', re.sub(r'[^a-z0-9 ]', ' ', name.lower().replace('&', ' and '))).split() if t]

def distinctive(name):
    t = toks(name)
    return [x for x in t if x not in GEN] or t

def phrase_re(name):
    t = toks(name)
    return re.compile(r'\b' + r'[\W_]*'.join(re.escape(x) for x in t) + r'\b') if t else None

def robots_ok(dom):
    """True if the site's robots.txt allows a plain crawler to fetch its home page."""
    try:
        r = requests.get(f'https://{dom}/robots.txt', timeout=6, headers=UA)
        p = rp.RobotFileParser()
        p.parse(r.text.splitlines() if r.status_code == 200 and '<html' not in r.text[:200].lower() else [])
        return p.can_fetch(UA['User-Agent'], f'https://{dom}/')
    except Exception:
        return True

def page_text(html_text):
    t = re.sub(r'<(script|style)[^>]*>.*?</\1>', '', html_text, flags=re.S)
    return html.unescape(re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', ' ', t)))

def resolves(dom):
    try:
        socket.gethostbyname(dom)
        return True
    except Exception:
        return False

def rank(status):
    s = status or ''
    if s.startswith('confirmed') or s == 'from our lists': return 3
    if s.startswith('likely'): return 2
    if s.startswith('weak'): return 1
    return 0

def have_domain_from_status(status):
    """yes / yes (likely) / maybe / no. A domain that exists but could not be confirmed is 'maybe', not 'no'."""
    r = rank(status)
    if r == 3: return 'yes'
    if r == 2: return 'yes (likely)'
    s = status or ''
    if r == 1 or s.startswith(('ambiguous', 'blocked')): return 'maybe'
    return 'no'

def recompute_have_domain(df):
    """Set have_domain and website from domain_status, keeping any downgrade made by final_check.py."""
    df['have_domain'] = df.domain_status.map(have_domain_from_status)
    if 'final_check' in df:
        bad = df.final_check.str.startswith(('dead', 'problem')) & df.have_domain.isin(['yes', 'yes (likely)'])
        df.loc[bad, 'have_domain'] = 'maybe'
    df['website'] = df.apply(lambda r: ('https://' + r.domain) if r.have_domain in ('yes', 'yes (likely)') and r.domain else '', axis=1)
    return df
