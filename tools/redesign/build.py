"""Radon Roster v2 templates. Rewrites the directory pages in place from tools/redesign/data.json.

  python3 tools/redesign/extract.py   # once, before the first build (reads the current pages)
  python3 tools/redesign/build.py     # home, quotes, 67 counties, 40 cities, 413 firms, + new shell on every other page

Each page keeps its own <head> (title, description, canonical, OG, JSON-LD) so URLs and SEO stay put;
only the stylesheet and scripts are swapped and the <body> is re-rendered.
"""
import glob, hashlib, html, json, os, re

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
P = lambda *a: os.path.join(ROOT, *a)
D = json.load(open(P("tools", "redesign", "data.json")))
FIRMS, COUNTIES, CITIES = D["firms"], D["counties"], D["cities"]
for _f in FIRMS.values():  # roman-numeral suffixes in upper case ("Schmidt Iii" -> "Schmidt III")
    _f["name"] = re.sub(r"\b(Ii|Iii|Iv)\b", lambda m: m.group(1).upper(), _f["name"])

CLAIMS_PATH = P("tools", "redesign", "claims.json")
CLAIMS = json.load(open(CLAIMS_PATH)) if os.path.exists(CLAIMS_PATH) else {}


def apply_claims():
    """Overlay approved listing claims. DEP source fields in data.json stay unchanged."""
    for fid, claim in CLAIMS.items():
        f = FIRMS.get(fid)
        if not f:
            continue
        f["claim"] = claim
        f["dep_display_name"] = f["name"]
        if claim.get("dba"):
            f["name"] = claim["dba"]
        f["hide_street"] = bool(claim.get("hide_street_address"))
        f["service_area"] = claim.get("service_area") or ""
        f["website"] = claim.get("website") or ""
        f["phone"] = claim.get("phone") or ""
        f["email"] = claim.get("email") or ""


apply_claims()

DEFAULT_SORT = "rating"   # "rating" (Google rating, weighted by review count) or "town" (the old location-and-name order)
LIST_DATE = "Oct 1, 2026"  # date on the PA DEP lists
RATING_DATE = "Dec 25, 2026"
HOTLINE = "800-237-2366"
DEP_DIR = "https://www.pa.gov/agencies/dep/programs-and-services/radiation-protection/radon-division/radon-services-directory"
FUNNEL = "/quotes/"


def e(x):
    return html.escape(str(x if x is not None else ""), quote=True)


def read(p):
    with open(p, encoding="utf-8") as f:
        return f.read()


def write(p, s):
    with open(p, "w", encoding="utf-8") as f:
        f.write(s)


# ---------------------------------------------------------------- icons
def ic(name, size=20):
    paths = {
        "check": '<path d="M5 12.5l4.2 4.2L19 7" />',
        "shield": '<path d="M12 3l7 3v5.5c0 4.3-2.9 8.1-7 9.5-4.1-1.4-7-5.2-7-9.5V6z"/><path d="M8.8 12l2.2 2.2 4.3-4.4"/>',
        "test": '<rect x="6" y="3" width="12" height="18" rx="3"/><path d="M9 7h6M9 17h6"/><circle cx="12" cy="12" r="2.2"/>',
        "fix": '<path d="M4 20V10l8-6 8 6v10"/><path d="M15 20V8.5"/><path d="M15 6V3h2v4.2"/><path d="M9 20v-5h3"/>',
        "kit": '<path d="M3 8l9-5 9 5v8l-9 5-9-5z"/><path d="M3 8l9 5 9-5M12 13v8"/>',
        "result": '<path d="M4 18a8 8 0 1116 0"/><path d="M12 18l4-6"/><circle cx="12" cy="18" r="1.4"/>',
        "unsure": '<circle cx="12" cy="12" r="9"/><path d="M9.6 9.3a2.5 2.5 0 114 2c-.9.6-1.6 1.1-1.6 2.2"/><circle cx="12" cy="17" r=".6"/>',
        "search": '<circle cx="11" cy="11" r="6.5"/><path d="M16 16l4.5 4.5"/>',
        "nopay": '<circle cx="12" cy="12" r="9"/><path d="M5.6 5.6l12.8 12.8"/><path d="M14.5 9.2c-.5-.8-1.4-1.2-2.5-1.2-1.6 0-2.6.8-2.6 2 0 2.6 5.3 1.4 5.3 4 0 1.2-1.1 2-2.7 2-1.2 0-2.2-.5-2.7-1.4M12 6.5V8m0 8v1.5"/>',
        "free": '<path d="M4 12h16M12 4v16" transform="rotate(45 12 12)"/><rect x="3" y="3" width="18" height="18" rx="5"/>',
        "pin": '<path d="M12 21s7-6.2 7-11.5A7 7 0 005 9.5C5 14.8 12 21 12 21z"/><circle cx="12" cy="9.5" r="2.5"/>',
        "ext": '<path d="M14 5h5v5M19 5l-8 8M18 14v5H5V6h5"/>',
        "arrow": '<path d="M5 12h14M13 6l6 6-6 6"/>',
        "user": '<circle cx="12" cy="8" r="4"/><path d="M4 21c1.5-4 4.5-6 8-6s6.5 2 8 6"/>',
        "chat": '<path d="M4 5h16v11H9l-5 4z"/>',
        "clock": '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
    }
    return (f'<svg width="{size}" height="{size}" viewBox="0 0 24 24" fill="none" stroke="currentColor" '
            f'stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">{paths[name]}</svg>')


STAR = '<svg viewBox="0 0 24 24" aria-hidden="true"><path fill="currentColor" d="M12 2.5l2.9 6.1 6.6.8-4.9 4.6 1.3 6.6L12 17.3l-5.9 3.3 1.3-6.6L2.5 9.4l6.6-.8z"/></svg>'


def rating(f, long=False):
    if not f.get("rating"):
        return '<span class="rating"><span class="n">No reviews yet</span></span>'
    n = f["reviews"]
    lab = f"{n:,} review{'s' if n != 1 else ''}" if long else f"({n:,})"
    return (f'<span class="rating" aria-label="Rated {f["rating"]} out of 5 from {n:,} Google reviews">{STAR}'
            f'{f["rating"]:.1f} <span class="n">{lab}</span></span>')


def initials(name):
    w = [x for x in re.split(r"[\s\-]+", re.sub(r"[^A-Za-z0-9 \-]", "", name)) if x and x.lower() not in ("a", "the", "of", "and")]
    return ((w[0][0] + (w[1][0] if len(w) > 1 else "")) if w else "?").upper()


def tone(name):
    return "c" + str(int(hashlib.md5(name.encode()).hexdigest(), 16) % 6)


def score(f):
    r, n = f.get("rating"), f.get("reviews") or 0
    return (r * n + 4.3 * 5) / (n + 5) if r else 0


SVC = {"mitigation": ("Mitigation", "fix"), "testing": ("Testing", ""), "lab": ("Lab kits", "")}


def tags(f):
    return "".join(f'<span class="tag {SVC[s][1]}">{SVC[s][0]}</span>' for s in ("mitigation", "testing", "lab") if s in f["services"])


def svc_code(f):
    return "".join({"mitigation": "m", "testing": "t", "lab": "l"}[s] for s in f["services"])


def top_rated(f):
    return (f.get("rating") or 0) >= 4.5 and (f.get("reviews") or 0) >= 20


def radon_quote(f):
    """A review snippet only when it is about radon work; general home-inspection reviews don't help here."""
    for q in f.get("quotes", []):
        if re.search(r"radon|mitigat", q["text"], re.I):
            t = q["text"]
            t = t if len(t) <= 130 else t[:128].rsplit(" ", 1)[0] + "…"
            return t, q["who"].split()[0]
    return None


def person_initials(n):
    return initials(person_name(n))


AGO = re.compile(r"(a|an|\d+) (minute|hour|day|week|month|year)s? ago")
AGO_DAYS = {"minute": 0, "hour": 0, "day": 1, "week": 7, "month": 30, "year": 365}


def latest_review(f):
    """Newest of the Google reviews we hold, as (days, text). None when there are none."""
    best = None
    for q in f.get("quotes", []):
        m = AGO.search(q.get("ago", ""))
        if not m:
            continue
        n = 1 if m.group(1) in ("a", "an") else int(m.group(1))
        days = n * AGO_DAYS[m.group(2)]
        if best is None or days < best[0]:
            best = (days, q["ago"])
    return best


def kind(f):
    """What sort of business this is, from its name only. Blank when the name doesn't say."""
    n = f["name"] if f.get("claim") else (f.get("legal_name") or f["name"])
    if re.search(r"radon|mitigat", n, re.I):
        return "Radon company"
    if re.search(r"inspect", n, re.I):
        return "Home inspection company"
    return ""


def what_they_do(f):
    sv = set(f["services"])
    if {"mitigation", "testing"} <= sv:
        return "fix", "Tests, installs and retests"
    if "mitigation" in sv:
        return "fix", "Installs radon systems"
    if "lab" in sv:
        return "kit", "Certified radon lab"
    return "test", "Testing only, no system to sell you"


def public_place(f):
    """City for ordinary listings; claimed service area when the street address is hidden."""
    if f.get("hide_street") and f.get("service_area"):
        return f["service_area"]
    return f["city"] + (", " + f["state"] if f.get("state") else "")


def firm_card(f, here_county=None, vertical=False):
    if f.get("hide_street") and f.get("service_area"):
        loc = f["service_area"]
    else:
        loc = f["city"] + (f", {f['state']}" if f.get("state") and f["state"] != "PA" else "")
        if f.get("county") and f["county_slug"] != here_county:
            nb = COUNTIES.get(here_county or "", {}).get("neighbors", [])
            loc += f" · {f['county']} County" + (" (next door)" if f["county_slug"] in nb else "")
    k = kind(f)
    if k:
        loc = f"{k} · {loc}"
    first_id = (f["ids"][0].split("#")[-1]) if f["ids"] else ""
    tr = top_rated(f)
    if f.get("rating"):
        pct = f["rating"] / 5 * 100
        score_html = (f'<div class="score{" hi" if tr else ""}"><b class="num">{f["rating"]:.1f}</b>'
                      f'<span class="st" style="--p:{pct:.0f}%" aria-hidden="true">★★★★★</span>'
                      f'<small class="num">{f["reviews"]:,} review{"s" if f["reviews"] != 1 else ""}</small></div>')
    else:
        score_html = '<div class="score none"><small>No reviews yet</small></div>'
    q = radon_quote(f)
    quote_html = f'<blockquote>“{e(q[0])}”<cite>{e(q[1])}, on Google</cite></blockquote>' if q else ""
    ppl = f.get("people") or []
    faces = "".join(f'<i class="{tone(n)}">{e(person_initials(n))}</i>' for n, _ in ppl[:3])
    if len(ppl) > 3:
        faces += f"<em>+{len(ppl) - 3}</em>"
    srcs = dep_sources(f)
    dep_tag = (f'<a class="mono dep" href="{e(srcs[0][0])}" rel="noopener" title="Source: PA {e(srcs[0][1])}, dated {LIST_DATE}">DEP #{e(first_id)}</a>'
               if srcs else f'<span class="mono dep">DEP #{e(first_id)}</span>')
    icn, does = what_they_do(f)
    facts = [f'<li>{ic(icn, 16)}{does}</li>']
    if ppl:
        n = len(ppl)
        facts.append(f'<li>{ic("user", 16)}{"Solo certified tech" if n == 1 else f"{n} certified techs"}</li>')
    lr = latest_review(f)
    if lr:
        facts.append(f'<li>{ic("clock", 16)}Latest review {e(lr[1])}</li>')
    return (
        f'<article class="pcard{" v" if vertical else ""}{" tr" if tr else ""}" data-svc="{svc_code(f)}" data-score="{score(f):.4f}" '
        f'data-r="{f.get("rating") or 0}" data-n="{f.get("reviews") or 0}" data-top="{1 if tr else 0}" data-name="{e(f["name"].lower())}" data-town="{e(f["city"].lower())}">'
        + ('<span class="flagtr">Top rated</span>' if tr else "") +
        f'<div class="top">{score_html}<div class="who"><h3><a href="/pa/firms/{f["slug"]}/" data-fid="{f["id"]}" data-ct="card">{e(f["name"])}</a></h3>'
        f'<p class="loc">{e(loc)}</p></div></div>'
        f'<ul class="facts">{"".join(facts)}</ul>'
        f'{quote_html}'
        f'<div class="foot"><span class="faces" aria-hidden="true">{faces}</span>{dep_tag}</div></article>'
    )


