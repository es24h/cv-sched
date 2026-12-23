#!/usr/bin/env python3
"""Build the film picks web page (docs/) and email text from a picks file.

Usage:
    python build.py picks/2026-12-08.json            # build site, print email text
    python build.py picks/2026-12-08.json --email out.txt

A picks file names the data file it was made from and lists the chosen films
by slug; screenings (times, venues, tickets) are taken from that data file.

    {
      "data_file": "data/2026-12-08.json",
      "note": "",                       # optional, shown at the top (e.g. stale data)
      "picks": [
        {"slug": "a-space-odyssey", "title": "2001: A Space Odyssey",
         "year": 1968, "director": "Stanley Kubrick",
         "categories": ["Classic", "Sci-fi"],
         "description": "Kubrick's voyage from apes to the stars.",
         "why": ""}                     # optional: why it qualifies, if not obvious
      ],
      "borderline": ["Wicker (fantasy comedy, not really horror)"]
    }

Every picks/*.json gets its own page docs/<from>.html; docs/index.html shows
the newest week and links to the earlier ones.

The page holds all screenings of the picks. Weekday screenings that don't start
18:00-20:00 are hidden by a filter that is on by default; the email leaves them out.
"""
import argparse
import datetime as dt
import glob
import html
import json
import os
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))
SITE_URL = "https://es24h.com/cv-sched/"
WEEKDAY_FROM, WEEKDAY_TO = "18:00", "20:00"  # inclusive start-time window
CAT_ORDER = ["Classic", "Horror", "Sci-fi"]


def load(path):
    with open(os.path.join(ROOT, path), encoding="utf-8") as f:
        return json.load(f)


def d(s):
    return dt.date.fromisoformat(s)


def day_label(s):
    x = d(s)
    return f"{x:%a} {x.day} {x:%b}"


def period_label(frm, to):
    return f"{day_label(frm)} – {day_label(to)}"


def in_window(day, start):
    """Weekend cinema day, or a weekday screening starting 18:00-20:00."""
    return d(day).weekday() >= 5 or (start[:10] == day and WEEKDAY_FROM <= start[11:16] <= WEEKDAY_TO)


def resolve(picks_path):
    """Return a dict with period, note, borderline, films and per-day schedule."""
    p = load(picks_path)
    data = load(p["data_file"])
    by_slug = {f["slug"]: f for f in data["films"]}
    films, days, missing = [], {}, []
    for pick in p["picks"]:
        f = by_slug.get(pick["slug"])
        if not f:
            missing.append(pick["slug"])
            continue
        cats = sorted(pick["categories"], key=lambda c: CAT_ORDER.index(c) if c in CAT_ORDER else 9)
        film = dict(pick, categories=cats, screenings=[])
        for s in sorted(f["screenings"], key=lambda s: s["start"]):
            sc = {
                "day": s["cinema_day"],
                "start": s["start"],
                "time": s["start"][11:16],
                "early": in_window(s["cinema_day"], s["start"]),
                "venue": s["venue"],
                "no_subs": "noSubtitles" in (s.get("tags") or []),
                "tickets": s.get("tickets") or "",
            }
            film["screenings"].append(sc)
            days.setdefault(sc["day"], []).append((sc, film))
        if film["screenings"]:
            films.append(film)
    if missing:
        sys.exit(f"Unknown slugs in {picks_path}: {', '.join(missing)}")
    for k in days:
        days[k].sort(key=lambda t: (t[0]["start"], t[1]["title"]))
    films.sort(key=lambda f: f["title"].lower().lstrip("¿¡"))
    return {
        "from": data["from"],
        "to": data["to"],
        "note": p.get("note", ""),
        "borderline": p.get("borderline", []),
        "films": films,
        "days": dict(sorted(days.items())),
    }


def credit(f):
    bits = [str(f["year"])] if f.get("year") else []
    if f.get("director"):
        bits.append(f["director"])
    return f" ({', '.join(bits)})" if bits else ""


# ---------- email ----------

def email_text(w):
    """Weekend screenings and weekday ones starting 18:00-20:00 only."""
    days = {day: [r for r in rows if r[0]["early"]] for day, rows in w["days"].items()}
    films = [f for f in w["films"] if any(s["early"] for s in f["screenings"])]
    out = []
    if w["note"]:
        out += [w["note"], ""]
    out.append(f"{period_label(w['from'], w['to'])} – {len(films)} picks")
    for day, rows in days.items():
        if not rows:
            continue
        out += ["", day_label(day)]
        for sc, f in rows:
            line = f"{sc['time']} – {f['title']}{credit(f)} – {sc['venue']} – {' / '.join(f['categories'])}"
            if sc["no_subs"]:
                line += " – no subtitles"
            out.append(line)
    out += ["", "Films"]
    for f in films:
        line = f"{f['title']}: {f['description']}"
        if f.get("why"):
            line += f" ({f['why']})"
        out.append(line)
    if w["borderline"]:
        out += ["", "Borderline: " + "; ".join(w["borderline"])]
    out += ["", f"On the web, including other weekday times: {SITE_URL}"]
    return "\n".join(out) + "\n"


