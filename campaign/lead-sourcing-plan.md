# Lead sourcing plan: independent sponsors, family offices, private equity

Status: draft brief. The owner will fill in what to do next; nothing here is scraped yet.

## Goal
At least **1,000 usable leads per ICP** (independent sponsors, family offices, private equity), each with a name, a verified email and a reason it fits. Right now we have far fewer than that for every ICP.

## Where we stand today (contacts with emails, not counting the Dream 100)

| ICP | Contacts we hold | Domains waiting on the Apollo export | Gap to 1,000 |
|---|---|---|---|
| Independent sponsors | 114 (98 from Murali's list, 16 found on firm sites, marked "verify first") | about 122 in the two Apollo lists, plus some "type unclear" | about 890 |
| Family offices | 207 from Murali's list (136 have only a weak Apollo keyword tag) | about 1,156 | about 790 before the export |
| Private equity (last tier, approved by Murali) | about 99 in Murali's list, not yet filtered | about 1,384 | about 900 before the export |

These are counts from the files, not forecasts. The Apollo export (both lists, 1 to 50 employees, owner/partner titles, verified email) is the main source still to come.

## What we learned from tests (so we do not repeat them)
- **Firm websites:** in a test of 63 independent sponsor firms with a website but no contact, about 30% yielded a person or a published email. Most small sponsor sites publish nothing. Names are findable; emails mostly are not.
- **Firms with no website (285 Axial names):** a web search for 8 of them found no websites and no emails. Not worth running at scale.
- **Mailbox checks:** from here I can confirm a domain accepts mail (DNS lookup) but not that a single mailbox exists. Guessed emails need a real verifier, and catch-all domains cannot be confirmed.
- **Apollo** gives real, verified emails and is the only source that has scaled so far.

## Rules that apply to every source (from CLIENT.md)
- Do not scrape LinkedIn, Crunchbase, Axial, Apollo or Google News in bulk. Use official exports, paid databases and public pages.
- Respect robots.txt and skip login pages.
- Never contact: search funds, brokers posing as buyers, strategic buyers with corp dev, contingency-only buyers, large PE with in-house deal teams, SBA-financed buyers, past clients, AMCA, K.R. Abraham, Harbour Group.
- Private equity goes last and only as Murali approved.
- Every personalization line needs a source URL, or it says NO_LINE.

## Columns every lead needs
email, first_name, last_name, title, company, website, send_order, check (plus a hidden source tag so duplicates can be traced).

## Dedupe before anything is added
Compare each new lead to `data/master-lead-list.csv` by email and by firm domain, and to the Dream 100.

## Source ideas to evaluate (owner to decide)
1. Apollo exports: list A (1,502 domains) and list B (2,477 domains), both in `data/`.
2. Crunchbase acquisitions sheet: 598 buyer firms with dated deals (already matched to the lists; gives real deal lines).
3. Public lists: SBIA independent sponsor deals page, McGuireWoods directory, LP Legal sponsor interviews, ACG chapter pages, iGlobal Forum speaker pages, SEC Form D filings.
4. Firm websites for names and published emails (small yield).
5. Murali's own network and Axial teaser activity (warmest leads).
6. Other paid databases, if the budget allows.

## Open questions for the owner
- Which sources should we run first for each ICP?
- Which verifier will check emails after sourcing?
- How many sends per day can the inboxes handle, so we know how big a batch is useful?
- Should "type unclear" firms with owner or partner titles count as independent sponsors?

See also `data/lead-sourcing-filters.md` for the full filter sheet.