def dedupe(ids):
    """One card per business: DEP lists sometimes carry the same firm two or three times."""
    seen, out = {}, []
    for i in ids:
        f = FIRMS.get(i)
        if not f:
            continue
        k = (re.sub(r"[^a-z0-9]", "", f["name"].lower()), f["city"].lower())
        if k in seen:
            continue
        seen[k] = i
        out.append(f)
    return out


def sort_firms(fs):
    if DEFAULT_SORT == "rating":
        return sorted(fs, key=lambda f: (-score(f), f["name"].lower()))
    return sorted(fs, key=lambda f: (f["city"].lower(), f["name"].lower()))


def lvl(pct):
    return "lvl-" + str(0 if pct < 30 else 1 if pct < 40 else 2 if pct < 50 else 3 if pct < 60 else 4)


EL = '<span class="el{cls}" aria-hidden="true"><i>86</i><b>Rn</b><s>Radon</s></span>'
MAP = json.load(open(P("tools", "redesign", "pa_map.json")))
COPY = json.load(open(P("tools", "redesign", "copy.json")))  # hiring copy from the pre-redesign pages (extract_copy.py)
DEP_LIST = {"CountyMitigation": "mitigation list", "CountyTest": "testing list", "CountyLab": "lab list", "WebTestAlpha": "testing list (A–Z)"}


def dep_sources(f):
    """(url, label) for each PA DEP list this firm appears on."""
    out = []
    for u in f.get("source") or []:
        k = re.sub(r"\.pdf$", "", u.rsplit("/", 1)[-1])
        out.append((u, "DEP " + DEP_LIST.get(k, "list")))
    return out


def dep_source_line(f):
    srcs = dep_sources(f)
    if not srcs:
        return ""
    links = " · ".join(f'<a class="link" href="{e(u)}" rel="noopener">{e(t)}</a>' for u, t in srcs)
    got = f", retrieved {e(f['retrieved'])}" if f.get("retrieved") else ""
    return f'<p class="mute src-line">Source: {links} (lists dated {LIST_DATE}{got}).</p>'


HOW_ORDERED = ("By Google rating, weighted by how many reviews a firm has, so one five-star review doesn't outrank hundreds. "
               "Firms with no Google reviews yet follow, by name. “Top rated” marks firms with 4.5+ stars from 20 or more reviews. "
               "Pros can't pay to rank higher; any paid placement is labeled “Ad” and never reorders free listings.")


def how_it_works():
    return ('<div class="howit"><h2>How this directory works</h2><div class="hcols">'
            f"<div><h3>Where listings come from</h3><p>Public PA DEP certification lists, dated {LIST_DATE}. Not affiliated with DEP; inclusion isn't endorsement.</p></div>"
            f"<div><h3>How they're ordered</h3><p>{HOW_ORDERED}</p></div>"
            f"<div><h3>Verify before you hire</h3><p>Ask for the DEP ID, or call the PA Radon Hotline at {HOTLINE}.</p></div></div></div>")


def local_copy(kind, slug):
    return re.sub(r'\sstyle="[^"]*"', "", COPY.get(kind, {}).get(slug, ""))
RAMP = {"b0": "#f6e3c6", "b1": "#ebbd8c", "b2": "#d68c56", "b3": "#b35a2b", "b4": "#7a2c0c"}


def pa_map(cls, on=None, near=(), label="Pennsylvania counties shaded by share of high radon tests"):
    out = []
    for k, (b, d) in MAP.items():
        c = ' class="on"' if k == on else (' class="nb"' if k in near else "")
        out.append('<path d="' + d + '" fill="' + RAMP[b] + '"' + c + "/>")
    paths = "".join(out)
    return f'<svg class="{cls}" viewBox="0 0 800 462" role="img" aria-label="{e(label)}">{paths}</svg>'


# ---------------------------------------------------------------- shell
NAV = [("/pa/counties/", "Find a pro"), ("/pa/radon-levels-by-county/", "Radon levels"), ("/guides/", "Guides"), ("/radon-mitigation-cost/", "Costs")]


def header(active=""):
    nav = "".join(f'<a href="{u}"{" aria-current=page" if u == active else ""}>{t}</a>' for u, t in NAV)
    return f'''<a class="skip" href="#main">Skip to content</a>
<header class="hdr"><div class="wrap">
<a class="logo" href="/" aria-label="Radon Roster home">{EL.format(cls="")}Radon Roster</a>
<nav class="nav" aria-label="Main">{nav}</nav>
<a class="hlink" href="/for-contractors/">For radon pros</a>
<details class="menu"><summary aria-label="Menu"><i></i><b>Rn</b></summary><nav aria-label="Menu">
<a href="/quotes/"><strong>Get free quotes</strong></a><hr>{"".join(f'<a href="{u}">{t}</a>' for u, t in NAV)}
<a href="/what-is-radon/">What is radon?</a><hr><a href="/for-contractors/">For radon pros</a><a href="/claim-listing/">Claim your listing</a><a href="/about/">About</a></nav></details>
</div></header>'''


NETWORK = [("https://leadpaintroster.com/", "Lead Paint Roster"), ("https://moldroster.com/", "Mold Roster"), ("https://mnhomesalepros.com/", "MN Home Sale Pros"),
           ("https://njhomesalechecklist.com/", "NJ Home Sale Checklist"), ("https://title5roster.com/", "Title 5 Roster"), ("https://eastbaysewerinspection.com/", "East Bay Sewer Inspection")]


def footer():
    li = lambda u, t: '<li><a href="' + u + '">' + t + "</a></li>"
    col = lambda h, links: f'<div><h4>{h}</h4><ul>{"".join(li(u, t) for u, t in links)}</ul></div>'
    return f'''<footer class="ftr"><div class="wrap">
<p class="brand">{EL.format(cls="")}Radon Roster</p>
<div class="fcols">
{col("Find a pro", [("/pa/counties/", "All 67 counties"), ("/pa/cities/", "Cities"), ("/quotes/", "Get free quotes"), ("/pa/radon-map/", "Radon map"), ("/pa/radon-levels-by-county/", "Radon levels by county")])}
{col("Learn", [("/what-is-radon/", "What is radon?"), ("/testing-vs-mitigation/", "Testing vs. mitigation"), ("/radon-mitigation-cost/", "Mitigation cost"), ("/free-radon-test-kit-pennsylvania/", "Free test kits"), ("/pa/real-estate-radon-disclosure/", "Selling a home"), ("/guides/", "All guides")])}
{col("Radon Roster", [("/about/", "About"), ("/how-we-verify/", "How we verify pros"), ("/how-we-make-money/", "How we make money"), ("/about-our-data/", "Our data"), ("/privacy/", "Privacy"), ("/contact/", "Contact")])}
{col("For radon pros", [("/claim-listing/", "Claim or fix your listing"), ("/for-contractors/", "Advertising"), ("https://www.youtube.com/@radonroster", "YouTube")])}
</div>
<div class="fnote">
<p>Every listing comes from Pennsylvania DEP certification lists dated {LIST_DATE}. Radon Roster isn't part of PA DEP, and a listing isn't an endorsement. Pros can't pay to rank higher; any paid spot would be marked “Ad.”</p>
<p>Check any pro with the <a href="{DEP_DIR}">PA DEP Radon Services Directory</a> or the PA Radon Hotline, {HOTLINE}. General information, not medical or legal advice.</p>
<p>© 2026 Radon Roster · <a href="/sitemap.xml">Sitemap</a> · <a href="/llms.txt">llms.txt</a></p>
</div>
<div class="fnet"><span>More directories:</span>{"".join(f'<a href="{u}">{t}</a>' for u, t in NETWORK)}</div>
</div></footer>'''


OLD_CSS = re.compile(r'<link rel="stylesheet" href="/(?:theme|style)\.css">|<link rel="stylesheet" href="/assets/(?:trust|quote-boost)\.css">'
                     r'|<link rel="preload" href="/fonts/[^"]+"[^>]*>|<style>@font-face.*?</style>'
                     r'|<script src="/assets/(?:trust|quote-boost|quote-flow)\.js"[^>]*></script>')


def head(path):
    s = read(path)
    if 'href="/assets/rr.css"' in s:  # already rebuilt: keep the head we wrote
        return s[: s.find("<body")]
    h = s[: s.find("</head>")]
    h = OLD_CSS.sub("", h)
    h = h.replace('<meta name="theme-color" content="#f5f6f8">', '<meta name="theme-color" content="#ffffff">')
    h += ('<link rel="preload" href="/fonts/public-sans-var-latin.woff2" as="font" type="font/woff2" crossorigin>'
          '<link rel="stylesheet" href="/assets/rr.css"><script src="/assets/rr.js" defer></script></head>')
    return h


def upsert_faq_jsonld(head_html, items):
    """Replace or insert a FAQPage JSON-LD block in a preserved <head>."""
    if not items:
        return head_html
    block = faq_jsonld(items)

    def repl(m):
        try:
            data = json.loads(m.group(1))
        except Exception:
            return m.group(0)
        if isinstance(data, dict) and data.get("@type") == "FAQPage":
            return block
        return m.group(0)

    new, n = re.subn(r'<script type="application/ld\+json">(.*?)</script>', repl, head_html, flags=re.S)
    if "FAQPage" not in new:
        new = new.replace("</head>", block + "</head>")
    return new


def page(path, body, active="", mbar="", faq_items=None):
    h = head(path)
    if faq_items:
        h = upsert_faq_jsonld(h, faq_items)
    out = h + ('<body class="has-mbar">' if mbar else "<body>") + header(active) + body + footer() + mbar + "</body></html>"
    write(path, out)


def mobile_bar(title, sub, href, label="Get quotes", loc="sticky_bar"):
    return (f'<div class="mbar" aria-label="Get quotes"><div class="t"><b>{e(title)}</b>{e(sub)}</div>'
            f'<a class="btn qbtn" data-ga-loc="{loc}" href="{href}">{e(label)}</a></div>')


def ask_card(title, text, href, button="Get free quotes", loc="side_card"):
    return f'''<aside class="ask"><h2>{e(title)}</h2><p>{text}</p>
<a class="btn block lg qbtn" data-ga-loc="{loc}" href="{href}">{e(button)}</a>
<p class="fine">Free · No obligation · About 1 minute</p>
<ul><li>{ic("shield", 16)}Only PA DEP-certified pros</li><li>{ic("user", 16)}You'll see who gets it</li><li>{ic("nopay", 16)}Pros can't pay to be picked</li></ul></aside>'''


def faq(items):
    return '<div class="qa">' + "".join(
        f'<details><summary>{e(q)}</summary><div class="a"><p>{a}</p></div></details>' for q, a in items) + "</div>"


