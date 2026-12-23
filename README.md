# CV agenda

Every Tuesday morning a GitHub Action fetches the CV Amsterdam programme for the next 10 days (Tuesday to the Thursday after) and saves it to `data/latest.json`, with all screenings of each day.

A scheduled Claude task then picks out the classics, horror and sci-fi films, saves them to `picks/<date>.json`, and runs `build.py`, which:

- builds the web page in `docs/` (served by GitHub Pages at https://es24h.com/cv-sched/), with one page per week and the newest as `index.html`
- writes the email text, which the task then sends

The page holds all screenings of the picks. A filter, on by default, limits weekdays to screenings starting 18:00–20:00; Saturday and Sunday always show the whole day. The email only has the filtered selection.

Screening times, venues and ticket links come from the data file named in the picks file, so the page and the email always match the data.

Rebuild by hand: `python build.py picks/<date>.json` (prints the email text).

Run it by hand: Actions → "Fetch CV programme" → Run workflow.
