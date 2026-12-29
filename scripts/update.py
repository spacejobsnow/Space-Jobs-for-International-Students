#!/usr/bin/env python3
"""Rebuilds README.md, the field, level and state pages and data/jobs.json from the list SpaceJobs.Now publishes every night.

SpaceJobs.Now reads each space company's own careers site nightly and publishes this list as public files. This script
reads those files, joins them into one list and writes the tables. Standard library only.
Run: python3 scripts/update.py
"""
import datetime as dt
import json
import os
import urllib.request
import urllib.error

# ---- what this repository lists -------------------------------------------------------------------------------------
CONFIG = {
    "repo": "Space-Jobs-for-International-Students",
    "medium": "intl-list",
    "store": "non-us-pages",
    "min_rows": 200,
    "title": "Space Jobs and Internships for International Students (US, 2027)",
    "what_short": "whose posting states no US citizenship, export-control or clearance requirement",
    "site_list": "/space-jobs-non-us-citizens",
    "intro": lambda l: [
        "Most US space jobs are closed to anyone who is not a US citizen or permanent resident, because rockets and satellites fall under the US export rules (ITAR and EAR). This list keeps only the US roles whose posting states **no** citizenship, US person, export-control or clearance requirement, so international students and graduates on F-1, OPT, STEM OPT or another work status can see where they may apply.",
        "",
        f"Read each night from each company's own careers site by [SpaceJobs.Now]({l}), a free job board for the space industry. Always read the full posting before applying: a company can still ask for work authorization, and each role's page says what its posting states.",
    ],
    "links": lambda link: [
        "- Internships open to non-US citizens: the table below",
        f"- Companies whose postings offer visa sponsorship: [space companies that sponsor H-1B visas]({link('/space-companies-that-sponsor-h1b')})",
        "- All open US space internships (citizenship rules vary): [Summer2027-Space-Internships](https://github.com/spacejobsnow/Summer2027-Space-Internships)",
        "- Engineers and technicians with experience: [Aerospace and Defense Engineering Jobs, 2027](https://github.com/founden-bot/2027-Aerospace-Defense-Engineering-Jobs), by specialty, with pay and who may apply",
        "- New graduates: [New-Grad-Space-Jobs](https://github.com/spacejobsnow/New-Grad-Space-Jobs)",
        f"- Why most space jobs need US person status: [ITAR and security clearances explained]({link('/learn/itar-security-clearance-space-jobs')})",
        "- The same list as data: [data/jobs.json](data/jobs.json) (CC BY 4.0)",
    ],
    "nav": "[All roles](../README.md) · [By field](../README.md#by-field) · [By state](../README.md#by-state)",
    "field_title": lambda label: f"{label} space jobs open to international students (US)",
    "state_title": lambda name: f"Space jobs in {name} open to international students",
    "field_intro": lambda l: f"US roles whose posting states no citizenship, export-control or clearance requirement, read each night from each company's own careers site by [SpaceJobs.Now]({l}). Always read the full posting: each role's page says what it states.",
    "tag_pages": [],
    "tag_heading": "",
    "readme_tables": [
        ("Internships and co-ops open to non-US citizens", lambda j: "internships" in j["tags"]),
        ("Jobs open to non-US citizens", lambda j: "internships" not in j["tags"]),
    ],
    "extra_lists": [
        ("Postings that offer visa sponsorship", "visa-pages"),
    ],
}
# ---------------------------------------------------------------------------------------------------------------------

BLOB = "https://v4jmgkewgmoxqrya.public.blob.vercel-storage.com"
SITE = "https://spacejobs.now"
TAG = f"utm_source=github&utm_medium={CONFIG['medium']}"
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
REPO = CONFIG["repo"]
PAGES_BASE = f"https://spacejobsnow.github.io/{REPO}/"

FIELDS = [
    ("ground-software", "Software and IT"), ("gnc-flight-software", "Flight software and GNC"),
    ("mechanical-structures", "Mechanical, structures and thermal"), ("avionics-electrical", "Avionics and electrical"),
    ("rf-communications", "RF, communications and payloads"), ("propulsion", "Propulsion"),
    ("systems-test", "Systems, integration and test"), ("launch-mission-ops", "Launch and mission operations"),
    ("manufacturing", "Manufacturing"), ("quality-safety", "Quality and mission assurance"),
    ("science-imaging", "Science, imaging and Earth data"), ("business-programs", "Business and programs"),
    ("supply-chain-facilities", "Supply chain and facilities"),
]
STATES = {"AL": "Alabama", "AZ": "Arizona", "CA": "California", "CO": "Colorado", "DC": "Washington, DC", "FL": "Florida",
          "GA": "Georgia", "MA": "Massachusetts", "MD": "Maryland", "MS": "Mississippi", "NM": "New Mexico", "NY": "New York",
          "OH": "Ohio", "PA": "Pennsylvania", "TX": "Texas", "UT": "Utah", "VA": "Virginia", "WA": "Washington"}