# ---------------------------------------------------------------- home content (SEO / AEO)
DEP26 = "https://www.pa.gov/agencies/dep/newsroom/2026-01-12-dep-encourages-pennsylvanians-to-test-their-homes-for-radon-during-radon-action-month"
SHORT_ANSWERS = [
    ("How much does radon mitigation cost in Pennsylvania?",
     "Most radon mitigation systems in Pennsylvania cost $800 to $1,200, according to PA DEP. Nationally, HomeAdvisor's 2026 guide puts the average at $1,028. The price depends on your foundation, how many suction points the house needs and where the pipe runs, so get written quotes from two DEP-certified mitigators.",
     ("PA DEP, 2026", DEP26), ("Radon mitigation cost guide", "/radon-mitigation-cost/")),
    ("How much does a radon test cost?",
     "A do-it-yourself test kit costs about $20 to $30, according to PA DEP. A professional test costs about $150 to $800 nationally (HomeAdvisor, 2026). If you've never tested your Pennsylvania home, you may qualify for a free kit from the American Lung Association and PA DEP while supplies last.",
     ("PA DEP", "https://www.pa.gov/agencies/dep/programs-and-services/radiation-protection/radon-division/radon-in-the-home"), ("Free PA test kits", "/free-radon-test-kit-pennsylvania/")),
    ("Do radon testers and mitigators need to be certified in Pennsylvania?",
     "Yes. Pennsylvania requires anyone who tests for radon, installs mitigation systems or analyzes radon samples for the public to be certified by PA DEP and to show a current DEP photo ID card on request. Every pro on Radon Roster comes from DEP's certification lists, with the certification number shown.",
     ("25 Pa. Code Ch. 240", "https://files.dep.state.pa.us/RadiationProtection/BureauOfRadiationProtection/BRPPortalFiles/Chapter_240_2015-04-23.pdf"), ("How we verify pros", "/how-we-verify/")),
    ("Where can I find certified radon testers or mitigation installers near me?",
     "Search your Pennsylvania city or county on Radon Roster to see every PA DEP-certified tester and mitigator we list there, ranked by Google rating. Pros can't pay to rank higher. Tell us what you need and we connect you with up to 3 certified firms nearby. They contact you directly.",
     ("How we verify pros", "/how-we-verify/"), ("Browse counties", "/pa/counties/")),
    ("What radon level is safe?",
     "EPA recommends fixing your home if radon is 4 picocuries per liter (pCi/L) or higher, and considering a fix between 2 and 4 pCi/L. For comparison, EPA puts the average indoor level in the U.S. at about 1.3 pCi/L and the average outdoor level at about 0.4 pCi/L.",
     ("EPA", "https://www.epa.gov/radon/what-epas-action-level-radon-and-what-does-it-mean"), ("What is radon?", "/what-is-radon/")),
    ("How common is high radon in Pennsylvania?",
     "PA DEP says about 40% of Pennsylvania homes have radon above EPA's 4 pCi/L action level. In DEP's public test records, 37% of 2,644,033 basement tests came back at or above 4 pCi/L, from 12% in Philadelphia to 70% in Fulton County.",
     ("PA DEP, 2026", DEP26), ("Radon levels by county", "/pa/radon-levels-by-county/")),
    ("How long does a radon test take?",
     "A short-term test runs for at least 48 hours, and PA DEP says most kits take 2 to 4 days. A long-term test runs for more than 90 days and shows your year-round average. Start with a short-term test, and use a long-term test to confirm a result between 4 and 10 pCi/L.",
     ("PA DEP and EPA", "/radon-testing-pennsylvania/"), ("Radon testing in Pennsylvania", "/radon-testing-pennsylvania/")),
    ("Do you have to test for radon to sell a house in Pennsylvania?",
     "No. Pennsylvania sellers don't have to test, but they must disclose known material defects, and the state's disclosure form asks about radon by name and whether the home has been tested. Many buyers order a radon test during the inspection period, and real estate tests must follow DEP's anti-tampering rules.",
     ("68 Pa.C.S. § 7308", "https://www.legis.state.pa.us/WU01/LI/LI/CT/HTM/68/00.073..HTM"), ("Selling a home with radon", "/pa/real-estate-radon-disclosure/")),
    ("Is radon dangerous?",
     "Yes. Radon is the second leading cause of lung cancer in the U.S. after smoking, and the leading cause among people who have never smoked. EPA estimates it causes about 21,000 lung cancer deaths a year. It has no color, smell or taste, so a test is the only way to know your level.",
     ("EPA", "https://www.epa.gov/radon/health-risk-radon"), ("What is radon?", "/what-is-radon/")),
]
GUIDES = [
    ("/what-is-radon/", "What is radon?", "Where it comes from, the health risk and what level is safe"),
    ("/radon-testing-pennsylvania/", "Radon testing in Pennsylvania", "Kits vs. certified testers, short vs. long tests"),
    ("/testing-vs-mitigation/", "Testing vs. mitigation", "Which one you need, and in what order"),
    ("/radon-mitigation-cost/", "Radon mitigation cost", "What PA homeowners pay, and what drives the price"),
    ("/free-radon-test-kit-pennsylvania/", "Free radon test kits in PA", "Who qualifies and how to order"),
    ("/pa/real-estate-radon-disclosure/", "Buying or selling a home", "PA disclosure rules and real estate tests"),
    ("/pa/radon-map/", "Pennsylvania radon map", "All 67 counties, shaded by high tests"),
    ("/pa/radon-data-report-2026/", "2026 radon data report", "What 2.6 million PA tests show"),
]


def pros_label(n):
    return "No local pros" if n == 0 else f"{n} pro{'s' if n != 1 else ''}"


def strip_tags(x):
    return re.sub(r"<[^>]+>", "", x)


def faq_jsonld(items):
    return ('<script type="application/ld+json">' + json.dumps({
        "@context": "https://schema.org", "@type": "FAQPage",
        "mainEntity": [{"@type": "Question", "name": html.unescape(q), "acceptedAnswer": {"@type": "Answer", "text": html.unescape(strip_tags(a))}} for q, a in items]},
        ensure_ascii=False) + "</script>")


DEP_TESTS = "https://data.pa.gov/Energy-and-the-Environment/Radon-Test-Results-September-1986-Current-Annual-C/vkjb-sx3k"
EPA_ACTION = "https://www.epa.gov/radon/what-epas-action-level-radon-and-what-does-it-mean"


def firms_based_in(city_name, county_slug=None):
    """Firms whose business address is in this city (optional county filter)."""
    out = []
    for f in FIRMS.values():
        if (f.get("city") or "").lower() != (city_name or "").lower():
            continue
        if f.get("state", "PA") != "PA":
            continue
        if county_slug and f.get("county_slug") != county_slug:
            continue
        out.append(f)
    return out


def local_counts(flist):
    n = len(flist)
    n_test = sum(1 for f in flist if "testing" in f["services"])
    n_fix = sum(1 for f in flist if "mitigation" in f["services"])
    return n, n_test, n_fix


def testing_direct_answer(place_pa, local, pct, tests):
    """A 40–60 word yes-first answer for 'Is radon testing available in {place}?'

    Only uses DEP certification counts and published PA DEP / EPA figures already
    on the site. Never invents prices, reviews, or firm contacts.
    """
    q = f"Is radon testing available in {place_pa}?"
    n, n_test, n_fix = local_counts(local)
    if n == 0:
        a = (f"Yes, though no PA DEP-certified firm lists a business address in {place_pa} yet. "
             "Pros from neighboring counties often serve it.")
    elif n == 1:
        if n_fix:
            a = (f"Yes. 1 PA DEP-certified radon firm lists a business address in {place_pa} "
                 "and installs mitigation systems. Other certified testers serve nearby.")
        else:
            a = (f"Yes. 1 PA DEP-certified radon firm lists a business address in {place_pa}. "
                 "Other certified testers and mitigators serve the area from nearby.")
    else:
        if n_fix == 0:
            fix_bit = ""
        elif n_fix == n:
            fix_bit = ", all of which install mitigation systems"
        elif n_fix == 1:
            fix_bit = ", including 1 that installs mitigation systems"
        else:
            fix_bit = f", including {n_fix} that install mitigation systems"
        a = f"Yes. {n} PA DEP-certified radon firms list a business address in {place_pa}{fix_bit}."
    if pct is not None and tests:
        a += (f" In PA DEP's test records, {pct:.0f}% of {tests:,} basement tests here were at or above "
              f"EPA's 4 pCi/L action level, versus 37% statewide.")
    a += " We connect you with up to 3 certified firms. They contact you directly."
    srcs = (f'<p class="srcs">Source: <a href="{e(DEP_TESTS)}" rel="noopener">PA DEP Radon Test Results</a>'
            f' · <a href="{e(EPA_ACTION)}" rel="noopener">EPA action level</a></p>')
    return q, a, srcs


def answer_box(q, a, srcs):
    return f'<div class="sa" id="direct-answer"><h2>{e(q)}</h2><p>{e(a)}</p>{srcs}</div>'


