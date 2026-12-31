# swim-schedule

TV-friendly page showing drop-in swim times for Carrville CC, Maple CC (Vaughan) and Pan Am Centre (Markham) for the next 14 days.

- `scraper/` – read-only PerfectMind scraper (`python scraper/swim.py --json site/data.json`; `--recreational` adds rec swim).
- `site/index.html` – static page that reads `data.json` and auto-refreshes every 5 minutes.
- `.github/workflows/pages.yml` – hourly (and on push / manual) run: scrape, then deploy `site/` to GitHub Pages. `data.json` is a deploy artifact and is never committed.

Preview locally: `python scraper/swim.py --json site/data.json && python -m http.server -d site`.
Unofficial: uses PerfectMind's internal endpoints; keep it low-volume.