def slug_of(code):
    return "district-of-columbia" if code == "DC" else STATES[code].lower().replace(" ", "-")


def get(store, name):
    # A facet with too few jobs for a page of its own has no file: a missing file is read as empty.
    req = urllib.request.Request(f"{BLOB}/{store}/{name}.json", headers={"User-Agent": "spacejobsnow-github-list"})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        if e.code == 404:
            print(f"no file for {store}/{name}: skipped")
            return {}
        raise


def read_list(store):
    """Every job of one published list, with the facets each file names it under."""
    index = get(store, "index")
    names = [f"kind-{k['kind']}" for k in index.get("kinds", []) if k.get("page", True)]
    names += [s["code"] for s in index.get("states", []) if s.get("page", True)]
    facet_names = [f["facet"] for f in index.get("facets", []) if f.get("page", True)]
    jobs = {}
    for name in names:
        for j in get(store, name).get("jobs") or []:
            if j.get("path") and j.get("title"):
                jobs.setdefault(j["path"], dict(j, tags=set()))
    for facet in facet_names:
        for j in get(store, f"facet-{facet}").get("jobs") or []:
            if j.get("path") and j.get("title"):
                jobs.setdefault(j["path"], dict(j, tags=set()))["tags"].add(facet)
    for j in index.get("other") or []:
        if j.get("path") and j.get("title"):
            jobs.setdefault(j["path"], dict(j, tags=set()))
    for j in jobs.values():
        j["tags"] |= set(j.get("facets") or [])
    return index, list(jobs.values())


def link(path):
    return f"{SITE}{path}{'&' if '?' in path else '?'}{TAG}"


def cell(text):
    return (text or "").replace("|", "/").replace("\n", " ").strip()


def in_us(job):
    return bool(job.get("states")) or bool(job.get("inUs")) or "United States" in (job.get("place") or "")


def posted(job):
    try:
        return dt.datetime.fromisoformat(job["postedAt"].replace("Z", "+00:00")).strftime("%b %-d")
    except Exception:
        return ""


def rows(jobs, extra=None):
    head = "| Company | Role | Location | Pay |" + (f" {extra[0]} |" if extra else "") + " Posted |"
    out = [head, "|---|---|---|---|" + ("---|" if extra else "") + "---|"]
    for j in jobs:
        out.append(f"| **{cell(j['company'])}** | [{cell(j['title'])}]({link(j['path'])}) | {cell(j.get('place'))} | {cell(j.get('pay'))} |"
                   + (f" {cell(extra[1](j))} |" if extra else "") + f" {posted(j)} |")
    return out


# GitHub shows the first 512,000 bytes of a README: a longer table is cut in the middle of a row.
SHOWN_BYTES = 500_000


def fill(tables, room):
    """The rows of each table that fit in the room, one more to each in turn, so a long table never crowds out a short one."""
    taken = [0] * len(tables)
    moving = True
    while moving:
        moving = False
        for i, own in enumerate(tables):
            if taken[i] < len(own) and len(own[taken[i]].encode()) + 1 <= room:
                room -= len(own[taken[i]].encode()) + 1
                taken[i] += 1
                moving = True
    return [own[:n] for own, n in zip(tables, taken)]


def page(path, title, description, lines):
    full = os.path.join(ROOT, path)
    os.makedirs(os.path.dirname(full), exist_ok=True)
    front = ["---", f"title: \"{title}\"", f"description: \"{description}\"", "---", ""]
    with open(full, "w") as f:
        f.write("\n".join(front + lines + [""]))


def most(jobs, n=5):
    companies = sorted({j["company"] for j in jobs}, key=lambda c: -sum(1 for j in jobs if j["company"] == c))
    return companies, ", ".join(companies[:n])