def build_home():
    allf = list(FIRMS.values())
    n_test = sum(1 for f in allf if "testing" in f["services"])
    n_fix = sum(1 for f in allf if "mitigation" in f["services"])
    n_lab = sum(1 for f in allf if "lab" in f["services"])
    top = sorted([f for f in allf if (f.get("rating") or 0) >= 4.8 and f["reviews"] >= 100 and f.get("state", "PA") == "PA"], key=lambda f: -f["reviews"])[:4]
    popular = ["pittsburgh-pa", "philadelphia-pa", "allentown-pa", "harrisburg-pa", "lancaster-pa", "york-pa", "state-college-pa", "erie-pa"]
    places = [{"l": f"{c['name']} County", "s": f"{len(dedupe(c.get('firms', [])))} certified pros", "u": f"/pa/county/{k}/", "k": "c"} for k, c in sorted(COUNTIES.items())]
    places += [{"l": c["name"], "s": f"{c['county']} County", "u": f"/pa/city/{k}/", "k": "t"} for k, c in sorted(CITIES.items())]

    cities_html = ""
    for k in popular:
        c = CITIES.get(k)
        if not c or c["pct"] is None:
            continue
        cities_html += (f'<a class="city {lvl(c["pct"])}" href="/pa/city/{k}/"><b>{e(c["name"])}</b>'
                        f'<span class="pct"><strong class="num">{c["pct"]:.0f}%</strong> of tests high</span>'
                        f'<i style="--v:{c["pct"]:.0f}%"></i></a>')

    about_items = [
        ("How do I know a pro is really certified?", f'Every listing shows the firm\'s PA DEP certification number. You can look it up in the <a href="{DEP_DIR}">PA DEP Radon Services Directory</a> or call the PA Radon Hotline at {HOTLINE}. <a href="/how-we-verify/">How we verify</a>'),
        ("What happens when I ask for quotes?", "We connect you with up to 3 certified pros near you who offer that service, and show you their names right away. They contact you directly. It's free, and you don't have to hire anyone."),
        ("How are pros ranked?", 'By Google rating and number of reviews. Pros can\'t pay to rank higher. <a href="/how-we-make-money/">How we make money</a>'),
        ("Where does your information come from?", f'Pros come from public PA DEP certification lists dated {LIST_DATE}. Radon levels come from PA DEP\'s test results since 1986. Ratings come from Google, as of {RATING_DATE}. <a href="/about-our-data/">About our data</a>'),
    ]
    home_faq = faq(about_items)
    def sa(q, a, src, more):
        rel = ' rel="noopener"' if src[1].startswith("http") else ""
        return (f'<div class="sa"><h3>{e(q)}</h3><p>{e(a)}</p><p class="srcs">Source: <a href="{e(src[1])}"{rel}>{e(src[0])}</a>'
                f' · <a class="link" href="{more[1]}">{e(more[0])}</a></p></div>')
    qa_html = "".join(sa(*x) for x in SHORT_ANSWERS)
    jsonld = faq_jsonld([(q, a) for q, a, _, _ in SHORT_ANSWERS] + about_items)
    def county_li(k, c):
        return (f'<li><a href="/pa/county/{k}/">{e(c["name"])} County</a>'
                f'<small class="num">{pros_label(len(dedupe(c.get("firms", []))))} · {c["pct"]:.0f}% high</small></li>')
    featured = sorted(COUNTIES.items(), key=lambda kv: (-(kv[1].get("pct") or 0), -(kv[1].get("tests") or 0), kv[1]["name"]))[:12]
    featured_slugs = {k for k, _ in featured}
    rest = sorted(((k, c) for k, c in COUNTIES.items() if k not in featured_slugs), key=lambda kv: kv[1]["name"])
    county_links = "".join(county_li(k, c) for k, c in featured)
    rest_links = "".join(county_li(k, c) for k, c in rest)
    def city_li(k, c):
        pct = f" · {c['pct']:.0f}% high" if c["pct"] is not None else ""
        return f'<li><a href="/pa/city/{k}/">{e(c["name"])}</a><small>{e(c["county"])} County{pct}</small></li>'
    city_links = "".join(city_li(k, c) for k, c in sorted(CITIES.items(), key=lambda kv: kv[1]["name"]))
    guides_html = "".join(f'<a class="guide" href="{u}"><b>{e(t)}</b><span>{e(d)}</span></a>' for u, t, d in GUIDES)
    body = f'''<main id="main">
<section class="hero"><div class="wrap">
<div>
<h1>Find certified radon testing &amp; mitigation <em>near you</em></h1>
<p class="lede">Every radon tester and mitigator in Pennsylvania, all certified by PA DEP. Search all 67 counties free, and ask up to three for quotes.</p>
<form class="search" action="/pa/counties/" role="search" id="find">
<div class="seg what"><span class="lbl" id="s-need-l">Looking for</span>
<input type="hidden" id="s-need" name="need" value="">
<button type="button" class="pick-btn" id="s-need-btn" aria-haspopup="listbox" aria-expanded="false" aria-controls="s-need-ac" aria-labelledby="s-need-l s-need-btn"><span>Any service</span></button>
<div class="ac" id="s-need-ac" role="listbox" aria-labelledby="s-need-l" hidden>
<a href="#" role="option" data-v="" aria-selected="true"><i>{ic("search", 18)}</i><span>Any service<small>Every certified pro near you</small></span></a>
<a href="#" role="option" data-v="test"><i>{ic("test", 18)}</i><span>Radon testing<small>A certified tester measures your home</small></span></a>
<a href="#" role="option" data-v="mitigation"><i>{ic("fix", 18)}</i><span>Radon mitigation<small>Install a system to lower radon</small></span></a>
<a href="#" role="option" data-v="lab"><i>{ic("kit", 18)}</i><span>Mail-in lab kit<small>Test it yourself, analyzed by a DEP lab</small></span></a>
</div></div>
<div class="seg where"><label for="s-where">Where</label><input id="s-where" name="q" placeholder="City or county" autocomplete="off" role="combobox" aria-expanded="false" aria-controls="s-ac" aria-autocomplete="list">
<div class="ac" id="s-ac" role="listbox" hidden></div></div>
<button type="submit">{ic("search", 18)}<span>Search</span></button>
</form>
<p class="under">Have a ZIP code? <a class="link" href="/quotes/">Get matched with up to 3 pros instead</a></p>
</div>
<div class="hero-art" aria-hidden="true">
{pa_map("map")}
<p class="flag"><b>37%</b>of Pennsylvania basement tests come back at or above 4 pCi/L</p>
<p class="flag flag2"><b class="num">{len(allf)}</b>DEP-certified firms, all listed free</p>
<img src="/assets/img/inspector-detector.webp" alt="" width="688" height="960">
</div>
</div></section>
<section class="band"><div class="wrap">
<div class="sec-h"><div><h2>How common is high radon near you?</h2><p>The 12 Pennsylvania counties with the highest share of basement tests at or above 4 pCi/L, from PA DEP test records. Statewide it's 37%.</p></div><a class="more" href="/pa/radon-levels-by-county/">All 67 counties</a></div>
<div class="cities">{cities_html}</div>
<div class="browse" id="browse">
<div class="tabs" role="tablist"><button type="button" role="tab" aria-selected="true" data-t="b-counties">Highest-rate counties</button><button type="button" role="tab" aria-selected="false" data-t="b-cities">Cities</button></div>
<div id="b-counties">
<ul class="blist">{county_links}</ul>
<details class="more-places"><summary>See all 67 counties</summary>
<ul class="blist">{rest_links}</ul>
<p class="more-dir"><a class="link" href="/pa/counties/">Open the full county directory</a> or <a class="link" href="/pa/radon-levels-by-county/">see radon levels for every county</a>.</p>
</details>
</div>
<ul class="blist long" id="b-cities" hidden>{city_links}</ul>
</div>
</div></section>

<section class="band"><div class="wrap">
<div class="sec-h"><div><h2>What do you need?</h2></div></div>
<div class="tiles">
<a class="tile" href="/quotes/?need=test" data-ga-loc="tile_test"><span class="ic">{ic("test", 22)}</span><div><h3>Test my home</h3><p>A certified tester measures your radon. Most short-term tests take 2 to 4 days.</p></div><span class="meta num">{n_test} certified testers</span></a>
<a class="tile" href="/quotes/?need=mitigation" data-ga-loc="tile_fix"><span class="ic">{ic("fix", 22)}</span><div><h3>Fix high radon</h3><p>A certified mitigator installs a system that vents radon outside. PA DEP says most cost $800–$1,200.</p></div><span class="meta num">{n_fix} certified mitigators</span></a>
<a class="tile" href="/free-radon-test-kit-pennsylvania/" data-ga-loc="tile_kit"><span class="ic">{ic("kit", 22)}</span><div><h3>Test it myself</h3><p>Use a mail-in kit from a DEP-certified lab. If you've never tested, it may be free.</p></div><span class="meta num">{n_lab} certified labs</span></a>
</div>
</div></section>

<section class="band paper2"><div class="wrap check">
<img src="/assets/img/inspector-clipboard.webp" alt="" width="676" height="960" loading="lazy">
<div class="meter" id="checker">
<h2>Already tested? See what your number means.</h2>
<p class="lede">It's on your lab report or monitor, in picocuries per liter (pCi/L).</p>
<div class="row"><label class="sr" for="m-val">Your result in pCi/L</label><input class="in num" id="m-val" type="number" inputmode="decimal" min="0" step="0.1" placeholder="0.0"><span>pCi/L</span></div>
<div class="scale" aria-hidden="true"><span class="ptr" style="left:0%"></span></div>
<div class="ticks" aria-hidden="true"><span style="left:0">0</span><span style="left:20%">2</span><span style="left:40%">4 · EPA action level</span><span style="left:100%">10+</span></div>
<div class="verdict" id="m-out" aria-live="polite"><b>Type your result above</b><p>We'll tell you what EPA recommends at that level.</p></div>
<p class="src">Based on EPA guidance. General information, not medical advice.</p>
</div>
</div></section>

<section class="band"><div class="wrap">
<div class="sec-h"><div><h2>Top-rated pros in Pennsylvania</h2><p>Ranked by Google reviews. Pros can't pay to appear here.</p></div><a class="more" href="/pa/counties/">See all</a></div>
<div class="rail">{"".join(firm_card(f, vertical=True) for f in top)}</div>
</div></section>


<section class="band green"><div class="wrap">
<div class="trust">
<div>{ic("shield", 28)}<h3>Certified, with proof</h3><p>Every listing shows the pro's PA DEP certification number, so you can check it with the state.</p></div>
<div>{ic("nopay", 28)}<h3>No pay-to-rank</h3><p>Pros can't pay to rank higher or to be sent your request.</p></div>
<div>{ic("user", 28)}<h3>Free, no account</h3><p>Ask for quotes in one short form. Pros contact you, and you decide who to hire.</p></div>
</div>
</div></section>

<section class="band" id="answers"><div class="wrap">
<div class="sec-h"><div><h2>Radon in Pennsylvania: short answers</h2><p>Updated November 2026. Each answer links to its source.</p></div></div>
<div class="sas">{qa_html}</div>
</div></section>

<section class="band"><div class="wrap">
<div class="sec-h"><div><h2>Radon guides</h2><p>Plain-English guides for Pennsylvania homeowners, buyers and sellers.</p></div><a class="more" href="/guides/">All guides</a></div>
<div class="guides">{guides_html}</div>
</div></section>

<section class="band"><div class="wrap">
<div class="sec-h"><h2>About Radon Roster</h2></div>
{home_faq}
</div></section>
{jsonld}
<script type="application/json" id="rr-places">{json.dumps(places, separators=(",", ":"))}</script>
</main>'''
    page(P("index.html"), body)
    h = read(P("index.html"))
    T = "Certified Radon Testing &amp; Mitigation in Pennsylvania | Radon Roster"
    DSC = ("Find PA DEP-certified radon testers and mitigators in all 67 Pennsylvania counties. Compare Google ratings and DEP "
           "certification numbers, see local radon levels, and get up to 3 free quotes.")
    h = re.sub(r"<title>.*?</title>", f"<title>{T}</title>", h, count=1)
    h = re.sub(r'(<meta (?:name="description"|property="og:description"|name="twitter:description") content=")[^"]*"', lambda m: m.group(1) + DSC + '"', h)
    h = re.sub(r'(<meta (?:property="og:title"|name="twitter:title") content=")[^"]*"', lambda m: m.group(1) + T + '"', h)
    write(P("index.html"), h)


# ---------------------------------------------------------------- listing pages (county + city)
def listing(path, *, crumbs, h1, place, firm_ids, local_ids, stat, faq_items, related, quote_q, county_slug, pct=None, copy="", direct=None, extra=""):
    firms = sort_firms(dedupe(firm_ids))
    local = {f["id"] for f in dedupe(local_ids)}
    n = len(firms)
    n_fix = sum(1 for f in firms if "mitigation" in f["services"])
    n_test = sum(1 for f in firms if "testing" in f["services"])
    n_lab = sum(1 for f in firms if "lab" in f["services"])
    n_rev = sum(1 for f in firms if top_rated(f))
    fixers = [f for f in firms if "mitigation" in f["services"]]

    sub = f'{n} certified pro{"s" if n != 1 else ""}'
    sub += f' · {n_fix} install{"s" if n_fix == 1 else ""} mitigation systems' if n_fix else " · none install mitigation systems"

    # Few local mitigators? Show certified mitigators from neighbouring counties right after the list.
    nearby = []
    if county_slug and len(fixers) < 3:
        seen = {f["id"] for f in firms}
        for nb in COUNTIES.get(county_slug, {}).get("neighbors", []):
            for f in dedupe(COUNTIES.get(nb, {}).get("firms", [])):
                if (n == 0 or "mitigation" in f["services"]) and f["id"] not in seen:
                    nearby.append(f)
                    seen.add(f["id"])
        nearby = sort_firms(nearby)[:6]

    chip = lambda key, label, cnt: (f'<button class="chip" type="button" data-f="{key}" aria-pressed="{"true" if key == "all" else "false"}"'
                                    f'{" disabled" if cnt == 0 else ""}>{label} <small class="num">{cnt}</small></button>')
    toolbar = f'''<div class="toolbar"><div class="wrap" role="group" aria-label="Filter pros">
{chip("all", "All", n)}{chip("m", "Mitigation", n_fix)}{chip("t", "Testing", n_test)}{chip("l", "Lab kits", n_lab)}{chip("r", "Top rated", n_rev)}
<span class="sp"></span><div class="view" role="group" aria-label="View"><button type="button" data-v="cards" aria-pressed="true">Cards</button><button type="button" data-v="table" aria-pressed="false">Compare</button></div><label class="sr" for="sort">Sort</label>
<select id="sort"><option value="score"{" selected" if DEFAULT_SORT == "rating" else ""}>Top rated</option><option value="n">Most reviews</option><option value="town"{" selected" if DEFAULT_SORT == "town" else ""}>Town</option><option value="name">Name A–Z</option></select>
</div></div>'''

    cards = "".join(firm_card(f, here_county=county_slug) for f in firms)
    nearby_html = ""
    if nearby and n == 0:
        nearby_html = (f'<div class="sub-h"><h2>Certified pros in nearby counties</h2><p>These PA DEP-certified pros are based in neighbouring counties, and many travel across county lines.</p></div>'
                       f'<div class="cards">{"".join(firm_card(f, here_county=county_slug) for f in nearby)}</div>')
    elif nearby:
        nearby_html = (f'<div class="sub-h"><h2>Mitigators in nearby counties</h2><p>Only {len(fixers)} certified mitigator{"s are" if len(fixers) != 1 else " is"} based in {e(place)}. '
                       f'These are certified too, and many travel across county lines.</p></div><div class="cards">{"".join(firm_card(f, here_county=county_slug) for f in nearby)}</div>')

    if n:
        list_html = (f'<p class="count" id="count" aria-live="polite">{n} pros <span>· {"sorted by Google rating" if DEFAULT_SORT == "rating" else "sorted by town"}</span></p>\n'
                     f'<div class="cards" id="list">{cards}</div>\n'
                     '<p class="empty" id="none" hidden>No pros match that filter. <button class="chip" type="button" data-f="all">Show all</button></p>')
    else:
        list_html = (f'<div class="empty nolocal"><p><b>No certified radon pros list a business address in {e(place)} yet.</b> '
                     f'Pros from nearby counties often serve it. Tell us what you need and we connect you with up to 3 certified pros nearby. They contact you directly.</p>'
                     f'<a class="btn" href="{e(quote_q)}">Get free quotes</a></div>')
    radchip = (f'<a class="radchip {lvl(pct)}" href="#radon-data"><i aria-hidden="true"></i><b class="num">{pct:.0f}%</b> of basement tests here were high'
               f'<span>· state 37%</span></a>') if pct is not None else ""
    radband = (f'<section class="band" id="radon-data"><div class="wrap radband"><div><h2>Radon in {e(place)}</h2>'
               f'<p>Radon levels vary house to house, even on the same street. These numbers show how often tests in the area came back high. Only a test tells you your home\'s level.</p>'
               f'<p><a class="link" href="/quotes/?need=test">Get your home tested</a> or <a class="link" href="/free-radon-test-kit-pennsylvania/">see free test kits</a>.</p></div>{stat}</div></section>') if stat else ""
    direct_html = answer_box(*direct) if direct else ""
    if direct:
        q, a, _srcs = direct
        if not any(q == item[0] for item in faq_items):
            faq_items = [(q, e(a))] + list(faq_items)
    body = f'''<main id="main">
<section class="lhead"><div class="wrap">
<div><nav class="crumbs" aria-label="Breadcrumb">{crumbs}</nav><h1>{e(h1)}</h1>
<p class="sub"><span>{sub}</span>{radchip}</p>{direct_html}</div>
</div></section>
{toolbar if n else ""}
<div class="wrap results">
<div>
{list_html}
{nearby_html}
</div>
<div class="side">{ask_card(f"Get quotes in {place}", "Tell us what you need. We connect you with up to 3 certified pros nearby and show you who. They contact you directly.", quote_q)}</div>
</div>
{radband}
{extra}{('<section class="band" id="hiring"><div class="wrap lcopy">' + copy + '</div></section>') if copy else ''}
<section class="band"><div class="wrap">{related}</div></section>
<section class="band"><div class="wrap"><div class="sec-h"><h2>Answers</h2></div>{faq(faq_items)}</div></section>
<section class="band"><div class="wrap">{how_it_works()}</div></section>
</main>'''
    page(path, body, "/pa/counties/", mobile_bar(place, "Free · up to 3 certified pros", quote_q), faq_items=faq_items)


