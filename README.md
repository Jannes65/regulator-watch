# Regulator Watch

Internal reference for AI Notary. One living page tracking where financial
regulators require someone to **prove what an automated system did or decided**,
plus the public weekly edition shown on the AI Notary website at
https://www.ai-notary.ai/watch.

## Two things, two audiences

- `index.html` is the internal working page. It is **not published**.
- `docs/` is the only folder GitHub Pages serves:
  - `docs/editions/<YYYY-MM-DD>.json` — one public edition per week, plain text
    and links only, in the format the website reads
    (`regulator-watch-edition/1`). Once committed, an edition never changes:
    its fixed link, www.ai-notary.ai/watch/<date>, is what a weekly post points at.
  - `docs/editions/index.json` — every edition, newest first.
  - `docs/index.html` and `docs/404.html` — redirect anyone arriving at the
    old github.io address to www.ai-notary.ai/watch.

GitHub Pages setting: branch `main`, folder `/docs`.

Before committing an edition, run:

```
python3 scripts/check_edition.py
```

It checks the format, the public language rules, the index, and that no
earlier edition has been changed.

## What this is

`index.html` is a single page, updated in place — not a series of reports.
It holds the current position across six jurisdiction blocks (EU, UK, US,
South Africa, Australia, global bodies), a deep dive on South Africa, and an
update log with one line per weekly sweep.

Superseded items are removed rather than archived. **Git history is the archive**
— every Monday's state is a commit, so you can diff week over week and show what
the page said on any past date.

## Reading it

The working page has no hosting and no build step. `index.html` is a single
self-contained page: clone the repo and open it in a browser. Everything it
needs is `assets/style.css` alongside it.

## How it updates

A scheduled task runs every Monday at 07:00 Europe/Berlin, sweeps the
twenty-four regulators from primary sources only, and edits `index.html` in place
between these markers:

| Marker pair | Region |
|---|---|
| `WATCH:STAMP_START` / `WATCH:STAMP_END` | last-swept line |
| `WATCH:STATE_START` / `WATCH:STATE_END` | six jurisdiction blocks |
| `WATCH:LOG_START` / `WATCH:LOG_END` | update log (prepend only) |

Leave those comments in the file. Everything else is hand-maintained.

It then writes that week's public edition to `docs/editions/`, adds it to
`docs/editions/index.json`, and runs `scripts/check_edition.py` until it passes.
Nothing is public until you push, so the Monday review covers the public
edition too.

The task commits for you but does not push — pushing needs credentials the
sandbox does not have. Monday morning there is a commit waiting; review it and
push when you are happy.

```
git push
```

If a commit is ever refused with `Unable to create '.git/index.lock': File
exists`, delete the stale `.lock` files under `.git` and retry. The sandbox
cannot always clean up after itself.

## Rules the sweep follows

Priority order, deliberately backwards from most monitoring — a decision not
yet made is the most useful signal:

1. Open consultations and discussion papers
2. Published consultation responses
3. Enforcement actions involving automated decisions
4. Speeches by senior supervisors
5. Final guidance, circulars and rules

Primary sources only: the regulator's own site, never a vendor blog or law-firm
summary. No speculation about what a regulator might do. If a document can't be
opened, that is recorded as a coverage gap rather than summarised second-hand.

## Standing content — do not delete

- The South Africa deep dive (`id="south-africa"`), built from the FSCA–PA
  November 2025 report, its databook and the survey instrument.
- POPIA s71 and FAIS automated-advice entries — live legal obligations, not news.

## Structure

```
index.html                 the internal working page (not published)
assets/style.css           its only stylesheet
docs/editions/*.json       the public weekly editions (published)
docs/index.html, 404.html  redirects to www.ai-notary.ai/watch (published)
scripts/check_edition.py   the check run before committing an edition
```