# ---------- web page ----------

CSS = """
:root{--bg:#fbfaf7;--fg:#1d1b18;--mut:#6d675e;--line:#e4e0d8;--card:#fff;
--classic:#8a5a00;--horror:#a1262b;--scifi:#1f5f8b}
@media (prefers-color-scheme:dark){:root{--bg:#161513;--fg:#ece8e1;--mut:#a39d93;
--line:#2c2a26;--card:#1e1c19;--classic:#e0b45c;--horror:#ef7b7f;--scifi:#7db7e0}}
*{box-sizing:border-box}
[hidden]{display:none!important}
body{margin:0;background:var(--bg);color:var(--fg);font:16px/1.5 system-ui,-apple-system,"Segoe UI",sans-serif}
main{max-width:760px;margin:0 auto;padding:28px 18px 60px}
h1{font-size:1.6rem;margin:0 0 4px;letter-spacing:-.01em}
.sub{color:var(--mut);margin:0 0 18px}
.note{background:var(--card);border:1px solid var(--horror);border-radius:8px;padding:10px 14px;margin:0 0 18px}
nav.filters{display:flex;gap:8px;flex-wrap:wrap;margin:0 0 22px}
nav.filters button{font:inherit;font-size:.9rem;border:1px solid var(--line);background:var(--card);color:var(--fg);
border-radius:999px;padding:4px 14px;cursor:pointer}
nav.filters button[aria-pressed=true]{background:var(--fg);color:var(--bg);border-color:var(--fg)}
section.day{margin:0 0 22px}
section.day.past h2,ul.shows li.past{opacity:.45}
nav.filters .toggle::before{content:'○ '}
nav.filters .toggle[aria-pressed=true]::before{content:'✓ '}
nav.filters .sep{width:1px;background:var(--line);margin:2px 4px}
h2{font-size:1.05rem;margin:0 0 6px;padding-bottom:4px;border-bottom:1px solid var(--line)}
ul.shows{list-style:none;margin:0;padding:0}
ul.shows li{display:grid;grid-template-columns:3.4rem 1fr;gap:10px;padding:7px 0;border-bottom:1px dashed var(--line)}
ul.shows li:last-child{border-bottom:0}
.t{font-variant-numeric:tabular-nums;font-weight:600}
.title{font-weight:600}
.title a{color:inherit}
.meta{color:var(--mut);font-size:.9rem}
.tag{display:inline-block;font-size:.72rem;font-weight:600;text-transform:uppercase;letter-spacing:.04em;
border:1px solid currentColor;border-radius:4px;padding:0 5px;margin-left:6px;vertical-align:1px}
.tag.Classic{color:var(--classic)}.tag.Horror{color:var(--horror)}.tag.Sci-fi{color:var(--scifi)}
.nosubs{font-size:.8rem;color:var(--mut);margin-left:6px}
h2.films{margin-top:36px}
dl.films{margin:0}
dl.films dt{font-weight:600;margin-top:10px}
dl.films dd{margin:0;color:var(--mut)}
.border{color:var(--mut);margin-top:22px}
footer{margin-top:40px;color:var(--mut);font-size:.85rem}
footer a{color:inherit}
"""

JS = """
(function(){
  var cat='', upcoming=true, early=true;
  function nowStr(){  // Amsterdam time, "YYYY-MM-DD HH:MM"
    return new Date().toLocaleString('sv-SE',{timeZone:'Europe/Amsterdam'}).slice(0,16);
  }
  function apply(){
    var now=nowStr(), shown={};
    var today=new Date(Date.now()-4*3600e3).toLocaleDateString('sv-SE',{timeZone:'Europe/Amsterdam'});
    document.querySelectorAll('ul.shows li').forEach(function(li){
      var past=li.dataset.start<now;
      li.classList.toggle('past',past);
      li.hidden=(cat&&li.dataset.cats.split(' ').indexOf(cat)<0)||(upcoming&&past)||(early&&!li.dataset.early);
      if(!li.hidden) shown[li.dataset.film]=1;
    });
    document.querySelectorAll('section.day').forEach(function(s){
      s.classList.toggle('past',s.dataset.day<today);
      s.hidden=!s.querySelector('li:not([hidden])');
    });
    document.querySelectorAll('dl.films [data-film]').forEach(function(el){
      el.hidden=!shown[el.dataset.film];
    });
    var empty=document.getElementById('empty');
    empty.hidden=!!document.querySelector('ul.shows li:not([hidden])');
  }
  var btns=document.querySelectorAll('nav.filters button[data-cat]');
  btns.forEach(function(b){b.addEventListener('click',function(){
    btns.forEach(function(x){x.setAttribute('aria-pressed',x===b)});
    cat=b.dataset.cat; apply();
  })});
  var up=document.getElementById('upcoming');
  up.addEventListener('click',function(){
    upcoming=!upcoming; up.setAttribute('aria-pressed',upcoming); apply();
  });
  var ea=document.getElementById('early');
  if(ea) ea.addEventListener('click',function(){
    early=!early; ea.setAttribute('aria-pressed',early); apply();
  });
  apply();
  setInterval(apply,60000);
})();
"""