def stat_card(pct, label, rows, details, county=None):
    bars = "".join(f'<div class="sbar {lvl(v)}"><span>{e(k)}</span><i style="--v:{v:.0f}%"></i><b class="num">{v:.0f}%</b></div>' for k, v in rows)
    mp = ""
    if county:
        nb = COUNTIES.get(county, {}).get("neighbors", [])
        mp = (pa_map("mini", on=county, near=nb, label=f"Map of Pennsylvania with {COUNTIES[county]['name']} County highlighted")
              + '<p class="key"><span><i style="background:var(--acc)"></i>' + e(COUNTIES[county]["name"]) + ' County</span><span><i style="background:var(--r2)"></i>Darker = more high tests</span></p>')
    return f'''<div class="stat">{mp}<div class="big"><b class="num">{pct:.0f}%</b><span>{label}</span></div>
<div class="bars">{bars}</div>
<details><summary>About this data</summary><dl>{details}</dl><p>From PA DEP's radon test results, 1986 to today. These count tests, not homes, and only a test tells you your home's level.</p></details></div>'''


def related_links(title, items):
    if not items:
        return ""
    return f'<div class="sec-h"><h2>{e(title)}</h2></div><div class="places">' + "".join(f'<a class="chip" href="{u}">{e(t)}</a>' for u, t in items) + "</div>"


def build_counties():
    for slug, c in COUNTIES.items():
        path = P("pa", "county", slug, "index.html")
        if not os.path.exists(path):
            continue
        name = c["name"]
        crumbs = '<a href="/">Pennsylvania</a><span>›</span><a href="/pa/counties/">Counties</a><span>›</span><span aria-current="page">' + e(name) + "</span>"
        stat = ""
        if c.get("pct") is not None:
            stat = stat_card(c["pct"], f"of basement tests in {e(name)} County were high (4 pCi/L or more)",
                             [(f"{name}", c["pct"]), ("Pennsylvania", 37)],
                             f'<dt>Median</dt><dd>{c["median"]} pCi/L</dd><dt>Tests on record</dt><dd class="num">{c["tests"]:,}</dd>'
                             f'<dt>First floor</dt><dd>{c["pct_first"]:.0f}% high</dd><dt>Rank</dt><dd>#{c["rank"]} of 67 counties</dd>', county=slug)
        rel = []
        if c.get("cities"):
            rel.append(related_links(f"Cities in {name} County", [(f"/pa/city/{k}/", CITIES[k]["name"]) for k in c["cities"] if k in CITIES]))
        if c.get("neighbors"):
            rel.append(related_links("Nearby counties", [(f"/pa/county/{k}/", f"{COUNTIES[k]['name']} County") for k in c["neighbors"] if k in COUNTIES]))
        local = dedupe(c.get("firms", []))
        direct = testing_direct_answer(f"{name} County, PA", local, c.get("pct"), c.get("tests"))
        listing(path, crumbs=crumbs, h1=f"Radon testing & mitigation in {name} County", place=f"{name} County",
                firm_ids=c.get("firms", []), local_ids=c.get("firms", []), stat=stat,
                faq_items=[(q, e(a)) for q, a in c.get("faq", [])], related='<div style="display:grid;gap:40px">' + "".join(rel) + "</div>",
                quote_q=f"/quotes/?county={slug}", county_slug=slug, pct=c.get("pct"), copy=local_copy("county", slug),
                direct=direct)


def build_cities():
    for slug, c in CITIES.items():
        path = P("pa", "city", slug, "index.html")
        if not os.path.exists(path):
            continue
        cty = COUNTIES.get(c["county_slug"], {})
        crumbs = (f'<a href="/">Pennsylvania</a><span>›</span><a href="/pa/county/{c["county_slug"]}/">{e(c["county"])} County</a>'
                  f'<span>›</span><span aria-current="page">{e(c["name"])}</span>')
        stat = ""
        if c["pct"] is not None:
            rows = [(c["name"], c["pct"])]
            if cty.get("pct") is not None:
                rows.append((f"{c['county']} Co.", cty["pct"]))
            rows.append(("Pennsylvania", 37))
            stat = stat_card(c["pct"], f"of basement tests in {e(c['name'])} were high (4 pCi/L or more)", rows,
                             f'<dt>Median</dt><dd>{c["median"]} pCi/L</dd><dt>Tests on record</dt><dd class="num">{c["tests"]:,}</dd>', county=c["county_slug"] if c["county_slug"] in COUNTIES else None)
        rel = [f'<div class="own"><p><b>Hiring in {e(c["name"])}?</b> Our guide covers what to ask, what it costs, and how to check a pro.</p><a class="btn ghost" href="{c["guide"]}">Read the {e(c["name"])} guide</a></div>'] if c.get("guide") else []
        others = [k for k, v in CITIES.items() if v["county_slug"] == c["county_slug"] and k != slug]
        rel.append(related_links("Nearby", [(f"/pa/county/{c['county_slug']}/", f"{c['county']} County")] + [(f"/pa/city/{k}/", CITIES[k]["name"]) for k in others]))
        local = firms_based_in(c["name"], c.get("county_slug"))
        direct = testing_direct_answer(f"{c['name']}, PA", local, c.get("pct"), c.get("tests"))
        faq_items = [(q, e(a)) for q, a in c.get("faq", [])]
        extra = ""
        if slug in CITY_QUERY_PAGES:
            qq, qa, extra, _md = city_query_answer(slug, c)
            faq_items = faq_items + [(qq + "?", e(qa))]
        listing(path, crumbs=crumbs, h1=f"Radon testing & mitigation in {c['name']}, PA", place=c["name"],
                firm_ids=c["firms"], local_ids=c["firms"], stat=stat, faq_items=faq_items,
                related='<div style="display:grid;gap:40px">' + "".join(rel) + "</div>",
                quote_q=f"/quotes/?county={c['county_slug']}", county_slug=c["county_slug"], pct=c.get("pct"), copy=local_copy("city", slug),
                direct=direct, extra=extra)


# ---------------------------------------------------------------- city query answer blocks (Dec 2026)
# Answer-first block for the query "radon testing in <city>, pa" on city pages that already get
# impressions for it. Data-driven: only PA DEP test figures, DEP certification counts and
# certification rules already on the site. Placed below the radon data and firm list so the
# listing order and the header direct answer stay as they are.
CITY_QUERY_PAGES = ("elizabethtown-pa", "ephrata-pa", "hershey-pa", "lancaster-pa")
CH240 = "https://files.dep.state.pa.us/RadiationProtection/BureauOfRadiationProtection/BRPPortalFiles/Chapter_240_2015-04-23.pdf"


def _faq_answer(c, prefix):
    for q, a in c.get("faq", []):
        if q.startswith(prefix):
            return a
    return ""


def city_query_answer(slug, c):
    '''Return (question, plain answer, html block, md block) for one city.'''
    name, cty, cslug = c["name"], c["county"], c["county_slug"]
    county = COUNTIES.get(cslug, {})
    local = firms_based_in(name, cslug)
    n_local, _, n_local_fix = local_counts(local)
    firms_txt = _faq_answer(c, "Which DEP-certified radon firms")
    m_cty = re.search(r"(\d+) more elsewhere in " + re.escape(cty) + r" County", firms_txt)
    m_nb = re.search(r"(\d+) mitigation firms in neighboring counties", firms_txt)
    n_cty_more = int(m_cty.group(1)) if m_cty else None
    n_nb = int(m_nb.group(1)) if m_nb else None
    cost_txt = _faq_answer(c, "How much does radon mitigation cost")
    pct, tests, median = c.get("pct"), c.get("tests"), c.get("median")
    cpct = county.get("pct")

    q = f"Radon testing in {name}, PA"
    a = (f"Test the lowest lived-in level of your {name} home, and hire a PA DEP-certified tester if you want a professional test. ")
    if pct is not None and tests:
        a += f"In PA DEP's records, {pct:.0f}% of {tests:,} basement tests in {name} were at or above EPA's 4 pCi/L action level"
        a += f" (median {median} pCi/L)" if median is not None else ""
        if cpct is not None:
            a += f", compared with {cpct:.0f}% across {cty} County and 37% statewide"
        a += ". "
    a += "EPA recommends fixing a home at 4 pCi/L or higher. "
    a += "We connect you with up to 3 certified firms, and they contact you directly."

    if n_local == 1:
        loc = f"1 PA DEP-certified radon firm lists a business address in {name}"
        loc += ", and it installs mitigation systems." if n_local_fix else "."
    elif n_local == 0:
        loc = f"No PA DEP-certified radon firm lists a business address in {name}."
    else:
        loc = f"{n_local} PA DEP-certified radon firms list a business address in {name}"
        loc += f", and {n_local_fix} of them install mitigation systems." if n_local_fix else "."
    if n_cty_more is not None:
        loc += f" Radon Roster lists {n_cty_more} more elsewhere in {cty} County"
        loc += f" and {n_nb} mitigation firms in neighboring counties." if n_nb is not None else "."
    cert = ("Pennsylvania requires anyone who tests for radon, installs mitigation systems or analyzes radon samples "
            "for the public to be certified by PA DEP and to show a current DEP photo ID card on request. "
            "Every pro listed here comes from DEP's certification lists, with the certification number shown.")
    steps = ["Ask for the DEP cert ID and match it to the listing.",
             "Get at least two written quotes for mitigation if your result is high.",
             "Retest after any mitigation system is installed."]
    quote = f"/quotes/?county={cslug}"

    facts = []
    if pct is not None:
        facts.append(("Basement tests at or above 4 pCi/L", f"{name}: {pct:.0f}%" + (f" · {cty} County: {cpct:.0f}%" if cpct is not None else "") + " · Pennsylvania: 37%"))
    if median is not None:
        facts.append(("Median result", f"{median} pCi/L"))
    if tests:
        facts.append(("Tests on record", f"{tests:,}"))
    facts_html = "".join(f"<li><strong>{e(k)}:</strong> {e(v)}</li>" for k, v in facts)
    html_block = f'''<section class="band" id="radon-testing-in-city"><div class="wrap lcopy">
<h2 id="radon-testing-{e(slug)}">{e(q)}</h2>
<p><strong>{e(a)}</strong></p>
<ul>{facts_html}</ul>
<h3>Who does radon testing in {e(name)}?</h3>
<p>{e(loc)} Certified pros often travel, so ask whether a firm covers your street.</p>
<h3>Does a radon tester in Pennsylvania have to be certified?</h3>
<p>{e(cert)} You can check a firm in the <a href="{e(DEP_DIR)}" rel="noopener">PA DEP Radon Services Directory</a> (<a href="{CH240}" rel="noopener">25 Pa. Code Chapter 240</a>).</p>
<h3>What should I check before hiring?</h3>
<ul>{"".join(f"<li>{e(x)}</li>" for x in steps)}</ul>
{f"<p>{e(cost_txt)}</p>" if cost_txt else ""}
<p><a class="btn" href="{e(quote)}">Get free quotes</a></p>
<p>Tell us what you need. We connect you with up to 3 certified firms near {e(name)}, and they contact you directly. Learn more about <a href="/radon-testing-pennsylvania/">radon testing in Pennsylvania</a>, <a href="/free-radon-test-kit-pennsylvania/">free test kits</a> or the <a href="/pa/city/{e(slug)}/radon-guide/">{e(name)} radon hiring guide</a>.</p>
<p class="srcs">Sources: <a href="{e(DEP_TESTS)}" rel="noopener">PA DEP Radon Test Results</a> · <a href="{e(EPA_ACTION)}" rel="noopener">EPA action level</a> · PA DEP certification lists dated 10/01/2026</p>
</div></section>'''
    md = [f"## {q}", "", a, ""]
    md += [f"- **{k}:** {v}" for k, v in facts]
    md += ["", f"### Who does radon testing in {name}?", "", loc + " Certified pros often travel, so ask whether a firm covers your street.", "",
           "### Does a radon tester in Pennsylvania have to be certified?", "",
           cert + f" You can check a firm in the [PA DEP Radon Services Directory]({DEP_DIR}) ([25 Pa. Code Chapter 240]({CH240})).", "",
           "### What should I check before hiring?", ""] + [f"- {x}" for x in steps] + [""]
    if cost_txt:
        md += [cost_txt, ""]
    md += [f"[Get free quotes](https://radonroster.com{quote})", "",
           f"Tell us what you need. We connect you with up to 3 certified firms near {name}, and they contact you directly. Learn more about [radon testing in Pennsylvania](https://radonroster.com/radon-testing-pennsylvania/), [free test kits](https://radonroster.com/free-radon-test-kit-pennsylvania/) or the [{name} radon hiring guide](https://radonroster.com/pa/city/{slug}/radon-guide/).", "",
           f"Sources: [PA DEP Radon Test Results]({DEP_TESTS}) · [EPA action level]({EPA_ACTION}) · PA DEP certification lists dated 10/01/2026", ""]
    return q, a, html_block, "\n".join(md)


