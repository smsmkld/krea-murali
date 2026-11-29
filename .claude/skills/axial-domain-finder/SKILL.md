---
name: axial-domain-finder
description: Turn a raw Axial tile export (tier 1, tier 2, tier 3 files of independent sponsors and family offices) into one clean row per firm and find each firm's real website domain. Use this whenever the user sends a new Axial tier file, says "find the domains", "do the same as tier 1", "clean this Axial list", or asks to match firm names to domains before an Apollo upload or match. Also use it to re-check domains already in the axial folder.
---

# Axial domain finder

Read CLIENT.md first, as CLAUDE.md requires. Never send or contact anyone. Output files only.

This is the process used on tier 1 (481 firms). It ended with 257 usable domains (53%), 93 maybe and 131 none. Tier 2 and tier 3 should go through the same steps. The scripts are in `scripts/` next to this file.

## Rules that apply to every step
- **Remove nothing.** The user decides when to remove. A problem becomes a flag column or a downgraded status, never a deleted row.
- **No bulk scraping of Axial, LinkedIn, Crunchbase, Apollo or Google News.** The user scrapes Axial by hand and sends the file. Axial blocks automated requests with Cloudflare; do not try to get around it.
- **Respect robots.txt.** If a firm's site blocks crawlers, do not read its pages, and do not read them through Serper either. Mark it "not read: robots.txt".
- **The Serper key is never written down.** It is saved through the secure credential form for `google.serper.dev` and `scrape.serper.dev` (ask with the credential tool if a request returns 403). Send requests without a key; the proxy adds it.
- **Never push to the repo unless the user says so.** When they do, push only the files they named (the project has used an isolated worktree commit so other local commits stay local).
- Keep a `have_domain` column on every file: `yes`, `yes (likely)`, `maybe`, `no`. The user matches the next Apollo list against it.

## Steps (run in order, report counts after each)

### 1. Flatten the raw file
`python scripts/flatten_axial.py RAW.csv axial/axial-tierN.csv --repo .`
- The raw file puts the same field in different columns for different firms (a missing description or tag shifts everything). The script reads each cell by what it contains.
- Result: one row per firm with firm name, Axial link, actively sourcing, closed deals, last deal date, three recent deals, description, and flags (`in_dream_100`, `in_our_other_lists`, `domain_from_our_lists`, `flag_non_buyer`, `flag_search_fund`, `flag_no_description`, `flag_duplicate`).
- Tell the user: firms parsed, how many already have a domain from our lists, how many flagged. There is no type column: every firm in the Axial independent-sponsor export is treated as an independent sponsor, so it is not guessed from the description.
- There is no state in the raw file. Ask the user for a `state` column from their per-state scrape.

### 2. Guess domains (free)
`python scripts/find_domains.py axial/axial-tierN.csv axial/axial-tierN.csv`
- Order: our lists, then name plus endings (.com .io .inc .co .net .org .capital .partners .group .vc .us), then the last word of the name as the ending ("Mobility VC" is `mobility.vc`).
- A guess is kept only if the full firm name and investing language are on the page. Short or generic names (letters total under 5, like "TD", "MG", "Bench") are never confirmed.
- First run (before the strict rule) wrongly confirmed unrelated sites (inman.com for Inman Capital Partners, a domain-for-sale page for Zion Peak). Do not loosen the rule.

### 3. Serper: Google search, then page reading
`python scripts/serper_domains.py search axial/axial-tierN.csv axial/axial-tierN.csv`
`python scripts/serper_domains.py read   axial/axial-tierN.csv axial/axial-tierN.csv`
- Search: one Google query per unresolved firm; skip directories and news; open the top 3 results; score on the full name, investing words and how many words of the Axial description appear.
- Read: re-score the home page of every remaining "maybe" through Serper's page reader (2 credits a page). It catches sites that need JavaScript.
- Rejected on purpose: names too short to trust, domains that do not contain a word of the firm's name, .edu and .gov.
- If a firm has two good domains, the better is `domain` and the other is `alt_domain`. Always keep both.
- Cost on tier 1: about 290 credits for the search, about 280 for the page reads. Tell the user the cost before running.
- Google Maps search (`google.serper.dev/maps`) was tried on tier 1. It matched 23 of 224 firms in the West and almost all were the wrong company, at 3 credits a query. Do not run it again; most of these firms are virtual and have no office listing. It is only useful for the address of a firm with a real office.

### 4. Final double check
`python scripts/final_check.py axial/axial-tierN.csv axial/axial-tierN.csv`
- Per domain: resolves, answers, parked or for sale, redirects to a different company, firm name on the page, investing language, mail records (`has_mail`), and domains shared by two firms.
- Adds `final_check`, `final_domain`, `has_mail`, `alt_final_check`. A firm marked yes or likely with a real problem is moved to `maybe`.

### 5. Publish and report
- Show the totals table: yes, yes (likely), maybe, no, usable (yes plus likely). Name examples and the rejected ones.
- A live view helps: an artifact page that reads the CSV (search, filter by domain status and flags, sort). Republish the same page for each tier.
- Say what is still weak: "likely" means the page loaded and the name matched, not that a different firm with the same name is ruled out.

## Expected yield (tier 1)
- 48 of 481 from our own lists; about 95 more from guessing; Serper search about 31; page reading about 32; final usable 257.
- The rest are small, obscure firms with little web presence. Tomorrow's Apollo list matched by name is the best next source for them.

## After the domains
- Match the user's Apollo export to the axial files by `domain` and `alt_domain`, then by firm name. Flag, do not remove, duplicates against `data/master-lead-list.csv` and the Dream 100.
- Contact limits: one or two people per firm. Private equity is last tier. US only.
