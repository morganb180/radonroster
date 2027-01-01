"""Editorial layout for Radon Roster city and county directory pages."""
import html, json, os, re
from html.parser import HTMLParser

LOCAL_DATE = "2027-01-01"
DISCLOSURE = "https://www.pacodeandbulletin.gov/secure/pacode/data/049/chapter35/s35.335a.html"


class _Collect(HTMLParser):
    def __init__(self):
        super().__init__()
        self.ids = []
        self.links = []
        self.current = None

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if a.get("id"):
            self.ids.append(a["id"])
        if tag == "a" and a.get("href"):
            self.current = [a["href"], ""]

    def handle_data(self, data):
        if self.current is not None:
            self.current[1] += data

    def handle_endtag(self, tag):
        if tag == "a" and self.current is not None:
            self.links.append(tuple(self.current))
            self.current = None


def collect(s):
    p = _Collect()
    p.feed(s)
    return p


def firms_local(b, c):
    return b.dedupe([f["id"] for f in b.firms_based_in(c["name"], c.get("county_slug"))])


def render(b, kind, slug):
    e = b.e
    SITE = "https://radonroster.com"
    c = (b.CITIES if kind == "city" else b.COUNTIES)[slug]
    path = b.P("pa", kind, slug, "index.html")
    mdpath = b.P("pa", kind, slug + ".md")
    county_slug = c["county_slug"] if kind == "city" else slug
    county = b.COUNTIES.get(county_slug, {})
    name = c["name"] if kind == "city" else c["name"] + " County"
    full = name + ", PA"
    title_place = full if kind == "city" else name

    H, M = [], []

    def absolute(u):
        return SITE + u if u.startswith("/") else u

    def link(label, u):
        return f'<a href="{e(u)}">{e(label)}</a>', f'[{label}]({absolute(u)})'

    def para(parts, cls=""):
        """Parts are plain strings or (label, url) tuples."""
        if isinstance(parts, str):
            parts = [parts]
        hs, ms = [], []
        for p in parts:
            if isinstance(p, tuple):
                x, y = link(*p)
            else:
                x, y = e(p), p
            hs.append(x)
            ms.append(y)
        H.append(f'<p{f" class=\"{cls}\"" if cls else ""}>' + "".join(hs) + "</p>")
        M.append("".join(ms))

    def heading(text, ident=None, level=2):
        H.append(f'<h{level}{f" id=\"{e(ident)}\"" if ident else ""}>{e(text)}</h{level}>')
        M.append("#" * level + " " + text)

    def linklist(items):
        items = list(items)
        if not items:
            return
        H.append('<ul class="rl-links">' + "".join(
            f'<li>{link(label, u)[0]}</li>' for label, u in items) + "</ul>")
        M.append("\n".join("- " + link(label, u)[1] for label, u in items))

    if kind == "city":
        crumbs = [("Pennsylvania", "/"), (c["county"] + " County", f"/pa/county/{county_slug}/")]
        firms = b.sort_firms(b.dedupe(c["firms"]))
    else:
        crumbs = [("Pennsylvania", "/"), ("Counties", "/pa/counties/")]
        firms = b.sort_firms(b.dedupe(c.get("firms", [])))
    n = len(firms)
    fixers = [f for f in firms if "mitigation" in f["services"]]
    nearby = []
    if county_slug and len(fixers) < 3:
        seen = {f["id"] for f in firms}
        for nb in county.get("neighbors", []):
            for f in b.dedupe(b.COUNTIES.get(nb, {}).get("firms", [])):
                if (n == 0 or "mitigation" in f["services"]) and f["id"] not in seen:
                    nearby.append(f)
                    seen.add(f["id"])
        nearby = b.sort_firms(nearby)[:6]

    H.append('<nav class="g-crumb" aria-label="Breadcrumb">' + '<span aria-hidden="true"> / </span>'.join(
        [link(l, u)[0] for l, u in crumbs] + [f'<span aria-current="page">{e(c["name"])}</span>']) + "</nav>")
    M.append(" / ".join([link(l, u)[1] for l, u in crumbs] + [c["name"]]))
    heading(f"Radon testing in {full}" if kind == "city" else f"Radon testing in {name}, PA", level=1)

    if kind == "city":
        local = [f for f in firms if (f.get("city") or "").lower() == c["name"].lower()]
    else:
        local = firms

    if kind == "city":
        local = [f for f in firms_local(b, c)]
        prefix = "" if c["name"] == c["county"] else f"{name} is in {c['county']} County. "
        if not local:
            lede = prefix + f"This directory has no firm based in {name}."
            if n:
                lede += " The PA DEP-certified firms listed below are based elsewhere in the county or nearby."
        else:
            count = f"{len(local)} PA DEP-certified radon {'firm is' if len(local) == 1 else 'firms are'} based in {name}"
            lede = prefix + count + "."
            if n > len(local):
                lede += " The directory below also includes nearby firms."
    elif n:
        lede = (f"{n} PA DEP-certified radon {'firm lists' if n == 1 else 'firms list'} a business address in {name}"
                + (f"; {len(fixers)} {'offers' if len(fixers) == 1 else 'offer'} mitigation." if fixers else "; none offers mitigation."))
    else:
        lede = f"No PA DEP-certified radon firm in this directory lists a business address in {full}. The firms below are based in neighboring counties."
    para(lede, "g-lede")
    H.append(f'<p class="g-date">Updated <time datetime="{LOCAL_DATE}">Jan 1, 2027</time></p>')
    M.append("Updated Jan 1, 2027")

    old = collect(b.local_copy(kind, slug))
    fm = re.search(r"First floor: <strong>(.*?)</strong>|<p class=\"muted\">(First floor:.*?)</p>", b.local_copy(kind, slug), re.S)

    # Data: one table, with each measured value shown once.
    first_html = re.search(r'<p class="muted">(First floor:.*?)</p>', b.local_copy(kind, slug), re.S)
    first = html.unescape(b.strip_tags(first_html.group(1))) if first_html else ""
    ff = re.fullmatch(r"First floor: ([\d.]+)% of ([\d,]+) tests ≥ 4 pCi/L, median ([\d.\-]+)", first)
    assert ff, (kind, slug, first)

    H.append('<section id="radon-data">')
    heading(f"Radon test results in {name}")
    rows = [
        ("Basement", f'{c["tests"]:,}', f'{c["pct"]:.0f}%', str(c["median"])),
        ("First floor", ff.group(2), ff.group(1) + "%", ff.group(3)),
    ]
    H.append('<table class="g-data rl-data"><thead><tr><th>Level</th><th class="r">Tests</th>'
             '<th class="r">≥ 4 pCi/L</th><th class="r">Median pCi/L</th></tr></thead><tbody>'
             + "".join(f'<tr><th scope="row">{e(r[0])}</th>' + "".join(f'<td class="r">{e(v)}</td>' for v in r[1:]) + "</tr>" for r in rows)
             + "</tbody></table>")
    M.append("| Level | Tests | ≥ 4 pCi/L | Median pCi/L |\n| --- | ---: | ---: | ---: |\n"
             + "\n".join("| " + " | ".join(r) + " |" for r in rows))
    caption = [("PA DEP Radon Test Results", b.DEP_TESTS),
               ", calculated Oct 11, 2026. Counts are tests, including repeat and post-mitigation tests, not homes."]
    if kind == "city" and "City figures come from" in b.local_copy(kind, slug):
        caption.append(" City figures use the municipality or mailing-address name.")
    para(caption, "g-cap")
    if kind == "city" and county.get("pct") is not None and c["name"] != "Philadelphia":
        para(f'Across {c["county"]} County, {county["pct"]:.0f}% of basement tests were at or above EPA\'s action level; statewide, the share was 37%.')
    elif kind == "county":
        para(f'By the share of basement tests at or above EPA\'s action level, {name} ranks #{c["rank"]} of 67 Pennsylvania counties. Statewide, 37% of basement tests were high.')
    else:
        para("Statewide, 37% of basement tests were at or above EPA's action level.")
    para(["Only a test tells you your own home's level. ", ("EPA", b.EPA_ACTION),
          " recommends fixing a home at 4 pCi/L or higher and considering a fix between 2 and 4 pCi/L."])
    county_for_map = county_slug if county_slug in b.COUNTIES else None
    if county_for_map:
        H.append('<details class="rl-map"><summary>See ' + e(b.COUNTIES[county_for_map]["name"])
                 + ' County on the Pennsylvania map</summary>' 
                 + b.pa_map("mini", on=county_for_map, near=county.get("neighbors", []),
                            label=f"Map of Pennsylvania with {b.COUNTIES[county_for_map]['name']} County highlighted")
                 + '<p class="key"><span><i style="background:var(--acc)"></i>' + e(b.COUNTIES[county_for_map]["name"])
                 + ' County</span><span>Other counties are shaded by their share of high tests; darker colors indicate a higher share</span></p></details>')
    H.append("</section>")

    def firm_key(f):
        return f"/pa/firms/{f['slug']}/"

    shown = set()

    def firm_list(fs, ident=None):
        out, md = [], []
        for f in fs:
            shown.add(firm_key(f))
            if f.get("hide_street") and f.get("service_area"):
                loc = f["service_area"]
            else:
                loc = f["city"] + (f", {f['state']}" if f.get("state") and f["state"] != "PA" else "")
                if f.get("county") and f["county_slug"] != county_slug:
                    loc += f' · {f["county"]} County'
            services = [b.SVC[s][0] if s != "lab" else "Lab kits" for s in ("mitigation", "testing", "lab") if s in f["services"]]
            meta = []
            if f.get("rating"):
                nr = f["reviews"]
                meta.append(f'{f["rating"]:.1f}/5 from {nr:,} Google {"review" if nr == 1 else "reviews"}'
                            + (" · Top rated" if b.top_rated(f) else ""))
            first_id = f["ids"][0].split("#")[-1] if f["ids"] else ""
            srcs = b.dep_sources(f)
            dep_h = e(f"DEP #{first_id}")
            dep_m = f"DEP #{first_id}"
            meta_h = " · ".join(([e(" · ".join(meta))] if meta else []) + [dep_h])
            meta_m = " · ".join(([ " · ".join(meta)] if meta else []) + [dep_m])
            desc = " · ".join([x for x in services if x] + [loc])
            out.append(
                f'<article class="rl-firm" data-svc="{b.svc_code(f)}" data-score="{b.score(f):.4f}" '
                f'data-r="{f.get("rating") or 0}" data-n="{f.get("reviews") or 0}" data-top="{1 if b.top_rated(f) else 0}" '
                f'data-name="{e(f["name"].lower())}" data-town="{e(f["city"].lower())}">'
                f'<h3><a href="{e(firm_key(f))}" data-fid="{e(f["id"])}" data-ct="card">{e(f["name"])}</a></h3>'
                f'<p>{e(desc)}</p><p class="rl-meta">{meta_h}</p></article>')
            md.append(f"- [{f['name']}]({SITE}{firm_key(f)}): {desc} · {meta_m}")
        H.append(f'<div class="rl-firms{" cards" if False else ""}"{f" id=\"{ident}\"" if ident else ""}>' + "".join(out) + "</div>")
        M.append("\n".join(md))

    heading(f"Certified radon firms for {name}")
    if n:
        chips = []
        for key, label, cnt in [
            ("all", "All", n),
            ("m", "Mitigation", len(fixers)),
            ("t", "Testing", sum("testing" in f["services"] for f in firms)),
            ("l", "Lab kits", sum("lab" in f["services"] for f in firms)),
            ("r", "Top rated", sum(bool(b.top_rated(f)) for f in firms)),
        ]:
            if cnt or key == "all":
                chips.append(f'<button class="chip" type="button" data-f="{key}" aria-pressed="{"true" if key == "all" else "false"}">{label} <small class="num">{cnt}</small></button>')
        H.append('<div class="toolbar"><div class="wrap" role="group" aria-label="Filter firms">' + "".join(chips)
                 + '<label class="rl-sort"><span>Sort</span><select id="sort">'
                 + f'<option value="score"{" selected" if b.DEFAULT_SORT == "rating" else ""}>Top rated</option>'
                 + '<option value="n">Most reviews</option>'
                 + f'<option value="town"{" selected" if b.DEFAULT_SORT == "town" else ""}>Town</option>'
                 + '<option value="name">Name A–Z</option></select></label></div></div>')
        H.append(f'<p class="count" id="count" aria-live="polite">{n} pro{"s" if n != 1 else ""} <span>· sorted by Google rating</span></p>')
        firm_list(firms, "list")
        H.append('<p class="empty" id="none" hidden>No firms match that filter. <button class="chip" type="button" data-f="all">Show all</button></p>')
    if nearby:
        heading("Certified firms in nearby counties" if n == 0 else "Mitigation firms in nearby counties", level=3)
        firm_list(nearby)

    # Preserve links to additional firms previously listed further down the page.
    extras = []
    for u, label in old.links:
        if u.startswith("/pa/firms/") and u not in shown:
            shown.add(u)
            matched = next((f for f in b.FIRMS.values() if firm_key(f) == u), None)
            extras.append((matched["name"] if matched else label.strip(), u))
    if extras:
        heading("More firms in neighboring counties", level=3)
        by_url = {firm_key(f): f for f in b.FIRMS.values()}
        firm_list([by_url[u] for _, u in extras])

    if n or nearby:
        para(f"Firm locations and certifications are from PA DEP lists dated {b.LIST_DATE}. Google ratings are as of {b.RATING_DATE}; Top rated means 4.5 stars or more from at least 20 reviews. Firms cannot pay to rank higher. Ask whether a firm serves your address.")

    heading("Before you hire", "hiring")
    para(["Check the firm in the ", ("PA DEP Radon Services Directory", b.DEP_DIR),
          " and ask to see its current DEP certification (", ("25 Pa. Code Chapter 240", b.CH240),
          "), or call the PA Radon Hotline at ", b.HOTLINE, "."])
    para(["According to PA DEP, most radon mitigation systems in Pennsylvania cost $800–$1,200; see ",
          ("what affects the cost", "/radon-mitigation-cost/"),
          ". Get at least two written quotes, and retest the home after installation."])
    if kind == "county":
        para(["If you are selling, Pennsylvania's ", ("seller disclosure form", "/pa/real-estate-radon-disclosure/"),
              " asks about known radon and past tests (", ("49 Pa. Code § 35.335a", DISCLOSURE), ")."])

    quote = f"/quotes/?county={county_slug}"
    H.append(f'<aside class="g-cta" aria-label="Get quotes" id="quote-form"><div><b>Get quotes for {e(name)}</b>'
             '<p>We connect you with up to 3 nearby certified firms. They contact you directly.</p></div>'
             f'<a class="btn" data-ga-loc="guide_cta" href="{e(quote)}">Get free quotes</a></aside>')
    M.append(f"**Get quotes for {name}**\n\nWe connect you with up to 3 nearby certified firms. They contact you directly.\n\n[Get free quotes]({SITE}{quote})")

    places = {}
    if kind == "city":
        places[f"/pa/county/{county_slug}/"] = c["county"] + " County"
        for k, v in b.CITIES.items():
            if v["county_slug"] == county_slug and k != slug:
                places[f"/pa/city/{k}/"] = v["name"]
    else:
        for k in c.get("cities", []):
            if k in b.CITIES:
                places[f"/pa/city/{k}/"] = b.CITIES[k]["name"]
        for k in c.get("neighbors", []):
            if k in b.COUNTIES:
                places[f"/pa/county/{k}/"] = b.COUNTIES[k]["name"] + " County"
    city_guides = {}
    for u, label in old.links:
        m = re.fullmatch(r"/pa/(city|county)/([^/]+)/(radon-guide/)?", u)
        if not m:
            continue
        typ, k, guide = m.groups()
        data = b.CITIES if typ == "city" else b.COUNTIES
        if k not in data:
            continue
        label2 = data[k]["name"] + (" County" if typ == "county" else "")
        if guide:
            if not (kind == "city" and k == slug):
                city_guides[u] = label2
        elif u != f"/pa/{kind}/{slug}/" and u not in places:
            places[u] = label2

    if places:
        heading("Nearby areas")
        linklist((label, u) for u, label in places.items())
    if kind == "county" and city_guides:
        heading("Local hiring guides", level=3)
        linklist((f"Hiring a radon firm in {label}", u) for u, label in city_guides.items())

    heading("Related guides", "guides")
    rel = []
    if kind == "city" and c.get("guide"):
        rel.append((f"How to hire a radon firm in {name}", c["guide"]))
    else:
        rel.append(("Testing versus mitigation", "/testing-vs-mitigation/"))
    rel += [
        ("How to test your home for radon", "/radon-testing-pennsylvania/"),
        ("Free radon test kits in Pennsylvania", "/free-radon-test-kit-pennsylvania/"),
    ]
    H.append('<ul class="g-rel">' + "".join(f"<li>{link(l,u)[0]}</li>" for l, u in rel) + "</ul>")
    M.append("\n".join("- " + link(l, u)[1] for l, u in rel))

    body = "\n".join(H)
    present = set(collect(body).ids)
    # Keep old section anchors usable for bookmarks and external links.
    legacy = '<section id="radon-testing-in-city">' if kind == "city" and slug in b.CITY_QUERY_PAGES else ""
    missing = [i for i in dict.fromkeys(old.ids + (["direct-answer"] + (["radon-testing-in-city"] if legacy else []))) if i not in present]
    anchors = "".join(f'<span id="{e(i)}" class="rl-anchor"></span>' for i in missing)
    body = body.replace('<section id="radon-data">', '<section id="radon-data">' + anchors, 1)

    h = b.head(path)
    h = b._drop_ld(h, lambda d: d.get("@type") == "FAQPage")

    # Search titles distinguish the directory from the separate hiring guides.
    if kind == "city":
        title = f"Radon Testing in {name}, PA: Results & Certified Firms"
    else:
        title = f"Radon Testing in {name}, PA: Results & Certified Firms"
    desc = (f"{c['pct']:.0f}% of {c['tests']:,} basement radon tests in {full} were at or above 4 pCi/L. "
            "Compare local test results and PA DEP-certified testing and mitigation firms.")
    h = b.set_head_text(h, title, desc)

    # Align the directory's structured list with the firms actually shown.
    items = firms + nearby
    for _, u in extras:
        matched = next((f for f in b.FIRMS.values() if firm_key(f) == u), None)
        if matched:
            items.append(matched)

    def fix_ld(m):
        o = json.loads(m.group(1))
        if isinstance(o, dict) and o.get("@type") == "ItemList":
            previous = {}
            for entry in o.get("itemListElement", []):
                item = entry.get("item", {}) if isinstance(entry, dict) else {}
                if isinstance(item, dict):
                    previous[item.get("url") or item.get("name")] = item
            elements = []
            for i, f in enumerate(items, 1):
                u = SITE + firm_key(f)
                item = previous.get(u) or previous.get(f["name"]) or {"@type": "LocalBusiness", "name": f["name"]}
                item = dict(item)
                item["name"] = f["name"]
                item["url"] = u
                if f.get("hide_street") and isinstance(item.get("address"), dict):
                    item["address"] = {k: v for k, v in item["address"].items() if k != "streetAddress"}
                elements.append({"@type": "ListItem", "position": i, "item": item})
            o["name"] = f"PA DEP-certified radon firms for {full}"
            o["numberOfItems"] = len(elements)
            o["itemListElement"] = elements
            return '<script type="application/ld+json">' + json.dumps(o, ensure_ascii=False).replace('</', '<' + chr(92) + '/') + '</script>'
        return m.group(0)

    h = re.sub(r'<script type="application/ld[+]json">(.*?)</script>', fix_ld, h, flags=re.S)
    h = re.sub(r'("dateModified":\s*")[0-9-]+(")', r"\g<1>" + LOCAL_DATE + r"\g<2>", h)
    h = re.sub(r'<link rel="stylesheet" href="/assets/(?:guide|local-directory)\.css(?:\?v=[0-9]+)?">', "", h)
    h = h.replace("</head>", '<link rel="stylesheet" href="/assets/guide.css"><link rel="stylesheet" href="/assets/local-directory.css?v=20270101"></head>', 1)
    out = h + "<body>" + b.header("/pa/counties/") + '<main id="main"><article class="guide rl">' + body + "</article></main>" + b.footer() + "</body></html>"
    b.write(path, out)

    oldmd = b.read(mdpath)
    front = re.match(r"---\n.*?\n---\n", oldmd, re.S).group(0)
    front = re.sub(r"(?m)^title: .*$", lambda m: "title: " + json.dumps(title, ensure_ascii=False), front)
    front = re.sub(r"(?m)^description: .*$", lambda m: "description: " + json.dumps(desc, ensure_ascii=False), front)
    b.write(mdpath, front + "\n" + "\n\n".join(M) + "\n")


def finish(b):
    path = b.P("sitemap.xml")
    s = b.read(path)
    dates = {}
    # Preserve later manual updates to guide and firm sitemap dates.
    for u, d in re.findall(r"<url><loc>(.*?)</loc><lastmod>(.*?)</lastmod></url>", b._LOCAL_SITEMAP_BEFORE):
        dates[u] = d
    for kind, data in (("city", b.CITIES), ("county", b.COUNTIES)):
        for slug in data:
            url = f"https://radonroster.com/pa/{kind}/{slug}/"
            if f"<loc>{url}</loc>" in s:
                dates[url] = LOCAL_DATE

    def repl(m):
        u, d = m.group(1), m.group(2)
        return f"<url><loc>{u}</loc><lastmod>{max(d, dates.get(u, d))}</lastmod></url>"

    s = re.sub(r"<url><loc>(.*?)</loc><lastmod>(.*?)</lastmod></url>", repl, s)
    b.write(path, s)