def write_city_query_md():
    for slug in CITY_QUERY_PAGES:
        c = CITIES.get(slug)
        path = P("pa", "city", f"{slug}.md")
        if not c or not os.path.exists(path):
            continue
        q, a, _h, md = city_query_answer(slug, c)
        s = read(path)
        s = re.sub(r"\n## " + re.escape(q) + r"\n.*?(?=\n## |\Z)", "\n", s, flags=re.S)
        anchor = "\n## Which cities near"
        i = s.find(anchor)
        if i < 0:
            s = s.rstrip("\n") + "\n\n" + md
        else:
            s = s[:i] + "\n" + md + s[i:]
        write(path, s)


# ---------------------------------------------------------------- guide upgrades (2026-12-23)
SITE = "https://radonroster.com"
UPGRADE_DATE = "2026-12-23"
FIRM_GUIDE_LINKS = [
    ("/testing-vs-mitigation/", "Testing vs. mitigation", "Which one you need, and in what order"),
    ("/radon-mitigation-cost/", "Radon mitigation cost", "What PA homeowners pay, and what drives the price"),
    ("/free-radon-test-kit-pennsylvania/", "Free radon test kits in PA", "Who qualifies and how to order"),
    ("/guides/", "All radon guides", "Testing, mitigation, costs and selling a home"),
]


def firm_guide_links():
    """Compact in-body guide links on firm pages, under the firm details and beside the quote card."""
    lis = "".join(
        f'<li style="margin:0"><a class="link" href="{u}" style="display:block;padding:10px 0;min-height:44px">'
        f'<b>{e(t)}</b><br><span class="mute" style="font-size:.88rem">{e(d)}</span></a></li>'
        for u, t, d in FIRM_GUIDE_LINKS)
    return (f'<section class="fsec" id="helpful-guides"><h2>Helpful homeowner guides</h2>'
            f'<ul style="list-style:none;margin:0;padding:0;display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,220px),1fr));gap:0 24px">{lis}</ul></section>')


def _ld(obj):
    return '<script type="application/ld+json">' + json.dumps(obj, ensure_ascii=False) + "</script>"


def _drop_ld(h, pred):
    def keep(m):
        try:
            d = json.loads(m.group(1))
        except Exception:
            return m.group(0)
        return "" if isinstance(d, dict) and pred(d) else m.group(0)
    return re.sub(r'<script type="application/ld\+json">(.*?)</script>', keep, h, flags=re.S)


def upgrade_guides_index():
    """/guides/: add CollectionPage + ItemList + BreadcrumbList JSON-LD built from the guide links on the page."""
    path = P("guides", "index.html")
    s = read(path)
    m = re.search(r"<main[^>]*>(.*?)</main>", s, re.S)
    inner = m.group(1)
    items, seen = [], set()
    for u, title in re.findall(r"<a class='card' href='([^']+)'><h2[^>]*>(.*?)</h2>", inner):
        items.append((u, html.unescape(strip_tags(title))))
        seen.add(u)
    for u, title in re.findall(r"<li><a href='(/pa/city/[^']+/radon-guide/)'>(.*?)</a></li>", inner):
        if u not in seen:
            items.append((u, html.unescape(strip_tags(title)) + " radon hiring guide"))
    url = SITE + "/guides/"
    title = html.unescape(re.search(r"<title>(.*?)</title>", s, re.S).group(1))
    desc = html.unescape(re.search(r'<meta name="description" content="([^"]*)"', s).group(1))
    graph = {"@context": "https://schema.org", "@graph": [
        {"@type": "CollectionPage", "@id": url + "#collection", "url": url, "name": title, "description": desc,
         "inLanguage": "en-US", "isPartOf": {"@type": "WebSite", "@id": SITE + "/#website", "name": "Radon Roster", "url": SITE + "/"},
         "breadcrumb": {"@id": url + "#breadcrumb"}, "mainEntity": {"@id": url + "#guides"}},
        {"@type": "ItemList", "@id": url + "#guides", "name": "Radon guides for Pennsylvania homeowners", "numberOfItems": len(items),
         "itemListElement": [{"@type": "ListItem", "position": i + 1, "name": n, "url": SITE + u} for i, (u, n) in enumerate(items)]},
        {"@type": "BreadcrumbList", "@id": url + "#breadcrumb", "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "Radon Roster", "item": SITE + "/"},
            {"@type": "ListItem", "position": 2, "name": "Guides", "item": url}]},
    ]}
    h, body = s[: s.find("<body")], s[s.find("<body"):]
    h = _drop_ld(h, lambda d: "@graph" in d or d.get("@type") in ("CollectionPage", "ItemList", "BreadcrumbList"))
    h = h.replace("</head>", _ld(graph) + "</head>")
    write(path, h + body)
    return len(items)


def _guide(slug, ext):
    return read(P("tools", "redesign", "guides", f"{slug}.{ext}"))


def _guide_slugs():
    root = P("tools", "redesign", "guides")
    return sorted(os.path.relpath(os.path.join(d, f), root)[:-5].replace(os.sep, "/") for d, _, fs in os.walk(root) for f in fs if f.endswith(".json"))


EDITORIAL = {s: json.loads(_guide(s, "json")) for s in _guide_slugs()}


def _us(s):
    """British -> US spelling, leaving URLs and filenames alone."""
    return re.sub(r"(?<![-/\w])([Ll])icence(?!-data)", r"\1icense", s)


def upgrade_editorial_guides():
    """Editorial guide bodies and .md twins from tools/redesign/guides/, styled by /assets/guide.css."""
    for slug, g in EDITORIAL.items():
        path = P(*slug.split("/"), "index.html")
        s = read(path)
        a, z = s.index("<main"), s.index("</main>") + len("</main>")
        s = s[:a] + '<main id="main" class="legacy">' + _guide(slug, "html") + "</main>" + s[z:]
        h, body = s[: s.find("<body")], _us(s[s.find("<body"):])
        h = _us(_drop_ld(h, lambda d: d.get("@type") == "FAQPage"))
        if g["faq"]:
            h = h.replace("</head>", faq_jsonld(g["faq"]) + "</head>")
        h = re.sub(r'("dateModified":\s*")[0-9-]+(")', r"\g<1>" + g["date"] + r"\g<2>", h)
        h = re.sub(r'("@type":\s*"Article",\s*"headline":\s*")[^"]*', lambda m: m.group(1) + g["headline"], h)
        if g.get("desc"):
            h = re.sub(r'(<meta (?:name|property)="(?:og:|twitter:)?description" content=")[^"]*', lambda m: m.group(1) + html.escape(g["desc"], quote=True), h)
        h = h.replace('<link rel="stylesheet" href="/assets/guide.css">', "").replace("</head>", '<link rel="stylesheet" href="/assets/guide.css"></head>')
        write(path, h + body)
        write(P(*(slug + ".md").split("/")), _guide(slug, "md"))


def update_sitemap_lastmod():
    path = P("sitemap.xml")
    s = read(path)
    urls = [SITE + "/guides/"] + [f"{SITE}/pa/firms/{f['slug']}/" for f in FIRMS.values()]
    for u in urls:
        s = re.sub(r"(<loc>" + re.escape(u) + r"</loc><lastmod>)[0-9-]+(</lastmod>)", r"\g<1>" + UPGRADE_DATE + r"\g<2>", s)
    for slug, g in EDITORIAL.items():
        s, n = re.subn(r"(<loc>" + re.escape(f"{SITE}/{slug}/") + r"</loc><lastmod>)[0-9-]+(</lastmod>)", r"\g<1>" + g["date"] + r"\g<2>", s)
        assert n == 1, slug
    write(path, s)


def update_llms():
    note_guides = ": index of Radon Roster's radon guides for Pennsylvania homeowners, including testing, mitigation, costs, free test kits, real estate disclosure and local city hiring guides"
    for name in ("llms.txt", "llms-full.txt"):
        path = P(name)
        s = read(path)
        for u, note in [(f"{SITE}/{k}/", ": " + g["llms"]) for k, g in EDITORIAL.items() if g["llms"]] + [(SITE + "/guides/", note_guides)]:
            s = re.sub(r"(\n- \[[^\]]+\]\(" + re.escape(u) + r"\))(?::[^\n]*)?\n", lambda m: m.group(1) + note + "\n", s, count=1)
        write(path, s)


def upgrade_guides():
    n = upgrade_guides_index()
    upgrade_editorial_guides()
    update_sitemap_lastmod()
    update_llms()
    return n


def phone_tel(phone):
    digits = re.sub(r"\D", "", phone or "")
    if len(digits) == 10:
        return "+1" + digits
    if len(digits) == 11 and digits.startswith("1"):
        return "+" + digits
    return digits


def claimed_contact_html(f):
    rows = []
    if f.get("website"):
        host = re.sub(r"^https?://", "", f["website"]).rstrip("/")
        rows.append(f'<dt>Website</dt><dd><a class="link" href="{e(f["website"])}" rel="noopener">{e(host)}</a></dd>')
    if f.get("phone"):
        rows.append(f'<dt>Phone</dt><dd><a class="link" href="tel:{e(phone_tel(f["phone"]))}">{e(f["phone"])}</a></dd>')
    if f.get("email"):
        rows.append(f'<dt>Email</dt><dd><a class="link" href="mailto:{e(f["email"])}">{e(f["email"])}</a></dd>')
    if f.get("service_area") and not f.get("hide_street"):
        rows.append(f'<dt>Service area</dt><dd>{e(f["service_area"])}</dd>')
    if not rows:
        return ""
    return f'<section class="fsec"><h2>Contact</h2><dl class="kv">{"".join(rows)}</dl></section>'


def claimed_firm_title(f):
    kind_bits = []
    has = set(f["services"])
    if "testing" in has and "mitigation" in has:
        kind_bits.append("Radon Tester/Mitigator")
    elif "mitigation" in has:
        kind_bits.append("Radon Mitigator")
    elif "testing" in has:
        kind_bits.append("Radon Tester")
    role = kind_bits[0] if kind_bits else "Radon Pro"
    place = public_place(f)
    if f.get("hide_street") and f.get("service_area"):
        return f'{f["name"]}: {role} serving {place}'
    return f'{f["name"]}: {role} in {place}'


def claimed_firm_description(f):
    services = []
    if "mitigation" in f["services"]:
        services.append("mitigation")
    if "testing" in f["services"]:
        services.append("testing")
    svc = " and ".join(services) if services else "radon services"
    return (f'{f["name"]} ({public_place(f)}) is on PA DEP\'s certified radon list for {svc}. '
            f'See DEP cert IDs, website and contacts, or request a free quote.')


def set_head_text(head_html, title, description):
    title_e, desc_e = html.escape(title, quote=True), html.escape(description, quote=True)
    head_html = re.sub(r"<title>.*?</title>", f"<title>{title_e}</title>", head_html, count=1, flags=re.S)
    head_html = re.sub(r'(<meta (?:name="description"|property="og:description"|name="twitter:description") content=")[^"]*"',
                       lambda m: m.group(1) + desc_e + '"', head_html)
    head_html = re.sub(r'(<meta (?:property="og:title"|name="twitter:title") content=")[^"]*"',
                       lambda m: m.group(1) + title_e + '"', head_html)
    return head_html


def refresh_claimed_firm_head(path, f):
    if not f.get("claim") or not os.path.exists(path):
        return
    s = read(path)
    cut = s.find("<body")
    if cut < 0:
        return
    head_html, rest = s[:cut], s[cut:]
    head_html = set_head_text(head_html, claimed_firm_title(f), claimed_firm_description(f))
    write(path, head_html + rest)


def firm_page_url(f):
    return "https://radonroster.com/pa/firms/" + f["slug"] + "/"