def esc(s):
    return html.escape(str(s), quote=True)


def page_html(w, weeks, current):
    h = []
    period = period_label(w["from"], w["to"])
    h.append(f"<h1>Film picks</h1><p class=sub>Amsterdam · {esc(period)} · "
             f"{len(w['films'])} films · classics, horror and sci-fi</p>")
    if w["note"]:
        h.append(f"<p class=note>{esc(w['note'])}</p>")
    # Weeks fetched before 23 Dec 2026 only hold the early-evening screenings: no toggle there.
    has_other = any(not sc["early"] for rows in w["days"].values() for sc, _ in rows)
    early_btn = "<button id=early class=toggle aria-pressed=true>Weekdays 18–20h only</button>" if has_other else ""
    h.append("<nav class=filters><button data-cat='' aria-pressed=true>All</button>"
             + "".join(f"<button data-cat='{c}' aria-pressed=false>{c}</button>" for c in CAT_ORDER)
             + "<span class=sep></span><button id=upcoming class=toggle aria-pressed=true>Upcoming only</button>" + early_btn
             + "</nav><p id=empty class=border hidden>Nothing left to show for this filter.</p>")
    for day, rows in w["days"].items():
        h.append(f"<section class=day data-day='{day}'><h2>{esc(day_label(day))}</h2><ul class=shows>")
        for sc, f in rows:
            title = esc(f["title"])
            if sc["tickets"]:
                title = f"<a href='{esc(sc['tickets'])}' rel=noopener>{title}</a>"
            tags = "".join(f"<span class='tag {esc(c)}'>{esc(c)}</span>" for c in f["categories"])
            nosubs = "<span class=nosubs>no subtitles</span>" if sc["no_subs"] else ""
            h.append(f"<li data-cats='{esc(' '.join(f['categories']))}' data-start='{sc['start']}' "
                     f"data-film='{esc(f['slug'])}'{' data-early=1' if sc['early'] else ''}><span class=t>{sc['time']}</span>"
                     f"<span><span class=title>{title}</span>{tags}<br>"
                     f"<span class=meta>{esc(credit(f).strip(' ()'))} · {esc(sc['venue'])}</span>{nosubs}</span></li>")
        h.append("</ul></section>")
    h.append("<h2 class=films>Films</h2><dl class=films>")
    for f in w["films"]:
        why = f" <em>({esc(f['why'])})</em>" if f.get("why") else ""
        attrs = f"data-film='{esc(f['slug'])}'"
        h.append(f"<dt {attrs}>{esc(f['title'])}{esc(credit(f))}</dt><dd {attrs}>{esc(f['description'])}{why}</dd>")
    h.append("</dl>")
    if w["borderline"]:
        h.append(f"<p class=border><strong>Borderline:</strong> {esc('; '.join(w['borderline']))}</p>")
    others = [x for x in weeks if x != current]
    links = " · ".join(f"<a href='{x}.html'>{esc(day_label(x))}</a>" for x in others[:12])
    h.append("<footer>" + (f"Earlier weeks: {links}<br>" if links else "")
             + "Updated every Tuesday. Titles link to tickets.</footer>")
    body = "\n".join(h)
    return (f"<!DOCTYPE html><html lang=en><head><meta charset=utf-8>"
            f"<meta name=viewport content='width=device-width,initial-scale=1'>"
            f"<title>Film picks {esc(period)}</title><style>{CSS}</style></head>"
            f"<body><main>{body}</main><script>{JS}</script></body></html>\n")


def build_site():
    files = sorted(glob.glob(os.path.join(ROOT, "picks", "*.json")), reverse=True)
    weeks = [os.path.basename(f)[:-5] for f in files]
    os.makedirs(os.path.join(ROOT, "docs"), exist_ok=True)
    open(os.path.join(ROOT, "docs", ".nojekyll"), "w").close()
    for i, f in enumerate(files):
        w = resolve(os.path.relpath(f, ROOT))
        page = page_html(w, weeks, weeks[i])
        with open(os.path.join(ROOT, "docs", f"{weeks[i]}.html"), "w", encoding="utf-8") as out:
            out.write(page)
        if i == 0:
            with open(os.path.join(ROOT, "docs", "index.html"), "w", encoding="utf-8") as out:
                out.write(page)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("picks", help="picks file, e.g. picks/2026-12-08.json")
    ap.add_argument("--email", help="write the email text to this file instead of stdout")
    a = ap.parse_args()
    w = resolve(os.path.relpath(os.path.abspath(a.picks), ROOT))
    build_site()
    text = email_text(w)
    if a.email:
        with open(a.email, "w", encoding="utf-8") as f:
            f.write(text)
        print(f"Built docs/ and wrote {a.email}: {period_label(w['from'], w['to'])}, {len(w['films'])} picks")
    else:
        sys.stdout.write(text)


if __name__ == "__main__":
    main()