def main():
    index, jobs = read_list(CONFIG["store"])
    jobs = sorted(jobs, key=lambda j: (j.get("postedAt") or "", j["company"]), reverse=True)
    us = [j for j in jobs if in_us(j)]
    if len(us) < CONFIG["min_rows"]:
        raise SystemExit(f"only {len(us)} US roles read: keeping the last list")
    today = dt.datetime.now(dt.timezone.utc).strftime("%-d %b %Y")
    companies, top = most(us)
    nav = CONFIG["nav"]
    written = []

    by_field = {slug: [j for j in us if j.get("kind") == slug] for slug, _ in FIELDS}
    for slug, label in FIELDS:
        fj = by_field[slug]
        if not fj:
            continue
        cs, t = most(fj)
        title = CONFIG["field_title"](label)
        page(f"fields/{slug}.md", title, f"{len(fj):,} open {label.lower()} roles at US space companies ({t}), {CONFIG['what_short']}, updated daily.", [
            f"# {title}", "",
            f"**{len(fj):,} open at {len(cs)} companies, most at {t}. Updated {today}.**", "",
            CONFIG["field_intro"](link(CONFIG["site_list"] + "/" + slug)), "",
            nav, "",
        ] + rows(fj, CONFIG.get("extra")))
        written.append(f"fields/{slug}")

    by_state = {code: [j for j in us if code in (j.get("states") or [])] for code in STATES}
    for code, sj in by_state.items():
        if len(sj) < 5:
            continue
        cs, t = most(sj)
        title = CONFIG["state_title"](STATES[code])
        page(f"states/{slug_of(code)}.md", title, f"{len(sj):,} open space roles in {STATES[code]} ({t}), {CONFIG['what_short']}, updated daily.", [
            f"# {title}", "",
            f"**{len(sj):,} open at {len(cs)} companies, most at {t}. Updated {today}.**", "",
            CONFIG["field_intro"](link(CONFIG["site_list"] + "/" + slug_of(code))), "",
            nav, "",
        ] + rows(sj, CONFIG.get("extra")))
        written.append(f"states/{slug_of(code)}")

    for key, label, site_path, intro in CONFIG.get("tag_pages", []):
        tj = [j for j in us if key in j["tags"]]
        if not tj:
            continue
        cs, t = most(tj)
        title = CONFIG["tag_title"](label)
        page(f"levels/{key}.md", title, f"{len(tj):,} open {label} roles at US space companies ({t}), updated daily.", [
            f"# {title}", "",
            f"**{len(tj):,} open at {len(cs)} companies, most at {t}. Updated {today}.**", "",
            intro + f" The same list with pay and filters: [{label} space jobs on SpaceJobs.Now]({link(site_path)}).", "",
            nav, "",
        ] + rows(tj, CONFIG.get("extra")))
        written.append(f"levels/{key}")

    head = [f"# {CONFIG['title']}", ""] + CONFIG["intro"](link(CONFIG["site_list"])) + [
        "",
        f"**{len(us):,} open in the United States at {len(companies)} companies, most at {top}. Updated {today}.**",
        "",
        "A role is added when the company posts it and taken off when the company takes it down. Pay is shown only where the posting states it. Each role opens its page on SpaceJobs.Now with the full posting and how to apply.",
        "",
    ] + CONFIG["links"](link) + ["", "## By field", ""]
    head += [f"- [{label}](fields/{slug}.md) ({len(by_field[slug])})" for slug, label in FIELDS if by_field.get(slug)]
    if CONFIG.get("tag_pages"):
        head += ["", f"## {CONFIG['tag_heading']}", ""]
        head += [f"- [{label}](levels/{key}.md) ({sum(1 for j in us if key in j['tags'])})" for key, label, _, _ in CONFIG["tag_pages"] if any(key in j["tags"] for j in us)]
    head += ["", "## By state", ""]
    head.append(", ".join(f"[{STATES[c]}](states/{slug_of(c)}.md) ({len(v)})" for c, v in sorted(by_state.items(), key=lambda x: -len(x[1])) if len(v) >= 5))
    tables = [(name, [j for j in us if picker(j)], CONFIG.get("extra")) for name, picker in CONFIG["readme_tables"]]
    for name, store in CONFIG.get("extra_lists", []):
        _, ej = read_list(store)
        tables.append((name, [j for j in sorted(ej, key=lambda j: j.get("postedAt") or "", reverse=True) if in_us(j)], None))
    tables = [t for t in tables if t[1]]
    shown = fill([rows(tj, extra)[2:] for _, tj, extra in tables], SHOWN_BYTES - sum(len(line.encode()) + 1 for line in head) - 200 * len(tables) - 500)
    for (name, tj, extra), own in zip(tables, shown):
        many = f"({len(tj):,})" if len(own) == len(tj) else f"(newest {len(own):,} of {len(tj):,})"
        head += ["", f"## {name} {many}", ""] + rows([], extra) + own
    foot = ["", "## Missing a company?", "", "Open an issue with the company's careers page and we look at adding it to the nightly read.", "",
            "The list is free to reuse with credit to SpaceJobs.Now (CC BY 4.0).", ""]
    with open(os.path.join(ROOT, "README.md"), "w") as f:
        f.write("\n".join(head + foot))

    os.makedirs(os.path.join(ROOT, "data"), exist_ok=True)
    data = [{"company": j["company"], "title": j["title"], "location": j.get("place"), "states": j.get("states") or [], "pay": j.get("pay"),
             "field": j.get("kind"), "tags": sorted(j["tags"]), "posted": (j.get("postedAt") or "")[:10], "url": link(j["path"])} for j in us]
    with open(os.path.join(ROOT, "data", "jobs.json"), "w") as f:
        json.dump({"source": "SpaceJobs.Now (https://spacejobs.now)", "license": "CC BY 4.0", "updated": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d"), "jobs": data}, f, indent=1)
    with open(os.path.join(ROOT, "data", "pages.txt"), "w") as f:
        f.write("\n".join([PAGES_BASE] + [PAGES_BASE + w for w in written]) + "\n")
    print(f"{len(us)} US roles, {len(companies)} companies, {len(written)} pages")


if __name__ == "__main__":
    main()