def patch_claimed_ld(obj, lookup):
    if isinstance(obj, list):
        return [patch_claimed_ld(x, lookup) for x in obj]
    if not isinstance(obj, dict):
        return obj
    obj = {k: patch_claimed_ld(v, lookup) for k, v in obj.items()}
    url = (obj.get("url") or obj.get("item") or "")
    if isinstance(url, str):
        f = lookup.get(url.rstrip("/") + "/")
    else:
        f = None
    if f and obj.get("@type") == "LocalBusiness":
        obj["name"] = f["name"]
        if f.get("dep_display_name") and f["dep_display_name"] != f["name"]:
            obj["alternateName"] = [f["dep_display_name"], f.get("legal_name") or f["dep_display_name"]]
        if f.get("hide_street"):
            addr = dict(obj.get("address") or {"@type": "PostalAddress"})
            addr.pop("streetAddress", None)
            addr["@type"] = "PostalAddress"
            addr["addressRegion"] = addr.get("addressRegion") or f.get("state") or "PA"
            addr["addressCountry"] = addr.get("addressCountry") or "US"
            if f.get("service_area"):
                addr.pop("addressLocality", None)
            obj["address"] = addr
            if f.get("service_area"):
                obj["areaServed"] = {"@type": "AdministrativeArea", "name": f["service_area"]}
        if f.get("website"):
            obj["sameAs"] = f["website"]
        if f.get("phone"):
            obj["telephone"] = f["phone"]
        if f.get("email"):
            obj["email"] = f["email"]
        if obj.get("description") and f.get("hide_street"):
            obj["description"] = claimed_firm_description(f)
    if f and obj.get("@type") == "ListItem" and obj.get("name") and "/pa/firms/" in str(obj.get("item") or ""):
        obj["name"] = f["name"]
    if obj.get("@type") == "BreadcrumbList":
        items = obj.get("itemListElement") or []
        if items:
            last = items[-1]
            item_url = last.get("item") if isinstance(last, dict) else ""
            bf = lookup.get(str(item_url).rstrip("/") + "/")
            if bf:
                last["name"] = bf["name"]
    return obj


def apply_claimed_jsonld():
    lookup = {firm_page_url(f): f for f in FIRMS.values() if f.get("claim")}
    if not lookup:
        return 0
    n = 0
    for path in glob.glob(P("**", "index.html"), recursive=True):
        if "/tools/" in path or "/node_modules/" in path:
            continue
        s = read(path)
        if "application/ld+json" not in s:
            continue
        if not any(f["slug"] in s or firm_page_url(f) in s for f in lookup.values()):
            continue
        changed = False

        def repl(m):
            nonlocal changed
            try:
                data = json.loads(m.group(1))
            except Exception:
                return m.group(0)
            patched = patch_claimed_ld(data, lookup)
            if patched != data:
                changed = True
                return '<script type="application/ld+json">' + json.dumps(patched, ensure_ascii=False) + "</script>"
            return m.group(0)

        out = re.sub(r'<script type="application/ld\+json">(.*?)</script>', repl, s, flags=re.S)
        if changed:
            write(path, out)
            n += 1
    return n


def write_claimed_firm_md(f):
    path = P("pa", "firms", f["slug"] + ".md")
    if not os.path.exists(path):
        return
    title = claimed_firm_title(f)
    desc = claimed_firm_description(f)
    svc = ", ".join(x.capitalize() if x != "lab" else "Lab" for x in f["services"])
    lines = [
        "---",
        f'title: "{title}"',
        f'description: "{desc}"',
        f"canonical: {firm_page_url(f)}",
        "---",
        "",
        f"# {f['name']}",
        "",
        f"Listed by PA DEP as {f['legal_name']}",
        "",
    ]
    old = read(path)
    google = re.search(r"^Listed on Google as .+$", old, re.M)
    if google:
        lines += [google.group(0), ""]
    elif f.get("name"):
        lines += [f"Listed on Google as {f['name']}", ""]
    n_people = len(f.get("people") or [])
    people_bit = f"{n_people} certified person" if n_people == 1 else f"{n_people} certified people"
    county_bit = f" · {f['county']} County" if f.get("county") else ""
    lines += [
        f"✓ PA DEP certified · {svc}",
        "",
        f"{public_place(f)}{county_bit} · {people_bit}",
        "",
        f"[Get a quote](https://radonroster.com/quotes/?firm={f['id']}): your request goes to {f['name']} and up to 2 other nearby certified pros.",
        "",
    ]
    # Keep the existing Google rating and review block unchanged.
    m = re.search(r"## Google rating\n.*?(?=\n## )", old, re.S)
    if m:
        lines += [m.group(0).rstrip(), ""]
    lines += ["## Contact", ""]
    if f.get("website"):
        lines.append(f"* Website: {f['website']}")
    if f.get("phone"):
        lines.append(f"* Phone: {f['phone']}")
    if f.get("email"):
        lines.append(f"* Email: {f['email']}")
    if f.get("service_area"):
        lines.append(f"* Service area: {f['service_area']}")
    lines.append("")
    cert = re.search(r"## PA DEP certification\n.*", old, re.S)
    if cert:
        cert_txt = cert.group(0)
        if f.get("hide_street") and f.get("address"):
            cert_txt = cert_txt.replace(f"* Address: {f['address']}", f"* Service area: {f['service_area']}")
        lines.append(cert_txt.rstrip())
        lines.append("")
    write(path, "\n".join(lines).rstrip() + "\n")


def patch_claim_mentions(text, f):
    slug_url = f"/pa/firms/{f['slug']}/"
    abs_url = firm_page_url(f)
    old_names = [n for n in dict.fromkeys([
        f.get("dep_display_name"), f.get("legal_name"), f.get("raw_name"), "Seymour Levine", "Levine, Seymour"
    ]) if n]
    if f.get("hide_street") and f.get("address"):
        text = text.replace(f"* Address: {f['address']}", f"* Service area: {f['service_area']}")
        text = text.replace(f"* {f['address']}", f"* {f['service_area']}")
        text = re.sub(r"#### Address\n\n\* " + re.escape(f["service_area"]),
                      "#### Service area\n\n* " + f["service_area"], text)
        text = text.replace(f["address"], f["service_area"])
    for old in old_names:
        text = text.replace(f"[{old}]({abs_url})", f"[{f['name']}]({abs_url})")
        text = text.replace(f"[{old}]({slug_url})", f"[{f['name']}]({slug_url})")
        text = text.replace(f">{old}</a>", f">{f['name']}</a>")
        text = text.replace(f"### {old}\n", f"### {f['name']}\n")
    if f.get("hide_street") and f.get("city"):
        text = re.sub(
            r"(### \[" + re.escape(f["name"]) + r"\]\(" + re.escape(abs_url) + r"\)\n)" + re.escape(f["city"]),
            r"\1" + f["service_area"],
            text,
        )
        text = re.sub(
            r"(### " + re.escape(f["name"]) + r"\n(?:.*\n){0,6}?)" + re.escape(f["city"]) + r"(1 certified person)",
            r"\1" + f["service_area"] + r" · \2",
            text,
        )
        text = text.replace(f["service_area"] + "1 certified person", f["service_area"] + " · 1 certified person")
        text = text.replace(
            f'<a href="{slug_url}">{f["name"]}</a> <span class="muted">{f["city"]} ·',
            f'<a href="{slug_url}">{f["name"]}</a> <span class="muted">{f["service_area"]} ·',
        )
        text = text.replace(
            f"]({abs_url}) | Both | {f['city']} |",
            f"]({abs_url}) | Both | {f['service_area']} |",
        )
        text = text.replace(
            f'href="{slug_url}">{f["name"]}</a></th><td data-l="Certified for">Both</td><td data-l="Based in">{f["city"]}</td>',
            f'href="{slug_url}">{f["name"]}</a></th><td data-l="Certified for">Both</td><td data-l="Based in">{f["service_area"]}</td>',
        )
        text = text.replace(
            f"]({abs_url}): Radon mitigation, Radon testing; {f['city']}, PA",
            f"]({abs_url}): Radon mitigation, Radon testing; {f['service_area']}",
        )
        text = text.replace(
            f"* [{f.get('dep_display_name') or f['name']}]({abs_url}) {f['city']} ·",
            f"* [{f['name']}]({abs_url}) {f['service_area']} ·",
        )
        text = text.replace(
            f"* [{f['name']}]({abs_url}) {f['city']} ·",
            f"* [{f['name']}]({abs_url}) {f['service_area']} ·",
        )
    return text


def publish_claims():
    claimed = [f for f in FIRMS.values() if f.get("claim")]
    if not claimed:
        return
    for f in claimed:
        write_claimed_firm_md(f)
    paths = (
        glob.glob(P("pa", "**", "*.md"), recursive=True)
        + glob.glob(P("pa", "**", "index.html"), recursive=True)
        + glob.glob(P("tools", "redesign", "guides", "**", "*.*"), recursive=True)
        + [P("llms-full.txt"), P("llms.txt"), P("pa", "firms.md"), P("pa", "firms", "index.html")]
    )
    seen = set()
    for path in paths:
        if path in seen or not os.path.isfile(path):
            continue
        seen.add(path)
        s = read(path)
        out = s
        for f in claimed:
            out = patch_claim_mentions(out, f)
        if out != s:
            write(path, out)
    apply_claimed_jsonld()
    # Keep the claimed firm URL, but refresh lastmod.
    sm = P("sitemap.xml")
    if os.path.exists(sm):
        s = read(sm)
        for f in claimed:
            s = re.sub(
                r"(<loc>" + re.escape(firm_page_url(f)) + r"</loc><lastmod>)[0-9-]+(</lastmod>)",
                r"\g<1>2026-12-26\g<2>",
                s,
            )
        write(sm, s)


# ---------------------------------------------------------------- firm pages
def person_name(n):
    if "," in n:
        parts = [x.strip() for x in n.split(",") if x.strip()]
        suf = [x for x in parts[1:] if x.lower().rstrip(".") in ("jr", "sr", "ii", "iii", "iv")]
        rest = [x for x in parts[1:] if x not in suf]
        n = " ".join(rest + [parts[0]] + [s.upper() if s.lower().startswith("i") else s for s in suf])
    return n


def build_firms():
    for fid, f in FIRMS.items():
        path = P("pa", "firms", f["slug"], "index.html")
        if not os.path.exists(path):
            continue
        has = set(f["services"])
        place = public_place(f)
        meta = [rating(f, long=True) if f.get("rating") else '<span class="mute">No Google reviews yet</span>', e(place)]
        if f.get("county"):
            meta.append(f'<a href="/pa/county/{f["county_slug"]}/">{e(f["county"])} County</a>')
        crumbs = '<a href="/">Pennsylvania</a><span>›</span>' + (f'<a href="/pa/county/{f["county_slug"]}/">{e(f["county"])} County</a><span>›</span>' if f.get("county") else "") + f'<span aria-current="page">{e(f["name"])}</span>'

        svc = "".join(f'<span>{ic("check", 18)}{lab}</span>' if key in has else f'<span class="no">{lab}</span>'
                      for key, lab in (("testing", "Radon testing"), ("mitigation", "Mitigation systems"), ("lab", "Lab analysis")) if key in has or key != "lab")
        lic = f'''<div class="license">{EL.format(cls=" lg")}<p class="k">PA DEP certified</p><h3>{e(f["legal_name"])}</h3>
<div class="svc">{svc}</div>
<div class="ids">{"".join(f'<span>{e(x)}</span>' for x in f["ids"])}</div>
<a class="ver" href="{DEP_DIR}" rel="noopener">Check these numbers with PA DEP</a>{dep_source_line(f)}<p class="mute">DEP doesn't publish expiry dates.</p></div>'''

        sections = []
        if f.get("rating"):
            revs = "".join(f'<div class="rev"><div class="who"><i>{e(initials(q["who"]))}</i><span>{e(q["who"])}<small>{e(q["ago"])} · Google</small></span></div><p>{e(q["text"])}</p></div>' for q in f["quotes"][:4])
            link = f'<p style="margin-top:20px"><a class="more" href="{e(f["maps"])}" rel="nofollow noopener">Read all {f["reviews"]:,} reviews on Google {ic("ext", 15)}</a></p>' if f.get("maps") else ""
            sections.append(f'''<section class="fsec" id="reviews"><div class="rsum"><b class="num">{f["rating"]:.1f}</b><div class="s"><span class="stars" aria-hidden="true">★★★★★</span><span>{f["reviews"]:,} Google review{"s" if f["reviews"] != 1 else ""}</span></div></div>
{('<div class="revs">' + revs + '</div>') if revs else ''}{link}
<p class="mute" style="margin-top:16px;font-size:.82rem">Ratings from Google as of {RATING_DATE}. They don't affect who gets quote requests.</p></section>''')
        if f["people"]:
            ppl = "".join(f'<div class="person"><i>{e(initials(person_name(n)))}</i><span>{e(person_name(n))}<small class="mono">{e(c)}</small></span></div>' for n, c in f["people"])
            sections.append(f'<section class="fsec"><h2>Certified people</h2><div class="people">{ppl}</div></section>')
        sections.append(f'<section class="fsec" id="certificate"><h2>Certification</h2>{lic}</section>')
        if f.get("hide_street"):
            kv = f'<dt>Service area</dt><dd>{e(f["service_area"])}</dd>' if f.get("service_area") else ""
        else:
            kv = f'<dt>Address</dt><dd>{e(f["address"])}</dd>' if f["address"] else ""
        if f.get("county"):
            kv += f'<dt>County</dt><dd><a class="link" href="/pa/county/{f["county_slug"]}/">{e(f["county"])} County</a></dd>'
        sections.append(f'<section class="fsec"><h2>Location</h2><dl class="kv">{kv}</dl></section>')
        contact = claimed_contact_html(f)
        if contact:
            sections.append(contact)
        if f.get("claim"):
            sections.append(f'<section class="fsec"><div class="own"><p><b>Need to correct this listing?</b> Claimed details can be updated after we check them against the PA DEP record.</p><a class="btn quiet" href="/claim-listing/?firm={fid}">Correct this listing</a></div></section>')
        else:
            sections.append(f'<section class="fsec"><div class="own"><p><b>Is this your business?</b> Add your website, service area and photos for free.</p><a class="btn quiet" href="/claim-listing/?firm={fid}">Claim this listing</a></div></section>')
        sections.append(firm_guide_links())

        more = ""
        if f.get("county"):
            peers = [x for x in sort_firms(dedupe(COUNTIES.get(f["county_slug"], {}).get("firms", []))) if x["id"] != fid][:3]
            if peers:
                more = (f'<section class="band"><div class="wrap"><div class="sec-h"><h2>More pros in {e(f["county"])} County</h2>'
                        f'<a class="more" href="/pa/county/{f["county_slug"]}/">See all</a></div><div class="cards three">'
                        + "".join(firm_card(x, here_county=f["county_slug"]) for x in peers) + "</div></div></section>")

        q = f"/quotes/?firm={fid}"
        svc_bits = "".join(f'<span class="ok">{ic("check", 15)}{lab}</span>' if key in has else f'<span class="no">{lab}</span>'
                           for key, lab in (("testing", "Testing"), ("mitigation", "Mitigation"), ("lab", "Lab analysis")) if key in has or key != "lab")
        more_ids = f' <span class="mute">+{len(f["ids"]) - 1} more</span>' if len(f["ids"]) > 1 else ""
        certstrip = (f'<div class="certstrip">{EL.format(cls="")}<b>PA DEP certified</b>{svc_bits}'
                     f'<span class="mono">{e(f["ids"][0]) if f["ids"] else ""}</span>{more_ids}<a class="link" href="#certificate">Details</a></div>')
        dba_line = ""
        if f.get("claim") and f.get("dep_display_name") and f["dep_display_name"] != f["name"]:
            dba_line = f'<p class="mute" style="margin:8px 0 0">PA DEP listing: {e(f["dep_display_name"])}</p>'
        body = f'''<main id="main"><div class="wrap">
<section class="fhead"><nav class="crumbs" aria-label="Breadcrumb">{crumbs}</nav><h1>{e(f["name"])}</h1>{dba_line}
<div class="meta">{'<span class="dot">·</span>'.join(meta)}</div>
{certstrip}</section>
<div class="fbody"><div>{"".join(sections)}</div>
<div class="side">{ask_card(f"Get a quote from {f['name']}", f"We connect you with {e(f['name'])} and up to 2 other certified pros nearby. They contact you directly.", q, "Request a quote")}</div></div>
</div>{more}</main>'''
        refresh_claimed_firm_head(path, f)
        page(path, body, "", mobile_bar(f["name"], "Free · no obligation", q, "Request a quote"))


# ---------------------------------------------------------------- quotes
def build_quotes():
    path = P("quotes", "index.html")
    counties = json.dumps({k: c["name"] for k, c in sorted(COUNTIES.items())}, separators=(",", ":"))
    firms = json.dumps({k: f["name"] for k, f in FIRMS.items()}, separators=(",", ":"))
    opt = lambda val, icon, b, small, req="": (f'<label class="opt"><input type="radio" name="need" value="{val}"{req}><span class="ic">{ic(icon, 22)}</span>'
                                               f'<span><b>{b}</b><small>{small}</small></span></label>')
    body = f'''<main id="main"><div class="wrap qpage">
<div>
<div class="qintro"><h1>Get free quotes from up to 3 certified radon pros</h1>
<p>Tell us what you need and where. We connect you with up to 3 Pennsylvania DEP-certified firms that offer that service. You see their names on the next screen. They contact you directly. It's free, and there's no obligation to hire.</p></div>
<form class="qflow" method="post" action="https://leads.radonroster.com/api/lead" data-lead novalidate>
<div class="qbar" aria-hidden="true"><span id="qbar"></span></div>
<p class="firmnote lf-firm" hidden></p>
<fieldset class="qstep on" data-step="1"><legend tabindex="-1">What do you need?</legend>
<p class="lead">We only connect you with pros certified for that service.</p>
<div class="opts">
{opt("test", "test", "Test my home", "A certified tester measures your radon, usually over 2 to 4 days.", " required")}
{opt("mitigation", "fix", "Fix high radon", "A certified mitigator installs a system.")}
{opt("result", "result", "Help with a test result", "Tell us your number and we'll connect you with the right pros.")}
{opt("kit", "kit", "A mail-in test kit", "From a DEP-certified lab.")}
</div>
<div class="lvlbox" id="lf-lvl" hidden><label class="f" for="g-level">Your result <span class="mute">(optional)</span></label>
<input class="in num" id="g-level" name="level" type="number" step="any" min="0" max="2000" inputmode="decimal" placeholder="pCi/L"><p class="hint" id="levelhint">At 4 pCi/L or more, we connect you with mitigators. Under 4, with testers.</p></div>
</fieldset>

<fieldset class="qstep" data-step="2"><legend tabindex="-1">Where's the home?</legend>
<p class="lead">We'll start with certified pros closest to you.</p>
<div class="fld"><label class="f" for="g-zip">ZIP code</label><input class="in lf-zip num" id="g-zip" name="zip" inputmode="numeric" pattern="[0-9]{{5}}" maxlength="5" autocomplete="postal-code" required placeholder="e.g. 15213"><p class="hint" id="ziphint"></p></div>
<input type="hidden" name="county" id="g-county" value="">
</fieldset>

<fieldset class="qstep" data-step="3"><legend tabindex="-1">How should pros reach you?</legend>
<p class="lead">Email or phone is fine. We don't call or text you.</p>
<div class="fld"><label class="f" for="g-name">Your name</label><input class="in" id="g-name" name="name" autocomplete="name" required minlength="2" maxlength="100"></div>
<div class="pair"><div><label class="f" for="g-email">Email</label><input class="in" id="g-email" name="email" type="email" autocomplete="email" maxlength="200" aria-describedby="contacthint"></div>
<div><label class="f" for="g-phone">Phone</label><input class="in" id="g-phone" name="phone" type="tel" autocomplete="tel" maxlength="30" aria-describedby="contacthint"></div></div>
<p class="hint err" id="contacthint" aria-live="polite"></p>
<div class="fld"><label class="f" for="g-msg">Anything pros should know? <span class="mute">(optional)</span></label><textarea class="in" id="g-msg" name="message" rows="2" maxlength="1000" placeholder="Timing, a closing date, your test result…"></textarea></div>
<div class="hp" aria-hidden="true"><label for="g-web">Leave this empty</label><input id="g-web" name="website" tabindex="-1" autocomplete="off"></div>
<input type="hidden" name="firm" value=""><input type="hidden" name="source" value=""><input type="hidden" name="idem" value="">
<label class="consent" for="g-ok"><input id="g-ok" name="consent" type="checkbox" required><span>Send my name, contact details and request to up to 3 PA DEP-certified radon firms near me so they can contact me by email or phone. I don't have to hire anyone. <a href="/privacy/">Privacy policy</a></span></label>
<label class="consent" for="g-mk"><input id="g-mk" name="marketing_opt_in" type="checkbox" value="true"><span>Also send me occasional radon tips from Radon Roster (optional).</span></label>
<div class="cf-turnstile" data-sitekey="0x4AAAAAAFVkzf_vPzU_ltim" data-size="flexible" style="margin-top:20px"></div>
<p class="lf-out" role="status" aria-live="polite"></p>
</fieldset>

<div class="qnav"><button type="button" class="back qback" hidden>Back</button><span></span>
<button type="button" class="btn lg qnext">Continue</button><button class="btn lg qsend" type="submit" hidden>Send request</button></div>
</form>
</div>
<aside><div class="summary" id="qpanel"><div class="guide"><img src="/assets/img/inspector-point.webp" alt="" width="713" height="960"><p>Three quick questions. We connect you with up to 3 certified pros near you, and they contact you directly.</p></div><h2>Your request</h2><div id="qsum"><p class="empty-s">Nothing yet.</p></div>
<ol class="nsteps"><li><span><b>We connect you with up to 3 certified pros</b>Nearest first, starting with your county. Pros can't pay to be picked.</span></li>
<li><span><b>You see who right away</b>Their names show on the next screen and in your email.</span></li>
<li><span><b>They contact you directly</b>Compare quotes and DEP numbers. You don't have to hire anyone.</span></li></ol></div>
<p class="mute" style="font-size:.84rem;margin-top:16px">Prefer to choose yourself? <a class="link" href="/pa/counties/">Browse pros by county</a>.</p></aside>
</div></main>
<script>window.RR_COUNTIES={counties};</script><script>window.RR_FIRMS={firms};</script>'''
    page(path, body, "")


# ---------------------------------------------------------------- everything else: new shell, old content
def inject_guide_question(inner, path):
    """Add a query-mirroring H2 to city radon guides, above the existing quick answer."""
    m = re.search(r"/pa/city/([^/]+)/radon-guide/", path.replace("\\", "/"))
    if not m or 'id="direct-answer"' in inner or "id='direct-answer'" in inner:
        return inner
    city = CITIES.get(m.group(1))
    if not city:
        return inner
    q = f"Is radon testing available in {city['name']}, PA?"
    h2 = f'<h2 id="direct-answer">{e(q)}</h2>'
    return re.sub(r"(<h1>[^<]*</h1>)", r"\1" + h2, inner, count=1, flags=re.S)


def reshell():
    done = 0
    rebuilt = {P("index.html"), P("quotes", "index.html")}
    rebuilt |= {P("pa", "county", s, "index.html") for s in COUNTIES} | {P("pa", "city", s, "index.html") for s in CITIES}
    rebuilt |= {P("pa", "firms", f["slug"], "index.html") for f in FIRMS.values()}
    for path in glob.glob(P("**", "index.html"), recursive=True) + [P("404.html")]:
        if path in rebuilt or "/node_modules/" in path or "/tools/" in path or not os.path.exists(path):
            continue
        s = read(path)
        m = re.search(r"<main[^>]*>(.*?)</main>", s, re.S)
        if not m:
            continue
        inner = m.group(1)
        inner = re.sub(r'<aside class="qsbar".*?</aside>', "", inner, flags=re.S)
        inner = inject_guide_question(inner, path)
        body = f'<main id="main" class="legacy">{inner}</main>'
        tail = "".join(re.findall(r"<script>.*?</script>", s[s.find("</main>"):], re.S))
        h = head(path)
        if "rr-legacy.css" not in h:
            h = h.replace('<link rel="stylesheet" href="/assets/rr.css">', '<link rel="stylesheet" href="/assets/rr.css"><link rel="stylesheet" href="/assets/rr-legacy.css">')
        legacy_js = "".join(f'<script src="/assets/{j}.js" defer></script>' for j in ("quote-flow", "trust") if f"/assets/{j}.js" in s and f'src="/assets/{j}.js" defer' not in h)
        write(path, h.replace("</head>", legacy_js + "</head>") + "<body>" + header() + body + footer() + tail + "</body></html>")
        done += 1
    return done


if __name__ == "__main__":
    build_home(); build_quotes(); build_counties(); build_cities(); build_firms()
    n = reshell()
    write_city_query_md()
    ng = upgrade_guides()
    publish_claims()
    print(f"built home, quotes, {len(COUNTIES)} counties, {len(CITIES)} cities, {len(FIRMS)} firms; new shell on {n} other pages; guides index JSON-LD lists {ng} guides")
