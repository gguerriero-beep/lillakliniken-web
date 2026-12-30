#!/usr/bin/env python3
"""Bygger lillakliniken.com som statiska HTML-filer.

Användning:
  python3 src/build.py                 -> bygger till public/ (för Cloudflare Pages)
  python3 src/build.py --preview DIR   -> bygger en förhandsvisning med relativa länkar

Allt innehåll finns i den här filen. Ändra texter, priser eller Kaddio-länkar här
och kör skriptet igen.
"""
import hashlib
import json
import os
import re
import shutil
import sys
from datetime import date

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
STATIC = os.path.join(ROOT, "src", "static")
SITE_URL = "https://www.lillakliniken.com"

# Brand logo (LPC brandkit), inlined so it follows the text colour (light/dark).
with open(os.path.join(STATIC, "..", "brand", "logo-horizontal.svg"), encoding="utf-8") as _f:
    LOGO_H = _f.read().strip()
with open(os.path.join(STATIC, "..", "brand", "logo-stacked.svg"), encoding="utf-8") as _f:
    LOGO_STACK = _f.read().strip()

SOCIAL = [
    ("Facebook", "https://www.facebook.com/Lillaklinikenpsykiatri",
     '<path d="M13.5 22v-8h2.7l.4-3.2h-3.1V8.8c0-.9.3-1.5 1.6-1.5h1.7V4.4c-.3 0-1.3-.1-2.4-.1-2.4 0-4 1.5-4 4.1v2.4H7.6V14h2.8v8z"/>'),
    ("Instagram", "https://www.instagram.com/lillaklinikenpsykiatri/",
     '<path d="M12 7.3A4.7 4.7 0 1 0 12 16.7 4.7 4.7 0 0 0 12 7.3zm0 7.7a3 3 0 1 1 0-6 3 3 0 0 1 0 6zm4.9-7.9a1.1 1.1 0 1 1-2.2 0 1.1 1.1 0 0 1 2.2 0zM12 3.6c2.7 0 3 0 4.1.1 2.7.1 4 1.4 4.1 4.1.1 1.1.1 1.4.1 4.1s0 3-.1 4.1c-.1 2.7-1.4 4-4.1 4.1-1.1.1-1.4.1-4.1.1s-3 0-4.1-.1c-2.7-.1-4-1.4-4.1-4.1C3.7 15 3.6 14.7 3.6 12s0-3 .1-4.1C3.8 5.2 5.1 3.9 7.8 3.8 9 3.7 9.3 3.6 12 3.6zM12 2C9.3 2 8.9 2 7.9 2.1 4.2 2.2 2.2 4.2 2.1 7.9 2 8.9 2 9.3 2 12s0 3.1.1 4.1c.2 3.6 2.1 5.6 5.8 5.8 1 .1 1.4.1 4.1.1s3.1 0 4.1-.1c3.6-.2 5.6-2.1 5.8-5.8.1-1 .1-1.4.1-4.1s0-3.1-.1-4.1c-.2-3.6-2.1-5.6-5.8-5.8C15.1 2 14.7 2 12 2z"/>'),
    ("LinkedIn", "https://www.linkedin.com/company/lillakliniken/",
     '<path d="M6.9 8.6H3.6V20h3.3zM5.3 3.5a1.9 1.9 0 1 0 0 3.8 1.9 1.9 0 0 0 0-3.8zM20.4 13.4c0-3.1-1.7-4.6-3.9-4.6-1.8 0-2.6 1-3 1.7V8.6h-3.3V20h3.3v-5.7c0-1.5.3-2.9 2.1-2.9s1.8 1.7 1.8 3V20h3.3z"/>'),
]


def social_links():
    return '<div class="social">' + "".join(
        f'<a href="{u}" rel="noopener" aria-label="{n}"><svg viewBox="0 0 24 24" aria-hidden="true">{p}</svg></a>'
        for n, u, p in SOCIAL) + "</div>"

# ---------------------------------------------------------------------------
# Kaddio – direktlänkar. Uppdatera här när behandlingsformerna byter namn.
# ---------------------------------------------------------------------------
K = "https://lillakliniken.kaddio.com"
# Nybesök som kan bokas utan inloggning: (Kaddio-tjänst, tid, pris, plats).
V60 = ("psykiater-nybesok-60-min-online", "60 min", "2 500 kr", "video")
V90 = ("psykiater-nybesok-90-min-online", "90 min", "3 500 kr", "video")
G90 = ("psykiater-nybesok-90-min-mottagning-goteborg", "90 min", "3 500 kr", "plats")


def book_url(doctor, visit):
    """Direkt till lediga tider: läkare och besök är redan valda på webbplatsen.
    selectonly=true gör att Kaddio hoppar över stegen Behandlare och Plats och
    glömmer tidigare val. static/js/menu.js lägger till dagens datum vid klick."""
    return f"{K}/booking/cal/{doctor}/{visit[0]}?selectonly=true"


# Receptförnyelse, återbesök och intyg visas i Kaddio bara för inloggade patienter.
# Länka därför till LOGIN, aldrig direkt till tjänsten (då visas bara nybesök).
LOGIN = K + "/login"
CONTACT_FORM = K + "/contact-us"
KDK = "https://lillaklinikendk.kaddio.com"   # dansk enhed (DKK)
DK_FIRST_60 = KDK + "/booking/cal/giuseppe-guerriero/psykiater-frste-konsultation-60-min-online?selectonly=true"
DK_FIRST_90 = KDK + "/booking/cal/giuseppe-guerriero/psykiater-frste-konsultation-90-min-online?selectonly=true"
# Danmark: False = ingen nye patienter (pause 2026-12-26 til 2026-12-30, genåbnet af Giuseppe).
DK_NYE_PATIENTER = True
DK_LOGIN = KDK + "/login"
DK_CONTACT_FORM = KDK + "/contact-us"

PHONE_DISPLAY = "070-448 02 40"
PHONE_TEL = "+46704480240"
EMAIL = "info@lillakliniken.com"
EMAIL_DK = "info@lillakliniken.dk"
ADDRESS = "Vändgatan 9, 416 44 Göteborg"
ORG = "GG KONSULT AB, org.nr 559338-1915"
UPDATED = date.today().isoformat()

MENU_ICON = ('<svg aria-hidden="true" width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" '
             'stroke-width="2" stroke-linecap="round"><path d="M4 7h16M4 12h16M4 17h16"/></svg>')
CHECK = '<svg aria-hidden="true" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"><path d="M5 12l5 5L20 7"/></svg>'


class Site:
    def __init__(self, out, preview=False):
        self.out = out
        self.preview = preview
        self.pages = []

    # Link helper: in live mode keep pretty absolute URLs, in preview make them relative.
    def href(self, cur, target):
        if target.startswith(("http", "mailto:", "tel:")):
            return target
        if not self.preview:
            return target
        path, _, frag = target.partition("#")
        cur_dir = cur.strip("/")
        depth = len(cur_dir.split("/")) if cur_dir else 0
        prefix = "../" * depth
        p = path.strip("/")
        rel = prefix + (p + "/" if p else "") + "index.html"
        return rel + ("#" + frag if frag else "")

    def asset(self, cur, a):
        if not self.preview:
            return "/" + a
        cur_dir = cur.strip("/")
        depth = len(cur_dir.split("/")) if cur_dir else 0
        return "../" * depth + a

    def versioned(self, cur, a):
        """Som asset(), men med filens hash så att webbläsaren hämtar ny CSS/JS direkt."""
        with open(os.path.join(STATIC, a), "rb") as f:
            return self.asset(cur, a) + "?v=" + hashlib.sha256(f.read()).hexdigest()[:8]

    def write(self, path, html):
        dest = os.path.join(self.out, path.strip("/"), "index.html") if path != "/404" else os.path.join(self.out, "404.html")
        os.makedirs(os.path.dirname(dest), exist_ok=True)
        with open(dest, "w", encoding="utf-8") as f:
            f.write(html)
        if path != "/404":
            self.pages.append(path)


# ---------------------------------------------------------------------------
# Layout
# ---------------------------------------------------------------------------

def layout(s, path, title, desc, body, lang="sv", alt=None, jsonld=""):
    h = lambda t: s.href(path, t)
    css = s.versioned(path, "css/site.css")
    ico = s.asset(path, "favicon.svg")
    canonical = SITE_URL + path
    alt_links = ""
    if alt:
        alt_links = (f'<link rel="alternate" hreflang="sv" href="{SITE_URL}{alt["sv"]}">'
                     f'<link rel="alternate" hreflang="da" href="{SITE_URL}{alt["da"]}">')
    if lang == "sv":
        top = ('<span>Vid akuta besvär: ring 1177 eller 112. Vi bedriver inte akut vård.</span>')
        langs = (f'<span class="lang"><a href="{h("/")}" aria-current="true" lang="sv">Svenska</a>'
               f'<a href="{h("/dk/")}" lang="da">Dansk</a></span>')
        nav_items = [("/sa-fungerar-det/", "Så fungerar det"), ("/#vi-hjalper", "Vi hjälper med"),
                     ("/priser/", "Priser"), ("/lakare/", "Läkare"), ("/kontakt/", "Kontakt")]
        login = f'<a class="btn btn-ghost" href="{LOGIN}">Logga in</a>'
        book = (f'<a class="btn btn-primary" href="{h('/boka/')}">Boka läkarbedömning</a>')
        home = "/"
        skip = "Hoppa till innehållet"
        menu_label = "Meny"
        nav_label = "Huvudmeny"
        footer = footer_sv(s, path)
    else:
        top = ('<span>Ved akut behov: kontakt egen læge, lægevagten eller ring 112.</span>')
        langs = (f'<span class="lang"><a href="{h("/")}" lang="sv">Svenska</a>'
               f'<a href="{h("/dk/")}" aria-current="true" lang="da">Dansk</a></span>')
        nav_items = [("/dk/#sadan", "Sådan foregår det"), ("/dk/#priser", "Priser"),
                     ("/dk/#laege", "Lægen"), ("/dk/kontakt/", "Kontakt")]
        if DK_NYE_PATIENTER:
            login = f'<a class="btn btn-ghost" href="{DK_LOGIN}">Log ind</a>'
            book = f'<a class="btn btn-primary" href="{h("/dk/")}#book">Book konsultation</a>'
        else:
            login = ""
            book = f'<a class="btn btn-primary" href="{DK_LOGIN}">Log ind</a>'
        home = "/dk/"
        skip = "Gå til indhold"
        menu_label = "Menu"
        nav_label = "Hovedmenu"
        footer = footer_dk(s, path)
    nav = "".join(
        f'<a href="{h(t)}"{" aria-current=\"page\"" if t == path else ""}>{label}</a>' for t, label in nav_items)
    return f"""<!doctype html>
<html lang="{lang}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>{title}</title>
<meta name="description" content="{desc}">
<link rel="canonical" href="{canonical}">
{alt_links}
<meta property="og:title" content="{title}">
<meta property="og:description" content="{desc}">
<meta property="og:type" content="website">
<meta property="og:url" content="{canonical}">
<meta name="theme-color" content="#16232B">
<link rel="icon" href="{ico}" type="image/svg+xml">
<link rel="stylesheet" href="{css}">
<script src="{s.versioned(path, "js/menu.js")}" defer></script>
{jsonld}
</head>
<body>
<a class="skip" href="#main">{skip}</a>
<div class="topbar"><div class="wrap">{top}{langs}</div></div>
<header class="site-header"><div class="wrap">
<a class="brand" href="{h(home)}" aria-label="Lillakliniken Psykiatri Cura – startsida">{LOGO_H}</a>
<nav class="nav" aria-label="{nav_label}">{nav}</nav>
<div class="actions">{login}{book}</div>
<details class="menu"><summary>{MENU_ICON}<span>{menu_label}</span></summary>
<div class="menu-panel"><nav aria-label="{nav_label}">{nav}</nav>{login}{langs}</div></details>
</div></header>
<main id="main">
{body}
</main>
{footer}
</body>
</html>
"""


def footer_sv(s, path):
    h = lambda t: s.href(path, t)
    return f"""<footer class="site-footer"><div class="wrap">
<div class="col"><div class="footer-logo">{LOGO_STACK}</div>
<span>Specialistpsykiatri för vuxna – online i hela Sverige och på mottagning i Göteborg.</span>
<span>Vårdgivare: {ORG}</span>
<span>Vid akuta besvär: ring 1177 eller 112.</span>
{social_links()}</div>
<nav class="col" aria-label="Tjänster">
<a href="{h('/psykiater-online/')}">Psykiater online</a>
<a href="{h('/psykiater-goteborg/')}">Psykiater Göteborg</a>
<a href="{h('/privat-psykiatri/')}">Privat psykiatri</a>
<a href="{h('/adhd/')}">ADHD hos vuxna</a>
<a href="{h('/depression/')}">Depression</a>
<a href="{h('/angest/')}">Ångest</a>
<a href="{h('/panikangest/')}">Panikångest</a>
<a href="{h('/second-opinion/')}">Second opinion</a>
<a href="{h('/recept-intyg-remiss/')}">Recept, intyg och remiss</a></nav>
<nav class="col" aria-label="Information">
<a href="{h('/priser/')}">Priser</a>
<a href="{h('/vanliga-fragor/')}">Vanliga frågor</a>
<a href="{h('/lakare/')}">Våra läkare</a>
<a href="{h('/forskning/')}">Publikationer</a>
<a href="{h('/kontakt/')}">Kontakt</a>
<a href="{h('/dk/')}" lang="da">Dansk side</a></nav>
<div class="legal">
<a href="{h('/integritetspolicy/')}">Integritetspolicy</a> ·
<a href="{h('/cookies/')}">Cookies</a> ·
<a href="{h('/patientsakerhet/')}">Patientsäkerhet</a> ·
<a href="{h('/klagomal/')}">Klagomål och synpunkter</a>
<br>© {date.today().year} Lillakliniken Psykiatri Cura</div>
</div></footer>"""


def footer_dk(s, path):
    h = lambda t: s.href(path, t)
    return f"""<footer class="site-footer"><div class="wrap">
<div class="col"><div class="footer-logo">{LOGO_STACK}</div>
<span>Speciallæge i psykiatri – videokonsultationer i hele Danmark.</span>
<span>{ORG}</span>
<span>Ved akut behov: kontakt egen læge, lægevagten eller ring 112.</span>
{social_links()}</div>
<nav class="col" aria-label="Information">
<a href="{h('/dk/kontakt/')}">Kontakt</a>
<a href="{h('/dk/kontakt/')}#klage">Klagevejledning</a>
<a href="{h('/dk/kontakt/')}#privatliv">Privatliv</a>
<a href="{h('/')}" lang="sv">Svensk side</a></nav>
<div class="legal">© {date.today().year} Lillakliniken Psykiatri Cura</div>
</div></footer>"""


def page_hero(s, path, eyebrow, title, lead, crumbs=None, cta=True):
    h = lambda t: s.href(path, t)
    c = ""
    if crumbs:
        c = f'<div class="crumbs"><a href="{h("/")}">Hem</a> / {crumbs}</div>'
    btn = ""
    if cta:
        btn = (f'<div class="actions"><a class="btn btn-primary btn-lg" href="{h('/boka/')}">Boka läkarbedömning</a>'
               f'<a class="btn btn-ghost btn-lg" href="{h("/priser/")}">Se priser</a></div>')
    return f"""<div class="page-hero"><div class="wrap">{c}
<span class="eyebrow">{eyebrow}</span>
<h1>{title}</h1>
<p class="lead">{lead}</p>{btn}
</div></div>"""


def cta_band(s, path, text="Alla börjar med en bedömning hos specialistläkare i psykiatri."):
    h = lambda t: s.href(path, t)
    return f"""<section class="cta-band"><div class="wrap">
<div style="display:flex;flex-direction:column;gap:6px;max-width:620px"><h2>Redo att boka?</h2><p class="muted">{text}</p></div>
<div class="actions"><a class="btn btn-primary btn-lg" href="{h('/boka/')}">Boka läkarbedömning</a>
<a class="btn btn-ghost btn-lg" href="{LOGIN}">Redan patient? Logga in</a></div>
</div></section>"""


def faq(items):
    return '<div class="faq">' + "".join(
        f"<details><summary>{q}</summary><p>{a}</p></details>" for q, a in items) + "</div>"


def faq_jsonld(items):
    """FAQPage-data för Google, byggd från samma frågor som visas på sidan."""
    data = {"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [
        {"@type": "Question", "name": q,
         "acceptedAnswer": {"@type": "Answer", "text": re.sub(r"<[^>]+>", "", a)}} for q, a in items]}
    return '<script type="application/ld+json">' + json.dumps(data, ensure_ascii=False) + "</script>"


CLINIC_JSONLD = ('<script type="application/ld+json">' + json.dumps({
    "@context": "https://schema.org", "@type": "MedicalClinic",
    "name": "Lillakliniken Psykiatri Cura", "alternateName": ["Lillakliniken", "Psykiatri Cura"],
    "url": SITE_URL + "/", "email": EMAIL, "medicalSpecialty": "Psychiatric",
    "isAcceptingNewPatients": True, "priceRange": "1 500–3 500 kr",
    "address": {"@type": "PostalAddress", "streetAddress": "Vändgatan 9", "postalCode": "416 44",
                "addressLocality": "Göteborg", "addressCountry": "SE"},
    "areaServed": ["SE", "DK"],
    "sameAs": [u for _, u, _ in SOCIAL]}, ensure_ascii=False) + "</script>")


# Svar på de vanligaste frågorna om pris och bokning. Används på /vanliga-fragor/
# och delvis på landningssidorna, så att patienter kan boka utan att skriva till oss.
VAD_AR_PSYKIATER = ("Vad är skillnaden mellan en psykiater och en psykolog?",
                    "En psykiater är läkare och specialist i psykiatri. Läkaren kan undersöka, ställa diagnos, skriva ut läkemedel och skriva intyg. En psykolog är inte läkare och skriver inte ut läkemedel, utan arbetar med psykologisk utredning och samtalsbehandling. Hos oss träffar du alltid en läkare.")
PSYKIATER_ELLER_PSYKIATRIKER = ("Heter det psykiater eller psykiatriker?",
                                "Båda orden betyder samma sak: en läkare som är specialist i psykiatri. Hos oss är alla läkare specialister i psykiatri.")


def booking_faq(h):
    return [
        ("Vad kostar ett besök?", f'Nybesök hos specialistläkare i psykiatri kostar 2 500 kr (60 min) eller 3 500 kr (90 min). Återbesök kostar 1 500 kr (30 min), 2 000 kr (45 min) eller 2 500 kr (60 min). I tiden ingår läkarens journalföring och recept: vid ett återbesök på 30 minuter träffar du läkaren i cirka 20 minuter. Receptförnyelse kostar 450 kr. Alla priser finns på <a href="{h("/priser/")}">prissidan</a>.'),
        ("Ska jag välja 60 eller 90 minuter?", "Välj 90 minuter om din situation är mer komplex, till exempel vid frågor om ADHD, flera diagnoser eller lång behandlingshistorik. Nybesök på mottagningen i Göteborg är alltid 90 minuter. Är du osäker räcker det att boka 60 minuter online – läkaren hjälper dig vidare."),
        ("Hur bokar jag?", f'Gå till <a href="{h("/boka/")}">Boka nybesök</a>, välj video eller mottagningen i Göteborg, besökets längd, läkare och en ledig tid. Du loggar in med BankID och betalar direkt vid bokningen. Inför besöket fyller du i en hälsodeklaration. Du behöver inte ringa eller skriva till oss först.'),
        ("Vad ingår i nybesöket?", "En genomgång av dina besvär, din bakgrund och tidigare behandling, en medicinsk helhetsbedömning av en specialistläkare i psykiatri och ett förslag på fortsatt plan som ni går igenom tillsammans. Planen kan vara behandling, utredning, uppföljning eller hänvisning om en annan vårdform passar bättre."),
        ("Behöver jag remiss?", "Nej. Du bokar direkt. Har du journaler eller tidigare utredningar kan du ladda upp dem i Kaddio när du har bokat."),
        ("Hur snabbt kan jag få en tid?", f'Lediga tider syns direkt när du väljer besök på <a href="{h("/boka/")}">bokningssidan</a>.'),
        ("Gäller högkostnadsskyddet eller frikort?", "Nej. Vi är en privat mottagning utan avtal med regionen, och besöken betalas av dig själv."),
        ("Hur går ett videobesök till?", "Du behöver BankID, en dator, surfplatta eller mobil med kamera och en lugn plats där du kan prata ostört. Videobesök fungerar för de flesta bedömningar och uppföljningar, var du än bor i Sverige."),
        ("Kan jag avboka eller boka om?", "Ja. Villkoren för avbokning och ombokning visas när du bokar."),
        ("Jag har redan en ADHD-diagnos och medicin. Kan ni ta över?", f'Ja, det börjar med en journalgranskning (30 min, 1 500 kr). Skriv till oss via <a href="{CONTACT_FORM}">kontaktformuläret</a>, så skickar vi en betalningslänk. Läkaren går igenom journal och utredning och ger besked om vi kan ta över och vilket nybesök som passar. Övertag kan inte garanteras före medicinsk bedömning. Läs mer om <a href="{h("/adhd-behandling/")}">behandling när du redan har en diagnos</a>.'),
        ("Kan jag få ett visst läkemedel utskrivet?", "Läkemedel kan aldrig utlovas före en medicinsk bedömning. Läkaren förskriver när det är medicinskt motiverat efter en individuell bedömning."),
        ("Jag är redan patient. Hur bokar jag återbesök eller förnyar recept?", f'<a href="{LOGIN}">Logga in med BankID</a> för att boka återbesök. Receptförnyelse beställer du <a href="{h("/recept-intyg-remiss/")}">här</a> och den hanteras inom 48 timmar på vardagar.'),
        ("Kan jag ringa er?", f'Vi har ingen telefonmottagning. Det går snabbast att boka direkt. Har du en fråga som inte besvaras här, skriv via <a href="{CONTACT_FORM}">kontaktformuläret</a> – vi svarar inom två arbetsdagar.'),
        ("Vad gör jag om det är akut?", "Vi bedriver inte akut vård. Ring 112 vid akut fara, eller 1177 för råd om vård dygnet runt."),
    ]


# Avviso temporaneo su /priser/ e /boka/: togliere quando la regola è nota ai pazienti.
PAY_RULE = "Om vi bokar tiden åt dig får du en betallänk i bekräftelsen, och besöket ska vara betalt senast 24 timmar före."
PAY_NOTICE = f"""<div class="note"><strong>Nya rutiner för betalning från den 1 januari 2027</strong>
<p>Vi byter system för fakturering och administration. Därför betalar du läkarbesöket online när du bokar. {PAY_RULE}</p></div>"""


DK_PAY_NOTICE = """<div class="note"><strong>Nye betalingsrutiner fra den 1. januar 2027</strong>
<p>Vi skifter system til fakturering og administration. Derfor betaler du konsultationen online, når du booker. Hvis vi booker tiden for dig, får du et betalingslink i bekræftelsen, og konsultationen skal være betalt senest 24 timer før.</p></div>"""


NOT_FOR_US = """<div class="note">
<h2 style="font-size:1.3rem">Vi är inte rätt mottagning om du</h2>
<ul>
<li>behöver akut hjälp eller har tankar på att ta ditt liv – ring 112 eller sök akut psykiatrisk mottagning</li>
<li>har ett pågående missbruk som behöver behandlas först</li>
<li>har en pågående psykos eller mani, eller behöver ett vårdteam med täta kontakter – då är regionens psykiatri rätt väg</li>
<li>söker enbart förskrivning av ett visst läkemedel</li>
</ul>
<p>Råd om vård dygnet runt: ring 1177.</p>
</div>"""


def approach_steps():
    """Vårt arbetssätt vid sammansatta besvär. Används på startsidan och /psykiater-online/."""
    return """<ol class="steps">
<li><b>Först helheten</b><span>Läkaren går igenom dina besvär, din bakgrund, din kroppsliga hälsa och vad du redan har provat.</span></li>
<li><b>Sedan ordningen</b><span>Ni går igenom vad som behöver behandlas först och vad som kan vänta.</span></li>
<li><b>Samma läkare följer upp</b><span>Din läkare följer hur det går, justerar behandlingen och omprövar planen när det behövs.</span></li>
</ol>"""


# ---------------------------------------------------------------------------
# Svenska sidor
# ---------------------------------------------------------------------------

def home(s):
    p = "/"
    h = lambda t: s.href(p, t)
    jsonld = CLINIC_JSONLD
    body = f"""
<div class="hero"><div class="wrap">
<div class="hero-main">
<span class="eyebrow">Specialistpsykiatri för vuxna</span>
<h1>Din psykiater online – i hela Sverige</h1>
<p class="lead">Samma specialistläkare från första besöket till uppföljningen. Vi tar oss tid att förstå helheten, även när det inte är så enkelt. Via video, och på vår mottagning i Göteborg när det behövs.</p>
<div class="actions"><a class="btn btn-primary btn-lg" href="{h('/boka/')}">Boka läkarbedömning</a>
<a class="btn btn-ghost btn-lg" href="{h('/sa-fungerar-det/')}">Så fungerar det</a></div>
{hero_doctors(s, p)}
</div>
<aside class="hero-side"><div class="hero-visual">
<img class="hero-photo" src="{s.asset(p, 'img/mottagning-kopp.jpg')}" alt="Kaffekopp med Lillaklinikens logotyp på ett bord, med en kvist i vas i bakgrunden" width="768" height="861">
<div class="price-card">
<h2>Nybesök hos psykiater</h2>
<div class="price-row"><span>60 minuter</span><strong>2 500 kr</strong></div>
<div class="price-row"><span>90 minuter</span><strong>3 500 kr</strong></div>
<ul class="checks">
<li>{CHECK}Specialistläkare i psykiatri</li>
<li>{CHECK}Bokning och inloggning med BankID</li>
<li>{CHECK}Betalas vid bokning</li>
</ul>
</div></div></aside>
</div></div>

<section aria-labelledby="helhet"><div class="wrap">
<div class="section-head"><h2 id="helhet">När det inte är så enkelt</h2>
<p class="muted">Sömnproblem, ångest, nedstämdhet, svårt att koncentrera sig. Ofta hänger flera saker ihop, och det är inte självklart var man ska börja. Vi försöker förstå helheten och behandlar i rätt ordning.</p></div>
{approach_steps()}
<p style="margin-top:22px"><a href="{h('/psykiater-online/')}">Så arbetar våra psykiatriker online →</a></p>
</div></section>

<section class="band-white" aria-labelledby="hjalp"><div class="wrap">
<div class="section-head"><h2 id="hjalp">Hur kan vi hjälpa dig?</h2></div>
<div class="grid grid-3">
<div class="card"><span class="eyebrow">Ny patient</span><h3>Boka en läkarbedömning</h3>
<p class="grow">Alla börjar med en bedömning hos specialistläkare i psykiatri. Läkaren föreslår sedan en plan tillsammans med dig.</p>
<a class="btn btn-primary" href="{h('/boka/')}">Boka nybesök</a></div>
<div class="card"><span class="eyebrow">Redan patient</span><h3>Återbesök och frågor</h3>
<p class="grow">Boka återbesök hos din läkare eller skriv till oss. Logga in med BankID.</p>
<a class="btn btn-ghost" href="{LOGIN}">Logga in</a></div>
<div class="card"><span class="eyebrow">Recept, intyg, remiss</span><h3>Beställ digitalt</h3>
<p class="grow">Receptförnyelse, intyg och remisser för dig som är patient hos oss. Hanteras inom 48 timmar på vardagar.</p>
<a class="btn btn-ghost" href="{h('/recept-intyg-remiss/')}">Så går det till</a></div>
</div>
</div></section>

<section aria-labelledby="steg"><div class="wrap">
<div class="section-head"><h2 id="steg">Så går det till</h2><p class="muted">Samma läkare tar ansvar för din bedömning och din fortsatta behandling.</p></div>
<ol class="steps">
<li><b>Boka och fyll i</b><span>Du bokar med BankID, betalar och fyller i en hälsodeklaration.</span></li>
<li><b>Träffa en specialist</b><span>Du träffar en specialistläkare i psykiatri, oftast via video.</span></li>
<li><b>Bedömning och plan</b><span>Läkaren gör en medicinsk bedömning och föreslår nästa steg.</span></li>
<li><b>Behandling och uppföljning</b><span>Vid behov fortsätter du hos oss – online, eller på mottagningen i Göteborg.</span></li>
</ol>
</div></section>

<section id="vi-hjalper" class="band-white" aria-labelledby="omraden"><div class="wrap">
<div class="section-head"><h2 id="omraden">Vi hjälper vuxna med</h2><p class="muted">Ofta gäller det mer än en sak samtidigt. Du behöver inte veta vad som är vad när du bokar.</p></div>
<div class="grid">
<a class="card" href="{h('/depression/')}"><h3>Depression</h3><p class="grow">Även långvarig eller svårbehandlad depression, när tidigare behandling inte hjälpt.</p><span class="more">Läs mer →</span></a>
<a class="card" href="{h('/angest/')}"><h3>Ångest</h3><p class="grow">Panikattacker, ständig oro eller undvikande, även när terapi eller läkemedel inte har räckt.</p><span class="more">Läs mer →</span></a>
<a class="card" href="{h('/adhd/')}"><h3>ADHD</h3><p class="grow">Läkarbedömning, utredning och medicinsk behandling för vuxna.</p><span class="more">Läs mer →</span></a>
<a class="card" href="{h('/second-opinion/')}"><h3>Second opinion</h3><p class="grow">När symtomen är oklara eller du vill ha en ny medicinsk helhetsbedömning.</p><span class="more">Läs mer →</span></a>
</div>
</div></section>

<section aria-labelledby="mottagning"><div class="wrap">
<div class="section-head section-head-leaf"><h2 id="mottagning">Vår mottagning i Göteborg</h2><p class="muted">En liten, lugn mottagning i en villa nära Östra sjukhuset, på {ADDRESS}. Här träffar du läkaren när ett besök på plats behövs – övriga besök sker via video.</p></div>
<div class="gallery">
<img src="{s.asset(p, 'img/mottagning-rum.jpg')}" alt="Mottagningsrummet i dagsljus, med skrivbord, en fåtölj och ett fönster med gröna växter" width="1400" height="729" loading="lazy">
<img src="{s.asset(p, 'img/mottagning-ljusrum.jpg')}" alt="Mottagningsrum med ljustak som visar himmel, ett skrivbord med en grön växt och två fåtöljer" width="900" height="1152" loading="lazy">
<img src="{s.asset(p, 'img/mottagning-vantrum.jpg')}" alt="Väntrummet med två stolar, en växt och tavlor på väggen" width="1100" height="1222" loading="lazy">
</div>
<p style="margin-top:18px"><a href="{h('/psykiater-goteborg/')}">Mer om mottagningen i Göteborg →</a></p>
</div></section>

<section style="padding-top:0"><div class="wrap">
<div class="feature">
<div><span class="eyebrow">ADHD hos vuxna</span><h2>Börja med en läkarbedömning</h2>
<p>Läkaren bedömer om en utredning är rätt nästa steg. En fullständig ADHD-utredning görs av psykolog och specialistläkare tillsammans och kostar 26 900 kr.</p>
<p>Läkemedelsbehandling kan aldrig utlovas före en medicinsk bedömning.</p></div>
<div><a class="btn btn-light btn-lg" href="{h('/boka/')}">Boka nybesök – ADHD</a>
<a href="{h('/adhd/')}" style="text-align:center;font-weight:600">Läs mer om utredningen</a></div>
</div>
</div></section>

<section class="band-white" aria-labelledby="team"><div class="wrap">
<div class="section-head"><h2 id="team">Våra läkare</h2><p class="muted">Alla våra läkare är specialister i psykiatri och tar personligt medicinskt ansvar för sina patienter.</p></div>
{doctors_grid(s, p, short=True)}
<p style="margin-top:22px"><a href="{h('/lakare/')}">Läs mer om våra läkare →</a></p>
</div></section>

<section><div class="wrap">{NOT_FOR_US}</div></section>
{cta_band(s, p)}
"""
    s.write(p, layout(s, p, "Psykiater online och i Göteborg | Lillakliniken Psykiatri Cura",
                      "Din psykiater online i hela Sverige och på mottagning i Göteborg. Samma specialistläkare från bedömning till uppföljning. Nybesök från 2 500 kr.",
                      body, alt={"sv": "/", "da": "/dk/"}, jsonld=jsonld))


DOCTORS = [
    ("giuseppe-guerriero.jpg", "Giuseppe Guerriero", "Specialistläkare i psykiatri · grundare och medicinskt ansvarig",
     "Ser varje människa som en helhet, där symtom är ett uttryck för samspelet mellan kropp, psyke och livssituation. Lång klinisk erfarenhet i Sverige och internationellt, och doktorand vid Sahlgrenska akademin, Göteborgs universitet.",
     "Svenska, italienska, engelska, danska", "giuseppe-guerriero", "Online och på mottagningen i Göteborg", [V60, V90, G90]),
    ("nikolai-magerkurth.jpg", "Nikolai Magerkurth", "Specialistläkare i psykiatri",
     "Humanistisk och fenomenologisk inriktning med en helhetssyn på människan. Ser behandling som en relationell process där samtalet är lika viktigt som läkemedlet.",
     "Svenska, engelska, spanska", "nikolai-magerkurth", "Online via video", [V60, V90]),
    ("cecilia-mircica.jpg", "Cecilia Mircica", "Specialistläkare i psykiatri och allmänmedicin",
     "Helhetsinriktad och systemisk, med blick för relationer, familj och livssituation. Kombinerar medicinska och psykologiska perspektiv och har även utbildning i psykologi och psykoterapi.",
     "Svenska, rumänska, engelska", "cecilia-mircica", "På mottagningen i Göteborg", [G90]),
]


def hero_doctors(s, path):
    faces = "".join(f'<img src="{s.asset(path, "img/" + d[0])}" alt="" width="64" height="64">' for d in DOCTORS)
    return (f'<a class="hero-doctors" href="{s.href(path, "/lakare/")}"><span class="faces">{faces}</span>'
            '<span><b>Giuseppe, Nikolai och Cecilia</b>'
            'Specialister i psykiatri. Giuseppe forskar även vid Sahlgrenska akademin, Göteborgs universitet.</span></a>')


def visit_button(name, slug, visit, label):
    first = name.split()[0]
    how = "via video" if visit[3] == "video" else "på mottagningen i Göteborg"
    return (f'<a class="btn btn-primary" data-boka href="{book_url(slug, visit)}" '
            f'aria-label="{label} – nybesök {how} hos {first}, {visit[2]}">{label}</a>')


def doctors_grid(s, path, short=False, place=None, only90=False):
    """Läkarna. Med bokningsknappar (short=False) som går direkt till lediga tider."""
    out = []
    for img, name, role, bio, langs, slug, where, visits in DOCTORS:
        shown = [v for v in visits if (not place or v[3] == place) and (not only90 or v is not V60)]
        if not shown:
            continue
        b = "" if short else f"<p>{bio}</p>"
        src = s.asset(path, "img/" + img)
        book = "" if short else (
            f'<span class="langs">Nybesök: {where}</span><div class="doctor-book">'
            + "".join(visit_button(name, slug, v, f'Boka {v[1]} {"video" if v[3] == "video" else "i Göteborg"}') for v in shown)
            + "</div>")
        out.append(f'<div class="doctor"><img class="photo" src="{src}" alt="{name}" width="120" height="120" loading="lazy"><h3>{name}</h3>'
                   f'<span class="role">{role}</span>{b}<span class="langs">Språk: {langs}</span>{book}</div>')
    return '<div class="doctors">' + "".join(out) + "</div>"


def visit_picker(s, path, place):
    """Välj besökets längd och sedan läkare. Används i korten för video och mottagning."""
    out = []
    for visit in (V60, V90, G90):
        if visit[3] != place:
            continue
        how = "via video" if place == "video" else "på mottagningen i Göteborg"
        links = "".join(
            f'<a class="pick" data-boka href="{book_url(slug, visit)}" aria-label="Boka {visit[1]} {how} hos {name}, {visit[2]}">'
            f'<img src="{s.asset(path, "img/" + img)}" alt="" width="44" height="44" loading="lazy"><b>{name.split()[0]}</b>'
            '<span aria-hidden="true">Se tider →</span></a>'
            for img, name, role, bio, langs, slug, where, visits in DOCTORS if visit in visits)
        out.append(f'<div class="pick-visit"><div class="price-row"><span>{visit[1].replace("min", "minuter")}</span><strong>{visit[2]}</strong></div>{links}</div>')
    return "".join(out)


def doctors_jsonld():
    """Läkarna som strukturerad data, från samma uppgifter som visas på /lakare/."""
    data = {"@context": "https://schema.org", "@graph": [
        {"@type": "Person", "name": name, "jobTitle": role.split(" · ")[0], "image": f"{SITE_URL}/img/{img}",
         "url": SITE_URL + "/lakare/", "knowsLanguage": langs.split(", "),
         "worksFor": {"@type": "MedicalClinic", "name": "Lillakliniken Psykiatri Cura", "url": SITE_URL + "/"}}
        for img, name, role, bio, langs, slug, where, visits in DOCTORS]}
    return '<script type="application/ld+json">' + json.dumps(data, ensure_ascii=False) + "</script>"


def how(s):
    p = "/sa-fungerar-det/"
    h = lambda t: s.href(p, t)
    body = page_hero(s, p, "Så fungerar det", "Från bokning till behandling",
                     "Hos oss börjar alla med en läkarbedömning. Det är specialistläkaren som bedömer, beslutar och följer upp – och som vid behov tar in andra yrkesgrupper.",
                     crumbs="Så fungerar det") + f"""
<section><div class="wrap">
<ol class="steps">
<li><b>Boka och fyll i</b><span>Du väljer tid i vår bokning, loggar in med BankID och betalar. Inför besöket fyller du i en hälsodeklaration.</span></li>
<li><b>Träffa en specialist</b><span>Besöket sker oftast via video. Du behöver en dator eller mobil och en lugn plats där du kan prata ostört.</span></li>
<li><b>Bedömning och plan</b><span>Läkaren gör en medicinsk bedömning och föreslår en plan: behandling, utredning, uppföljning – eller hänvisning om en annan vårdform passar bättre.</span></li>
<li><b>Behandling och uppföljning</b><span>Du fortsätter hos din läkare med återbesök, läkemedelsbehandling och uppföljning efter behov.</span></li>
</ol>
</div></section>
<section class="band-white"><div class="wrap prose">
<h2>Online eller på mottagningen</h2>
<p>De flesta besök sker via video, oavsett var i Sverige du bor. Vår mottagning ligger i en villa i ett lugnt bostadsområde nära Östra sjukhuset, på {ADDRESS}. Ett <a href="{h('/boka/')}">nybesök på mottagningen</a> bokar du direkt. Återbesök kan också ske där, till exempel när en kroppslig undersökning behövs.</p>
<h2>Vad du kan förvänta dig vid första besöket</h2>
<ul>
<li>En genomgång av dina besvär, din bakgrund och tidigare behandling</li>
<li>En medicinsk helhetsbedömning av en specialistläkare i psykiatri</li>
<li>Ett förslag på fortsatt plan som ni går igenom tillsammans</li>
</ul>
<p>Välj 90 minuter om din situation är mer komplex, till exempel om du har flera diagnoser eller lång behandlingshistorik.</p>
<h2>Andra yrkesgrupper</h2>
<p>Läkaren leder vården. Vid behov arbetar vi tillsammans med legitimerad psykolog, till exempel vid utredning av ADHD, och med provtagning via externt laboratorium.</p>
<h2>Betalning och avbokning</h2>
<p>Vi är en privat mottagning utan avtal med regionen. Läkarbesök betalas vid bokningen. {PAY_RULE} Villkor för avbokning och ombokning framgår när du bokar. Se alla <a href="{h('/priser/')}">priser</a>.</p>
</div></section>
<section><div class="wrap">{NOT_FOR_US}</div></section>
{cta_band(s, p)}"""
    s.write(p, layout(s, p, "Så fungerar det | Lillakliniken",
                      "Så går ett besök hos Lillakliniken till: bokning med BankID, läkarbedömning via video och fortsatt behandling hos samma specialistläkare.", body))


def online(s):
    p = "/psykiater-online/"
    h = lambda t: s.href(p, t)
    qa = [
        ("Vad kostar en psykiater online?", f'Ett nybesök via video kostar 2 500 kr (60 min) eller 3 500 kr (90 min). Återbesök från 1 500 kr. Se alla <a href="{h("/priser/")}">priser</a>.'),
        ("Hur snabbt kan jag få en tid?", f'Lediga tider syns direkt när du väljer besök på <a href="{h("/boka/")}">bokningssidan</a>.'),
        ("Träffar jag samma psykiater varje gång?", "Ja, det är så vi arbetar. Läkaren du träffar vid nybesöket är också den som följer upp din behandling."),
        ("Kan ni hjälpa mig om jag har flera diagnoser?", "Ofta, ja. Det är vanligt att ha flera besvär samtidigt. Läkaren bedömer hur de hänger ihop och vad som bör behandlas först. Om en annan vårdform passar bättre säger vi det."),
        ("Tar ni emot patienter med bipolär sjukdom?", "Ja, när sjukdomen är i en stabil fas. Läkaren gör en egen bedömning vid nybesöket och följer sedan upp behandlingen, vid behov med provtagning. Vid pågående mani eller svår depression med självmordstankar behöver du akut hjälp: ring 112 eller sök akut psykiatrisk mottagning."),
        ("Ska jag välja 60 eller 90 minuter?", "Välj 90 minuter om du har flera diagnoser, en lång behandlingshistorik eller frågor om ADHD. Är du osäker räcker det att boka 60 minuter."),
        VAD_AR_PSYKIATER,
        PSYKIATER_ELLER_PSYKIATRIKER,
        ("Kan en psykiater skriva ut läkemedel efter ett videobesök?", "Ja, när det är medicinskt motiverat efter en individuell bedömning. Vissa läkemedel kräver tätare uppföljning eller ett besök på plats. Läkemedel kan aldrig utlovas i förväg."),
        ("Behöver jag remiss?", "Nej, du kan boka direkt. Har du journaler eller tidigare utredningar kan du ladda upp dem i Kaddio när du har bokat."),
        ("Gäller högkostnadsskyddet?", "Nej. Vi är en privat mottagning utan avtal med regionen, och besöken betalas av dig själv."),
    ]
    body = page_hero(s, p, "Psykiater online", "Psykiater online i hela Sverige",
                     "Träffa en specialistläkare i psykiatri via video, var du än bor. Samma läkare från första besöket till uppföljningen, också när besvären är flera och svåra att reda ut.",
                     crumbs="Psykiater online") + f"""
<section><div class="wrap">
<div class="section-head"><h2>När flera besvär hänger ihop</h2>
<p class="muted">Sömnproblem, ångest och nedstämdhet behöver inte vara tre skilda problem. Ibland finns också ADHD, en kroppslig sjukdom eller ett läkemedel som påverkar. Därför börjar vi med helheten, inte med ett enskilt symtom.</p></div>
{approach_steps()}
</div></section>
<section style="padding-top:0"><div class="wrap">
<div class="section-head"><h2>Boka en psykiatriker online</h2>
<p class="muted">Du behöver ingen remiss. Fundera på hur lång tid du behöver. Välj sedan läkare här under och se lediga tider direkt.</p></div>
<div class="grid">
<div class="card"><h3>Nybesök 60 minuter</h3>
<p class="grow">Passar när du söker för ett avgränsat besvär, eller är osäker på vad du ska välja.</p>
<div class="price-row"><span>Via video</span><strong>2 500 kr</strong></div></div>
<div class="card"><h3>Nybesök 90 minuter</h3>
<p class="grow">Passar när du har flera diagnoser, en lång behandlingshistorik eller frågor om ADHD.</p>
<div class="price-row"><span>Via video</span><strong>3 500 kr</strong></div></div>
</div>
</div></section>
<section class="band-white"><div class="wrap">
<div class="section-head"><h2 id="lakare">Välj psykiatriker och se lediga tider</h2></div>
{doctors_grid(s, p, place="video")}
</div></section>
<section><div class="wrap prose">
<h2>Så går ett videobesök till</h2>
<ol>
<li>Välj en ledig tid, logga in med BankID och betala.</li>
<li>Fyll i hälsodeklarationen. Har du journaler eller tidigare utredningar kan du ladda upp dem i Kaddio.</li>
<li>Träffa läkaren via video. Ni går igenom dina besvär, din bakgrund och tidigare behandling.</li>
<li>Du får ett förslag på fortsatt plan: behandling, utredning, uppföljning eller hänvisning om en annan vårdform passar bättre.</li>
</ol>
<h2>När passar det att träffa en psykiater online?</h2>
<p>Ett videobesök fungerar för de flesta bedömningar och uppföljningar. Du kan till exempel söka för <a href="{h('/angest/')}">ångest</a>, <a href="{h('/depression/')}">depression</a> eller <a href="{h('/adhd/')}">ADHD</a>, och särskilt när du</p>
<ul>
<li>har flera besvär eller diagnoser samtidigt</li>
<li>har provat behandling som inte hjälpt, eller bara hjälpt delvis</li>
<li>tar flera läkemedel och vill få behandlingen genomgången</li>
<li>har bipolär sjukdom i stabil fas och behöver en psykiater som följer upp behandlingen</li>
<li>är osäker på din diagnos och vill ha en <a href="{h('/second-opinion/')}">second opinion</a></li>
<li>har svårt att hitta en psykiater där du bor</li>
</ul>
<h2>Vad är en psykiater?</h2>
<p>En psykiater, eller psykiatriker, är en läkare som är specialist på psykiska besvär och sjukdomar. Till skillnad från en psykolog kan psykiatern skriva ut läkemedel. Alla läkare hos oss är specialister i psykiatri. <a href="{h('/lakare/')}">Läs mer om våra läkare</a>.</p>
<h2>Online, med en mottagning i Göteborg</h2>
<p>Ibland behöver läkaren träffa dig på plats, till exempel för en kroppslig undersökning. Vid en ADHD-utredning ingår normalt ett fysiskt läkarbesök. Vi har en egen <a href="{h('/psykiater-goteborg/')}">mottagning i Göteborg</a>, och du kan också göra nybesöket där om du hellre vill det.</p>
<h2>Språk</h2>
<p>Via video kan du träffa en läkare som talar svenska, engelska, danska, italienska eller spanska. På mottagningen i Göteborg finns även rumänska.</p>
<h2>Det här behöver du</h2>
<ul>
<li>BankID, för bokning och säker inloggning</li>
<li>Dator, surfplatta eller mobil med kamera</li>
<li>En lugn plats där du kan prata ostört</li>
</ul>
</div></section>
<section class="band-white"><div class="wrap">
<div class="section-head"><h2>Vanliga frågor</h2></div>
{faq(qa)}
</div></section>
<section><div class="wrap">{NOT_FOR_US}</div></section>
{cta_band(s, p)}"""
    s.write(p, layout(s, p, "Psykiater online – psykiatriker via video | Lillakliniken",
                      "Psykiater online i hela Sverige. Samma specialistläkare via video från bedömning till uppföljning, även vid flera besvär samtidigt. Nybesök från 2 500 kr.",
                      body, jsonld=faq_jsonld(qa)))


def goteborg(s):
    p = "/psykiater-goteborg/"
    h = lambda t: s.href(p, t)
    qa = [
        ("Behöver jag remiss för att träffa en psykiater i Göteborg?", "Nej. Vi är en privat psykiatrisk mottagning och du bokar direkt, utan remiss och utan att ringa först."),
        ("Vad kostar en privat psykiater i Göteborg?", f'Ett nybesök kostar 2 500 kr (60 min, video) eller 3 500 kr (90 min, video eller på mottagningen). Återbesök från 1 500 kr. Högkostnadsskyddet gäller inte. Se alla <a href="{h("/priser/")}">priser</a>.'),
        ("Kan jag träffa läkaren på plats?", f"Ja. Nybesök på mottagningen på {ADDRESS} är 90 minuter. Återbesök kan ske på plats eller via video, efter vad som passar dig och behandlingen."),
        VAD_AR_PSYKIATER,
        PSYKIATER_ELLER_PSYKIATRIKER,
    ]
    body = page_hero(s, p, "Psykiater Göteborg", "Privat psykiater i Göteborg – utan remiss",
                     f"Specialistläkare i psykiatri med mottagning på {ADDRESS}. Boka själv med BankID och se lediga tider direkt. Nybesök på plats eller via video.",
                     crumbs="Psykiater Göteborg") + f"""
<section><div class="wrap">
<div class="grid">
<div class="card"><span class="eyebrow">På mottagningen</span><h3>Nybesök på Vändgatan 9</h3>
<p class="grow">Du träffar en psykiatriker på plats i Göteborg. Nybesöket på mottagningen är alltid 90 minuter.</p>
{visit_picker(s, p, "plats")}</div>
<div class="card"><span class="eyebrow">Via video</span><h3>Nybesök online</h3>
<p class="grow">Träffa läkaren hemifrån, utan resväg. Passar de flesta bedömningar och uppföljningar.</p>
{visit_picker(s, p, "video")}</div>
</div>
<p class="muted" style="margin-top:18px">Du loggar in med BankID och betalar vid bokningen. Osäker på vad du ska välja? Läs <a href="{h('/vanliga-fragor/')}">vanliga frågor</a>.</p>
</div></section>
<section class="band-white"><div class="wrap prose">
<img class="photo-wide" src="{s.asset(p, 'img/mottagning-rum.jpg')}" alt="Mottagningsrummet på Vändgatan 9 i dagsljus, med skrivbord, en fåtölj och ett fönster med gröna växter" width="1400" height="729" loading="lazy">
<h2>Privat psykiatri i Göteborg</h2>
<p>Lillakliniken Psykiatri Cura är en liten privat psykiatrisk mottagning för vuxna. Hos oss är det en specialistläkare i psykiatri som gör bedömningen, beslutar om behandling och följer upp – och du träffar samma läkare över tid. Du behöver ingen remiss och ingen vårdcentral först.</p>
<h2>Mottagningen</h2>
<p>Mottagningen ligger i en villa i ett lugnt bostadsområde nära Östra sjukhuset, på {ADDRESS}. Utifrån ser det ut som ett vanligt hus. Innanför finns en fullständig mottagning med tre samtalsrum, ett behandlingsrum, väntrum och toalett.</p>
<p>Läget är ett medvetet val: inga köer, ingen trängsel och inga långa korridorer. Ett besök här blir lugnt och diskret, i en miljö som är både professionell och personlig.</p>
<p>Hit kommer du för nybesök på plats och när läkaren behöver träffa dig fysiskt, till exempel vid en kroppslig undersökning. Övriga besök sker ofta via video, så att du slipper resa.</p>
<img class="photo-wide" src="{s.asset(p, 'img/mottagning-vallmo.jpg')}" alt="Ljustak med himmel och en tavla med två vallmor i vaser" width="1000" height="1000" loading="lazy" style="max-width:520px">
<h2>Hitta hit</h2>
<ul>
<li><b>Spårvagn 1 och 5</b> till Kaggeledstorget eller Munkebäckstorget</li>
<li><b>Spårvagn 3</b> till Solrosgatan</li>
<li><b>Buss 17</b> till Qvidingsgatan</li>
</ul>
<p>Aktuella tider och resvägar hittar du hos <a href="https://www.vasttrafik.se/" rel="noopener">Västtrafik</a>.</p>
<h2>Så bokar du</h2>
<ol>
<li>Välj besök ovan – på mottagningen eller via video.</li>
<li>Välj en ledig tid, logga in med BankID och betala.</li>
<li>Fyll i hälsodeklarationen inför besöket.</li>
</ol>
<h2>Vi hjälper vuxna med</h2>
<ul>
<li><a href="{h('/adhd/')}">ADHD</a> – läkarbedömning, utredning och behandling</li>
<li><a href="{h('/depression/')}">Depression</a>, även svårbehandlad</li>
<li><a href="{h('/angest/')}">Ångest</a> och <a href="{h('/panikangest/')}">panikångest</a></li>
<li><a href="{h('/second-opinion/')}">Second opinion och oklar diagnos</a></li>
</ul>
<p>Bor du utanför Göteborg? Läs om <a href="{h('/psykiater-online/')}">psykiater online i hela Sverige</a>.</p>
</div></section>
<section><div class="wrap">
<div class="section-head"><h2>Vanliga frågor</h2></div>
{faq(qa)}
</div></section>
<section><div class="wrap">{NOT_FOR_US}</div></section>
{cta_band(s, p)}"""
    s.write(p, layout(s, p, "Psykiater Göteborg – privat psykiatriker utan remiss | Lillakliniken",
                      "Privat psykiater i Göteborg. Specialistläkare i psykiatri på Vändgatan 9 och via video. Utan remiss, boka med BankID. Nybesök från 2 500 kr.",
                      body, jsonld=CLINIC_JSONLD + faq_jsonld(qa)))


def private(s):
    p = "/privat-psykiatri/"
    h = lambda t: s.href(p, t)
    qa = [
        ("Vad är skillnaden mot psykiatrin i regionen?", "Regionens psykiatri tar oftast emot via remiss och prioriterar de svåraste tillstånden. Hos en privat mottagning bokar du själv, väljer tid och betalar besöket själv."),
        ("Kan jag gå både hos er och i regionen?", "Ja. Läkaren kan samarbeta med din vårdcentral, psykolog eller annan vårdgivare om du vill."),
        ("Vad kostar privat psykiatri hos er?", f'Nybesök 2 500 kr (60 min) eller 3 500 kr (90 min), återbesök från 1 500 kr. Se alla <a href="{h("/priser/")}">priser</a>.'),
    ]
    body = page_hero(s, p, "Privat psykiatri", "Privat psykiatri – utan remiss och utan telefonkö",
                     "Träffa en specialistläkare i psykiatri utan remiss. Online i hela Sverige eller på vår mottagning i Göteborg. Du bokar själv med BankID och ser lediga tider direkt.",
                     crumbs="Privat psykiatri") + f"""
<section><div class="wrap">
<div class="grid grid-3">
<div class="card"><h3>Utan remiss</h3><p class="grow">Du bokar direkt hos en specialistläkare i psykiatri. Ingen vårdcentral först, inget samtal i telefonkö.</p></div>
<div class="card"><h3>Samma läkare</h3><p class="grow">Läkaren som gör bedömningen följer också upp din behandling.</p></div>
<div class="card"><h3>Tydliga priser</h3><p class="grow">Nybesök 2 500 kr (60 min) eller 3 500 kr (90 min). Du betalar vid bokningen.</p></div>
</div>
</div></section>
<section class="band-white"><div class="wrap prose">
<h2>När väljer man privat psykiatri?</h2>
<p>Många söker en privat psykiater när de vill ha en bedömning snabbare, när tidigare behandling inte hjälpt, när diagnosen är oklar eller när de vill ha en ny medicinsk helhetsbedömning. Vi tar emot vuxna med till exempel <a href="{h('/adhd/')}">ADHD</a>, <a href="{h('/depression/')}">depression</a> och <a href="{h('/angest/')}">ångest</a>, och gör även <a href="{h('/second-opinion/')}">second opinion</a>.</p>
<h2>Online eller i Göteborg</h2>
<p>De flesta besök sker via video, var du än bor i Sverige. I Göteborg kan du också träffa läkaren på vår <a href="{h('/psykiater-goteborg/')}">mottagning på Vändgatan 9</a>.</p>
<h2>Det här ingår i ett nybesök</h2>
<ul>
<li>Genomgång av dina besvär, din bakgrund och tidigare behandling</li>
<li>Medicinsk helhetsbedömning av en specialistläkare i psykiatri</li>
<li>Förslag på fortsatt plan: behandling, utredning, uppföljning eller hänvisning</li>
</ul>
<p>Högkostnadsskyddet gäller inte, eftersom vi inte har avtal med regionen.</p>
</div></section>
<section><div class="wrap">
<div class="section-head"><h2>Vanliga frågor</h2></div>
{faq(qa)}
<p style="margin-top:18px"><a href="{h('/vanliga-fragor/')}">Fler frågor om bokning och priser →</a></p>
</div></section>
<section><div class="wrap">{NOT_FOR_US}</div></section>
{cta_band(s, p)}"""
    s.write(p, layout(s, p, "Privat psykiatri utan remiss – online och i Göteborg | Lillakliniken",
                      "Privat psykiatri för vuxna: specialistläkare i psykiatri utan remiss, online i hela Sverige och på mottagning i Göteborg. Nybesök från 2 500 kr.",
                      body, jsonld=faq_jsonld(qa)))


def questions(s):
    p = "/vanliga-fragor/"
    h = lambda t: s.href(p, t)
    qa = booking_faq(h)
    body = page_hero(s, p, "Vanliga frågor", "Vanliga frågor om bokning och priser",
                     "Här finns svaren på det patienter oftast undrar innan de bokar. Du behöver inte kontakta oss först – du kan boka direkt med BankID.",
                     crumbs="Vanliga frågor") + f"""
<section><div class="wrap">
{faq(qa)}
<p class="muted" style="margin-top:24px">Hittar du inte svaret? Skriv via vårt <a href="{CONTACT_FORM}">kontaktformulär</a>, så svarar vi inom två arbetsdagar.</p>
</div></section>
{cta_band(s, p)}"""
    s.write(p, layout(s, p, "Vanliga frågor om bokning och priser | Lillakliniken",
                      "Svar på vanliga frågor: vad ett besök hos psykiater kostar, hur du bokar med BankID, remiss, videobesök, avbokning och recept.",
                      body, jsonld=faq_jsonld(qa)))


def boka(s):
    p = "/boka/"
    h = lambda t: s.href(p, t)
    body = page_hero(s, p, "Boka nybesök", "Hur vill du träffa läkaren?",
                     "Alla nya patienter börjar med ett nybesök hos en specialistläkare i psykiatri. Välj video eller mottagningen i Göteborg, hur lång tid du behöver och vilken läkare du vill träffa. Sedan ser du lediga tider direkt.",
                     crumbs="Boka nybesök", cta=False) + f"""
<section><div class="wrap">
<div style="margin-bottom:24px">{PAY_NOTICE}</div>
<div class="grid">
<div class="card"><span class="eyebrow">Online – hela Sverige</span><h3>Nybesök via video</h3>
<p class="grow">Du träffar läkaren via säker videolänk, var du än bor i Sverige. Välj 90 minuter om du har en mer komplex frågeställning, till exempel ADHD eller en lång sjukdomshistoria.</p>
{visit_picker(s, p, "video")}</div>
<div class="card"><span class="eyebrow">På mottagningen i Göteborg</span><h3>Nybesök på plats</h3>
<p>Du träffar läkaren på vår mottagning på {ADDRESS}. Nybesöket på plats är alltid 90 minuter.</p>
{visit_picker(s, p, "plats")}</div>
</div>
<div class="card" style="margin-top:24px"><span class="eyebrow">Pågående behandling</span><h3>Vill du att vi tar över din behandling?</h3>
<p class="grow">Har du redan en diagnos och pågående läkemedelsbehandling, till exempel för ADHD, börjar du med en journalgranskning. Läkaren går igenom din journal och tidigare utredning och ger besked om vi kan ta över behandlingen och vilket nybesök som passar. Skriv till oss via kontaktformuläret, så återkommer vi med pris och nästa steg. Du betalar via en länk innan granskningen och laddar upp journalkopia och utredning i Kaddio. Övertag kan inte garanteras innan medicinsk bedömning. Gäller det ADHD? <a href="{h('/adhd-behandling/')}">Läs hur det går till</a>.</p>
<div class="price-row"><span>Journalgranskning, 30 minuter</span><strong>1 500 kr</strong></div>
<div class="actions"><a class="btn btn-ghost" href="{CONTACT_FORM}">Skriv till oss</a></div></div>
<p class="muted" style="margin-top:24px">Du bokar och loggar in med BankID och betalar vid bokningen. Osäker på vad du ska välja? Boka 60 minuter online – läkaren hjälper dig vidare. Frågor om pris, remiss eller avbokning? Se <a href="{h('/vanliga-fragor/')}">vanliga frågor</a>.</p>
<p class="muted">Redan patient? <a href="{LOGIN}">Logga in</a> för att boka återbesök eller skriva till oss. Bor du i Danmark? <a href="{h('/dk/')}">Läs mer på dansk</a>.</p>
</div></section>
<section><div class="wrap">{NOT_FOR_US}</div></section>"""
    s.write(p, layout(s, p, "Boka nybesök hos psykiater – online eller i Göteborg | Lillakliniken",
                      "Boka nybesök hos specialistläkare i psykiatri. Via video i hela Sverige (60 eller 90 min) eller på mottagningen i Göteborg (90 min). Bokning med BankID.", body))


def adhd(s):
    p = "/adhd/"
    h = lambda t: s.href(p, t)
    body = page_hero(s, p, "ADHD hos vuxna", "ADHD hos vuxna – börja med en läkarbedömning",
                     "Vi bedömer, utreder och behandlar ADHD hos vuxna. Alla börjar med ett besök hos en specialistläkare i psykiatri, som bedömer om en utredning är rätt nästa steg.",
                     crumbs="ADHD", cta=False) + f"""
<section><div class="wrap">
<ol class="steps">
<li><b>Läkarbedömning</b><span>Ett nybesök på 90 minuter hos specialistläkare i psykiatri: dina besvär, din bakgrund och om en utredning är motiverad.</span></li>
<li><b>Utredning vid behov</b><span>Om utredning är indicerad görs den av legitimerad psykolog och specialistläkare tillsammans.</span></li>
<li><b>Återkoppling</b><span>Du får ett skriftligt utlåtande med eventuell diagnos, styrkor, svårigheter och rekommendationer.</span></li>
<li><b>Behandling och uppföljning</b><span>Vid behov fortsätter du med medicinsk behandling och uppföljning hos din läkare.</span></li>
</ol>
<div class="actions" style="margin-top:30px"><a class="btn btn-primary btn-lg" href="{h('/boka/')}">Boka nybesök – ADHD (90 min)</a>
<a class="btn btn-ghost btn-lg" href="{h('/adhd-behandling/')}">Jag har redan en diagnos</a></div>
</div></section>
<section class="band-white"><div class="wrap prose">
<h2>Vad ingår i utredningen?</h2>
<ul>
<li>Psykiatrisk anamnes och utvecklingshistoria</li>
<li>Strukturerade intervjuer, till exempel DIVA-5, och om möjligt intervju med en närstående</li>
<li>Neuropsykologisk testning, till exempel WAIS-IV</li>
<li>Skattningsskalor för symtom, funktion och samsjuklighet</li>
<li>Medicinsk bedömning av specialistläkare för att utesluta andra orsaker och bedöma samsjuklighet</li>
<li>Skriftligt utlåtande med rekommendationer</li>
</ul>
<h2>Pris</h2>
<p>Läkarbedömning (nybesök 90 min): 3 500 kr. Fullständig ADHD-utredning med psykolog och specialistläkare: 26 900 kr. Behandlingen efter utredningen ingår inte, se <a href="{h('/adhd-behandling/')}">så går behandlingen till och vad den kostar</a>. Kroppslig undersökning på vår mottagning i Göteborg ingår i utredningen. På en extern mottagning kostar undersökningen 1 500 kr. Se alla <a href="{h('/priser/')}">priser</a>.</p>
<h2>Om läkemedel</h2>
<p>Läkemedelsbehandling kan aldrig utlovas före en medicinsk bedömning. Centralstimulerande läkemedel förskrivs bara när diagnos och indikation är fastställda, och kräver regelbunden uppföljning.</p>
</div></section>
<section><div class="wrap">
<div class="section-head"><h2>Vanliga frågor</h2></div>
{faq([
    ("Kan jag boka en utredning direkt?", "Nej. Utredningen bokas först efter en läkarbedömning, så att du inte genomgår en utredning som inte behövs."),
    ("Jag har redan en ADHD-diagnos. Kan jag få behandling hos er?", f'Ja, om läkaren bedömer att det är rätt för dig. Läs hur det går till och vad det kostar på sidan om <a href="{h("/adhd-behandling/")}">behandling för dig som redan har en diagnos</a>.'),
    ("Kan ni skriva ut mitt tidigare läkemedel direkt?", "Vi förnyar inte recept på centralstimulerande läkemedel utan en egen bedömning. Det är en fråga om patientsäkerhet."),
])}
</div></section>
{cta_band(s, p)}"""
    s.write(p, layout(s, p, "ADHD-utredning för vuxna – Göteborg och online | Lillakliniken",
                      "ADHD-bedömning, utredning och behandling för vuxna hos specialistläkare i psykiatri. Utredning med psykolog och läkare: 26 900 kr.", body))


def table(caption, rows):
    r = "".join(f'<tr><td>{a}</td><td>{b}</td><td class="num">{c}</td></tr>' for a, b, c in rows)
    return (f'<div class="table-box"><table><caption>{caption}</caption><thead><tr><th scope="col">Tjänst</th>'
            f'<th scope="col">Tid</th><th scope="col" class="num">Pris</th></tr></thead><tbody>{r}</tbody></table></div>')


def adhd_treatment(s):
    p = "/adhd-behandling/"
    h = lambda t: s.href(p, t)
    qa = [
        ("Får jag recept vid första besöket?", "Det kan vi inte lova. Läkaren gör först en egen bedömning. Centralstimulerande läkemedel skrivs ut tidigast när en kroppslig undersökning är gjord och finns i journalen. Ibland passar en annan behandling bättre, eller så behöver något annat behandlas först."),
        ("Måste jag komma till Göteborg?", "Oftast inte. Samtalen kan ske via video. Den kroppsliga undersökningen görs däremot på plats: på vår mottagning i Göteborg eller på en extern mottagning som vi samarbetar med."),
        ("Jag har nyligen gjort en kroppslig undersökning. Räcker den?", "Kanske. Ladda upp dokumentationen i Kaddio före besöket, så avgör läkaren om den räcker eller om undersökningen behöver göras om."),
        ("Räcker min utredning?", "Läkaren läser utredningen och bedömer om underlaget räcker för diagnos och behandling. Ibland behöver den kompletteras. Du får veta vad som saknas och varför."),
        ("Kan ni förnya mitt nuvarande recept direkt?", "Nej, inte utan en egen bedömning. Behåll kontakten med din nuvarande läkare tills vi har gett besked om vi kan ta över."),
        ("Kan jag fortsätta hos min psykolog?", "Ja. Om du vill kan läkaren ha kontakt med din psykolog, med ditt samtycke."),
        ("Gäller högkostnadsskyddet?", "Nej, inte för besöken. Vi är en privat mottagning utan avtal med regionen, och besöken betalas av dig själv."),
    ]
    body = page_hero(s, p, "Behandling vid ADHD", "Har du redan en ADHD-diagnos?",
                     "Träffa en psykiater som ser helheten och följer upp din behandling. Via video i hela Sverige eller på mottagningen i Göteborg, med samma läkare vid återbesöken.",
                     crumbs=f'<a href="{h("/adhd/")}">ADHD</a> / Behandling', cta=False) + f"""
<section><div class="wrap">
<div class="section-head"><h2>Vilken väg passar dig?</h2></div>
<div class="grid">
<div class="card"><span class="eyebrow">Ingen pågående behandling</span><h3>Du har en diagnos men ingen läkare</h3>
<p class="grow">Boka ett nybesök på 90 minuter och ladda upp ditt utredningsutlåtande i Kaddio före besöket. Läkarens genomgång av utlåtandet ingår i nybesöket. Om du har mycket journalmaterial får du en tidsuppskattning och ett pris i förväg. Du behöver ingen remiss.</p>
<div class="price-row"><span>Nybesök, 90 minuter</span><strong>3 500 kr</strong></div>
<div class="actions"><a class="btn btn-primary" href="#lakare">Välj läkare och tid</a></div></div>
<div class="card"><span class="eyebrow">Pågående behandling</span><h3>Du har redan läkemedel från en annan mottagning</h3>
<p class="grow">Börja med en journalgranskning. Läkaren läser din journal och utredning och ger besked om vi kan ta över och vilket nybesök som passar. Nybesöket betalas separat.</p>
<div class="price-row"><span>Journalgranskning, 30 minuter</span><strong>1 500 kr</strong></div>
<div class="actions"><a class="btn btn-ghost" href="{CONTACT_FORM}">Skriv till oss</a></div></div>
</div>
</div></section>
<section><div class="wrap prose">
<h2>Har du gjort din ADHD-utredning hos oss?</h2>
<p>Då känner läkaren dig redan och du behöver inget nybesök. Behandlingen ingår inte i utredningens pris. Du betalar för varje besök, och recept som skrivs vid besöket ingår.</p>
<ol>
<li><b>Start: 60 minuter, 2 500 kr.</b> Ni går igenom vilka läkemedel som kan passa dig och gör en plan för behandlingen.</li>
<li><b>Upptrappning: 30 minuter, 1 500 kr per besök.</b> Dosen höjs stegvis, med ett kort återbesök vid varje dosändring. Ibland behöver ni byta läkemedel. Därför varierar antalet besök.</li>
<li><b>Stabil behandling: 30 minuter, 1 500 kr var sjätte månad.</b> Recept skrivs normalt för tre månader i taget. Receptförnyelse mellan besöken kostar 450 kr.</li>
</ol>
<p>Har du gjort utredningen någon annanstans börjar du med ett nybesök. Därefter gäller samma steg och priser för upptrappning och uppföljning.</p>
</div></section>
<section class="band-white"><div class="wrap prose">
<h2>ADHD är ofta inte hela bilden</h2>
<p>Många med ADHD har också ångest, nedstämdhet eller sömnproblem. Därför börjar vi inte med ett recept, utan med att förstå hur dina besvär hänger ihop. Sedan behandlar vi dem i den ordning som passar dig.</p>
<h2>Så går det till</h2>
<ol>
<li><b>Nybesök.</b> Läkaren går igenom utredningen, din hälsa, tidigare behandling och andra besvär. Ni bestämmer vad som behöver behandlas först.</li>
<li><b>Kroppslig undersökning.</b> Den behövs innan centralstimulerande läkemedel kan sättas in: hjärta och lungor, blodtryck, puls, längd och vikt. På mottagningen ingår den i nybesöket. Efter ett videobesök bokas den separat.</li>
<li><b>Behandling.</b> Om läkemedel är rätt för dig provar ni ut dosen steg för steg, med ett återbesök på 30 minuter vid varje dosändring. Blodtryck och puls följs vid varje dosändring. Du kan ofta mäta hemma eller på apotek.</li>
<li><b>Uppföljning.</b> När behandlingen fungerar ses ni minst var sjätte månad. Läkaren följer effekt, biverkningar, blodtryck och puls, och hur du mår i övrigt.</li>
</ol>
<h2>Vad kostar det?</h2>
<p>Du betalar för varje besök. Vi har inga paket och ingen bindningstid. Hur många besök du behöver beror på din situation.</p>
</div>
<div class="wrap" style="margin-top:24px">
{table("Priser vid behandling av ADHD", [
    ("Nybesök, via video eller på mottagningen", "90 min", "3 500 kr"),
    ("Kroppslig undersökning vid nybesök på mottagningen", "–", "Ingår"),
    ("Kroppslig undersökning efter videobesök, i Göteborg eller på extern mottagning", "–", "1 500 kr"),
    ("Start av behandling efter ADHD-utredning hos oss", "60 min", "2 500 kr"),
    ("Återbesök vid upptrappning och uppföljning, recept ingår", "30 min", "1 500 kr"),
    ("Receptförnyelse mellan besöken", "–", "450 kr"),
])}
<p class="muted" style="margin-top:16px">Läkemedel och eventuella prover betalas separat. Se alla <a href="{h('/priser/')}">priser</a>.</p>
</div></section>
<section><div class="wrap">
<div class="section-head"><h2 id="lakare">Boka nybesök, 90 minuter</h2><p class="muted">Välj läkare. Du kommer direkt till lediga tider.</p></div>
{doctors_grid(s, p, only90=True)}
</div></section>
<section class="band-white"><div class="wrap">
<div class="section-head"><h2>Vanliga frågor</h2></div>
{faq(qa)}
</div></section>
<section><div class="wrap">{NOT_FOR_US}</div></section>
{cta_band(s, p)}"""
    s.write(p, layout(s, p, "ADHD-behandling för vuxna med diagnos – online | Lillakliniken",
                      "Har du redan en ADHD-diagnos? Träffa en psykiater som bedömer helheten och följer upp behandlingen. Via video i hela Sverige eller i Göteborg. Nybesök 3 500 kr.",
                      body, jsonld=faq_jsonld(qa)))


def condition(s, p, eyebrow, title, lead, sections, meta_title, meta_desc, faqs=None):
    body = page_hero(s, p, eyebrow, title, lead, crumbs=eyebrow)
    body += '<section><div class="wrap prose">' + "".join(f"<h2>{h2}</h2>{html}" for h2, html in sections) + "</div></section>"
    if faqs:
        body += f'<section class="band-white"><div class="wrap"><div class="section-head"><h2>Vanliga frågor</h2></div>{faq(faqs)}</div></section>'
    body += f'<section><div class="wrap">{NOT_FOR_US}</div></section>' + cta_band(s, p)
    s.write(p, layout(s, p, meta_title, meta_desc, body))


def conditions(s):
    condition(s, "/depression/", "Depression", "Depression – även när tidigare behandling inte hjälpt",
              "Specialistpsykiatrisk bedömning och behandling av depression, från lindrig till långvarig eller svårbehandlad.",
              [("När kan du behöva träffa en psykiater?", "<p>Om nedstämdheten håller i sig, påverkar arbete och relationer eller inte blivit bättre trots behandling, kan en specialistpsykiatrisk bedömning hjälpa. Särskilt när det finns samsjuklighet eller när diagnosen är oklar.</p>"),
               ("Vad vi gör", "<ul><li>En grundlig medicinsk och psykiatrisk helhetsbedömning</li><li>Genomgång av tidigare behandling, doser och effekter</li><li>Plan för läkemedelsbehandling och uppföljning</li><li>Hänvisning till psykologisk behandling när det behövs</li></ul>"),
               ("Svårbehandlad depression", "<p>När flera behandlingar inte gett tillräcklig effekt behövs ofta en ny bedömning av diagnos, samsjuklighet och behandlingsval. Det är ett område där vi har särskild klinisk och forskningsmässig erfarenhet.</p>")],
              "Depression – psykiater online och i Göteborg | Lillakliniken",
              "Bedömning och behandling av depression, även svårbehandlad, hos specialistläkare i psykiatri. Online i hela Sverige.",
              [("Hur snabbt får jag tid?", "Du ser lediga tider direkt i bokningen."), ("Kan jag fortsätta hos min nuvarande psykolog?", "Ja. Läkaren kan samarbeta med din psykolog eller annan vårdgivare om du vill.")])
    condition(s, "/second-opinion/", "Second opinion", "Second opinion och oklar diagnos",
              "När symtomen är blandade eller oklara, när du fått olika besked eller när du vill ha en ny medicinsk helhetsbedömning av en specialistläkare i psykiatri.",
              [("Vem passar det för?", "<ul><li>Dig som har flera diagnoser och vill förstå helheten</li><li>Dig som har provat behandling utan tillräcklig effekt</li><li>Dig som vill ha en oberoende bedömning innan du fattar ett beslut om behandling</li></ul>"),
               ("Så går det till", "<p>Boka ett nybesök på 90 minuter. Ta gärna med sammanfattningar av tidigare journaler och utredningar. Du får en bedömning och, om du vill, en skriftlig sammanfattning som du kan ta med till din vårdgivare.</p>")],
              "Second opinion psykiatri – ny bedömning | Lillakliniken",
              "Second opinion och bedömning vid oklar diagnos hos specialistläkare i psykiatri. Online i hela Sverige.")


SOURCES_ANXIETY = """<h2>Källor</h2>
<ul>
<li><a href="https://doi.org/10.1080/15622975.2022.2086295">WFSBP 2022: internationella riktlinjer för behandling av ångestsyndrom</a></li>
<li><a href="https://doi.org/10.1186/1471-244X-14-S1-S1">Katzman m.fl. 2014: kanadensiska riktlinjer för ångestsyndrom</a></li>
<li><a href="https://www.socialstyrelsen.se/contentassets/5e4ef79d53d34793b4119029c1253bff/2021-4-7339.pdf">Socialstyrelsen: Nationella riktlinjer för vård vid depression och ångestsyndrom</a></li>
<li><a href="https://www.1177.se/sjukdomar--besvar/psykiska-sjukdomar-och-besvar/angest/paniksyndrom/">1177: Paniksyndrom</a></li>
<li><a href="https://doi.org/10.1136/bmj-2021-066084">Chawla m.fl., BMJ 2022: läkemedel vid paniksyndrom</a></li>
<li><a href="https://doi.org/10.1002/14651858.CD011004.pub2">Pompoli m.fl., Cochrane 2016: psykologisk behandling vid paniksyndrom</a></li>
</ul>
<p class="muted">Texten är allmän information och ersätter inte en egen läkarbedömning.</p>"""


def anxiety(s):
    p = "/angest/"
    h = lambda t: s.href(p, t)
    faqs = [
        ("Är min ångest tillräckligt allvarlig för en psykiater?", "Du behöver inte vara svårt sjuk. Det räcker att ångesten begränsar din vardag, att den kommer tillbaka eller att du vill förstå vad den beror på."),
        ("Behöver jag ha provat samtalsbehandling först?", "Nej. En del kommer till oss efter terapi som inte har räckt, andra innan de har provat något. Läkaren går igenom vad som är rimligt att börja med för dig."),
        ("Kan jag fortsätta hos min psykolog?", "Ja, gärna. Läkemedel och psykologisk behandling kan användas var för sig eller tillsammans. Om du vill kan läkaren samarbeta med din psykolog."),
        ("Måste jag ta läkemedel?", "Nej. Läkaren berättar vilka alternativ som finns och vad de innebär. Ni kommer fram till planen tillsammans."),
        ("Skriver ni ut lugnande läkemedel?", "Bensodiazepiner kan ge beroende, och Socialstyrelsens riktlinjer avråder från dem vid bland annat paniksyndrom och generaliserat ångestsyndrom. De är därför inte en behandling du kan räkna med att få hos oss. Tar du redan sådana läkemedel ska du inte sluta tvärt, utan ta upp det med läkaren."),
        VAD_AR_PSYKIATER,
    ]
    body = page_hero(s, p, "Ångest", "När ångesten tar för stor plats",
                     "Många med ångest hamnar mellan stolarna: för komplicerat för vårdcentralen, men inte tillräckligt akut för den specialiserade psykiatrin. Hos oss träffar du en läkare som är specialist i psykiatri, online i hela Sverige eller i Göteborg.",
                     crumbs="Ångest") + f"""
<section><div class="wrap prose">
<h2>Känner du igen dig?</h2>
<ul>
<li>Du får plötsliga attacker med hjärtklappning, andnöd eller yrsel</li>
<li>Du oroar dig nästan hela tiden och har svårt att slappna av eller sova</li>
<li>Du undviker resor, affärer, möten eller att vara ensam</li>
<li>Du har sökt vård för hjärtat eller magen, men proverna har sett bra ut</li>
<li>Du har gått i terapi eller provat läkemedel utan att bli tillräckligt bra</li>
</ul>
<h2>Ångest är inte en enda sak</h2>
<p>Ångest är en normal reaktion på hot. Den blir ett ångestsyndrom när den är för stark, kommer för ofta eller hindrar dig från att leva som du vill. Vilken sorts ångest det gäller påverkar vilken behandling som passar.</p>
<ul>
<li><b><a href="{h('/panikangest/')}">Panikångest</a>:</b> plötsliga attacker och rädsla för att få en ny</li>
<li><b>Generaliserat ångestsyndrom:</b> ihållande oro för många olika saker, ofta med spända muskler och dålig sömn</li>
<li><b>Social ångest:</b> stark rädsla för att bli granskad eller göra bort sig</li>
<li><b>Agorafobi:</b> rädsla för platser där det känns svårt att ta sig därifrån eller få hjälp</li>
</ul>
<h2>Varför en läkare?</h2>
<p>Ångest kommer ofta tillsammans med något annat, till exempel depression, ADHD, trauma eller sömnproblem. Kroppsliga sjukdomar, koffein, alkohol och vissa läkemedel kan också ge eller förstärka ångest. En psykiater kan bedöma helheten, ta ställning till om prover behövs och behandla med läkemedel när det är motiverat.</p>
<h2>Vilken behandling finns?</h2>
<p>Både antidepressiva läkemedel (SSRI/SNRI) och kognitiv beteendeterapi (KBT) är förstahandsbehandlingar vid ångestsyndrom, enligt internationella riktlinjer. Vad som passar dig beror på typen av ångest, vad du har provat tidigare och vad du själv föredrar. Ibland är en kombination bäst.</p>
<p>Antidepressiva läkemedel används även vid ångest utan depression. Effekten kommer oftast efter några veckor, och därför är uppföljningen en viktig del.</p>
<p>Hos oss gör en psykiater bedömningen, behandlar med läkemedel när det behövs och följer upp. Om KBT är rätt för dig säger vi det, och hjälper dig att veta vad du ska söka efter.</p>
</div></section>
<section class="band-white"><div class="wrap">
<div class="section-head"><h2>Så arbetar vi</h2></div>
{approach_steps()}
</div></section>
<section><div class="wrap"><div class="section-head"><h2>Vanliga frågor</h2></div>{faq(faqs)}</div></section>
<section><div class="wrap">{NOT_FOR_US}</div></section>
<section class="band-white"><div class="wrap prose">{SOURCES_ANXIETY}</div></section>
""" + cta_band(s, p)
    s.write(p, layout(s, p, "Ångest – hjälp av psykiater online och i Göteborg | Lillakliniken",
                      "Ångest som begränsar vardagen eller inte blivit bättre av behandling? Bedömning hos specialistläkare i psykiatri, online i hela Sverige och i Göteborg.",
                      body, jsonld=faq_jsonld(faqs)))


def panic(s):
    p = "/panikangest/"
    h = lambda t: s.href(p, t)
    faqs = [
        ("Är en panikattack farlig?", "Själva panikattacken är inte farlig, även om den kan kännas livshotande. Men ny eller stark bröstsmärta, svår andnöd eller svimning ska bedömas akut. Ring 112 om du är osäker på om det är hjärtat."),
        ("Hur länge håller en panikattack i sig?", "Ofta några minuter. Den går över av sig själv, men du kan känna dig trött och orolig en stund efteråt."),
        ("Kan man få panikattacker utan anledning?", "Ja. Vid paniksyndrom kommer en del attacker helt oväntat, även i vila. Andra utlöses av en viss plats eller situation."),
        ("Jag har gått i KBT men har fortfarande attacker. Vad kan jag göra?", "Då är det klokt med en ny bedömning. Läkaren går igenom om diagnosen stämmer, hur behandlingen såg ut, om något annat bidrar och om läkemedel kan vara ett alternativ eller ett tillägg."),
        ("Kan jag ha besöket via video om jag har svårt att ta mig hemifrån?", "Ja. Nybesök och återbesök finns via video i hela Sverige. Om läkaren bedömer att du behöver undersökas på plats får du veta hur det kan ordnas."),
    ]
    body = page_hero(s, p, "Panikångest", "Panikattacker som kommer tillbaka går att behandla",
                     "Hjärtat rusar, du får inte luft och det känns som att du ska dö. Här kan du läsa om vad som händer, vilken hjälp som finns och när det är bra att träffa en psykiater.",
                     crumbs=f'<a href="{h("/angest/")}">Ångest</a> / Panikångest') + f"""
<section><div class="wrap prose">
<h2>Vad är en panikattack?</h2>
<p>En panikattack är en plötslig våg av stark rädsla som når sin topp inom några minuter. Kroppen reagerar som vid fara, fast det inte finns något hot. Vanliga symtom är:</p>
<ul>
<li>hjärtklappning, tryck över bröstet eller andnöd</li>
<li>yrsel, svettningar, skakningar eller stickningar</li>
<li>overklighetskänsla</li>
<li>rädsla för att dö, svimma eller tappa kontrollen</li>
</ul>
<p>Många tror första gången att det är en hjärtinfarkt. Är du osäker, eller är symtomen nya, ska du söka vård akut.</p>
<h2>När blir det paniksyndrom?</h2>
<p>Många får någon enstaka panikattack i livet. Vid paniksyndrom kommer attackerna tillbaka, och du börjar oroa dig för nästa eller ändra ditt liv för att undvika den. Så kan livet bli mindre, även de dagar du inte har någon attack.</p>
<p>Utvecklingen följer ofta samma mönster. Läs om <a href="{h('/panikens-vag/')}">panikens väg</a>. Där ser du de olika stegen och vad som kan hjälpa i varje steg.</p>
<h2>Vilken behandling hjälper?</h2>
<p>Både antidepressiva läkemedel och KBT är förstahandsbehandlingar vid paniksyndrom, enligt internationella riktlinjer. Vad som passar bäst beror på dina besvär, vad du har provat och vad du själv föredrar.</p>
<p><b>Läkemedel.</b> Antidepressiva läkemedel, oftast av typen SSRI, kan minska attackerna. De kan ge biverkningar och ibland mer oro i början. Därför planerar läkaren starten och följer upp hur det går.</p>
<p><b>KBT.</b> Du lär dig förstå kroppens signaler och närma dig det du undviker.</p>
<p>Behandlingarna kan också kombineras. Alla blir inte hjälpta av det första de provar, och då finns det fler steg att ta.</p>
<h2>När är det bra att träffa en psykiater?</h2>
<ul>
<li>Attackerna fortsätter trots terapi eller läkemedel</li>
<li>Du har också depression, ADHD, trauma eller stora sömnproblem</li>
<li>Du är osäker på om det verkligen är panikångest</li>
<li>Du vill diskutera läkemedel med en specialist, eller har haft besvärliga biverkningar</li>
<li>Du undviker allt mer och kommer inte vidare</li>
</ul>
<p>Läs också om <a href="{h('/angest/')}">andra former av ångest</a> och om hur en <a href="{h('/second-opinion/')}">second opinion</a> går till.</p>
</div></section>
<section class="band-white"><div class="wrap">
<div class="section-head"><h2>Så arbetar vi</h2></div>
{approach_steps()}
</div></section>
<section><div class="wrap"><div class="section-head"><h2>Vanliga frågor</h2></div>{faq(faqs)}</div></section>
<section><div class="wrap">{NOT_FOR_US}</div></section>
<section class="band-white"><div class="wrap prose">{SOURCES_ANXIETY}</div></section>
""" + cta_band(s, p)
    s.write(p, layout(s, p, "Panikångest och panikattacker – hjälp av psykiater | Lillakliniken",
                      "Panikattacker som kommer tillbaka? Läs om symtom, KBT och läkemedel, och när du bör träffa en psykiater. Online i hela Sverige och i Göteborg.",
                      body, jsonld=faq_jsonld(faqs)))


def panic_march(s):
    p = "/panikens-vag/"
    h = lambda t: s.href(p, t)
    body = page_hero(s, p, "Panikångest", "Panikens väg – från första attacken till ett liv som krymper",
                     "Paniksyndrom börjar ofta med en enda oväntad attack. Det som sedan begränsar livet är sällan bara attackerna, utan allt som växer fram runt dem.",
                     crumbs=f'<a href="{h("/angest/")}">Ångest</a> / <a href="{h("/panikangest/")}">Panikångest</a> / Panikens väg', cta=False) + f"""
<section><div class="wrap">
<p style="margin-bottom:30px">Av Giuseppe Guerriero, specialistläkare i psykiatri</p>
<ol class="steps">
<li><b>Den första attacken</b><span>Hjärtat rusar och andningen känns fel, ofta utan tydlig orsak. Många söker akut och får höra att hjärtat är friskt.</span></li>
<li><b>Rädslan för nästa</b><span>Mellan attackerna börjar du vänta på en ny. Du känner efter i kroppen och reagerar på varje hjärtslag.</span></li>
<li><b>Undvikandet</b><span>Bussen, kön eller mötet börjar väcka ångest. Du undviker dem, eller går bara dit med någon du litar på. Det lindrar för stunden men gör rädslan starkare.</span></li>
<li><b>Livet krymper</b><span>Det trygga området blir mindre, och för en del blir det svårt att lämna hemmet ensam (agorafobi). Många tappar hoppet, och en del blir deprimerade.</span></li>
</ol>
</div></section>
<section class="band-white"><div class="wrap prose">
<h2>Alla går inte igenom alla steg</h2>
<p>Panikens väg, som ibland kallas panikmarschen, är en modell och inte ett öde. En del stannar vid något steg, andra upplever stegen i en annan ordning, och agorafobi kan finnas utan panikattacker. I en studie som följde ungdomar efter deras första panikattack var svåra och oväntade attacker kopplade till mer agorafobi och nedstämdhet senare. Modellen hjälper oss att förstå var du är just nu och vad som driver besvären.</p>
<h2>Varför stegen spelar roll för behandlingen</h2>
<p>Olika delar av problemet kan behöva olika hjälp:</p>
<ul>
<li><b>Attackerna</b> kan bli färre eller upphöra med läkemedel, oftast ett antidepressivt läkemedel av typen SSRI. KBT kan också minska dem.</li>
<li><b>Rädslan och undvikandet</b> behandlas med KBT, där du steg för steg närmar dig det du har börjat undvika.</li>
<li><b>Depression</b>, eller alkohol som används för att dämpa ångesten, behöver tas med i planen från början, eftersom de kan påverka hur resten går.</li>
</ul>
<p>Både SSRI och KBT är förstahandsbehandlingar enligt internationella riktlinjer. Vad som passar dig avgör vi efter en bedömning.</p>
<h2>Målet är inte att ”hantera” attackerna</h2>
<p>Många patienter säger till mig att de har lärt sig hantera sin panik. Men de åker fortfarande inte buss, reser inte och är inte gärna ensamma. Då styr paniken fortfarande livet.</p>
<p>Mitt mål är därför att attackerna ska upphöra helt, inte bara bli färre. Så länge de kommer oväntat får hjärnan gång på gång bekräftat att faran är verklig, och då blir det mycket svårt att våga mer. Jag börjar därför oftast med läkemedel och följer upp tills attackerna är borta.</p>
<p>När kroppen inte längre larmar börjar många av sig själva göra det de har undvikit.</p>
<h3>Behövs även psykoterapi?</h3>
<p>Studier visar att läkemedel och KBT tillsammans ofta ger bättre resultat än läkemedel ensamt. Min erfarenhet är samtidigt att alla inte behöver båda. När läkemedelsbehandlingen fungerar väl räcker den ibland. Det beror på hur svåra besvären är, hur du svarar på behandlingen och hur mycket agorafobin begränsar ditt liv. Om du fortfarande undviker saker när attackerna är borta rekommenderar jag KBT med exponering.</p>
<p>KBT kräver tid, engagemang och en terapeut som kan metoden. För en del är läkemedel ett enklare första steg. Men behandlingen är inte klar när attackerna är borta: vi planerar tillsammans hur länge du ska fortsätta och hur du trappar ut, eftersom besvären annars kan komma tillbaka.</p>
<p>Alla blir inte helt fria från attacker, men det är det vi siktar mot.</p>
<h2>Andningen, hjärnstammen och panik</h2>
<p>Många med panikångest beskriver att det börjar i andningen: luften räcker inte till. Forskare har länge undersökt varför.</p>
<h3>Kroppens larm för kvävning</h3>
<p>När du andas bildas koldioxid som kroppen gör sig av med. Hjärnstammen, den del av hjärnan som sköter andning och hjärtrytm utan att du tänker på det, känner av om koldioxiden stiger. Det är ett livsviktigt larm. Enligt en teori från 1993 är larmet för känsligt hos en del personer med paniksyndrom. Då kan det gå i gång fast det finns gott om luft.</p>
<h3>Vad studierna visar</h3>
<ul>
<li><b>Koldioxid kan utlösa panik.</b> I studier får deltagarna andas in luft med extra koldioxid under kontrollerade former. Personer med paniksyndrom får då panikattacker klart oftare än friska personer.</li>
<li><b>Andningen skiljer sig även i vila.</b> I en metaanalys som jag var med och skrev andades personer med paniksyndrom i genomsnitt mer och mer oregelbundet, med fler suckar, än personer utan.</li>
<li><b>Behandling kan dämpa reaktionen.</b> I en studie med 123 patienter minskade känsligheten för koldioxid redan efter en vecka med antidepressiva läkemedel.</li>
</ul>
<h3>Vad vi ännu inte vet</h3>
<p>I en översikt från 2014 gick jag och mina kollegor igenom studier där man avbildat hjärnan. Vi fann preliminära tecken på att hjärnstammen och dess serotoninsystem är inblandade vid panik, men studierna var få och hade brister. Känslighet för koldioxid finns också vid andra tillstånd, till exempel social ångest. Den förklarar alltså inte all panik och kan inte användas som ett test för att ställa diagnos.</p>
<p>Det viktiga för dig är att symtomen är verkliga. Vid en panikattack kan känslan av att inte få luft komma från ett larm som reagerar för starkt, inte från att du håller på att kvävas.</p>
<p><b>Prova inte detta själv.</b> Koldioxidtestet används i forskning, under övervakning. Vi använder det inte på mottagningen. Andas inte i påse, och försök inte framkalla en attack på egen hand.</p>
<h2>När ska du söka hjälp?</h2>
<p>Du behöver inte vänta tills livet har krympt. Sök hjälp om du oroar dig för nästa attack, börjar undvika saker eller inte har blivit bättre av den behandling du fått. Är attacken ny, eller har du bröstsmärta, svår andnöd eller svimmar, ska du söka vård akut eller ringa 112.</p>
<p>Läs mer om <a href="{h('/panikangest/')}">panikångest och behandling</a> eller <a href="{h('/lakare/')}">våra läkare</a>.</p>
<h2>Källor</h2>
<ul>
<li><a href="https://old.jpsychopathol.it/wp-content/uploads/2015/07/11Perna1.pdf">Perna G. Panic disorder: from psychopathology to treatment. Journal of Psychopathology 2012</a></li>
<li><a href="https://doi.org/10.1016/j.janxdis.2003.11.001">Wilson KA, Hayward C. A prospective evaluation of agoraphobia and depression symptoms following panic attacks in a community sample of adolescents. Journal of Anxiety Disorders 2005</a></li>
<li><a href="https://doi.org/10.1016/j.jad.2012.08.034">Grassi M, Caldirola D, Vanni G, Guerriero G m.fl. Baseline respiratory parameters in panic disorder: a meta-analysis. Journal of Affective Disorders 2013</a></li>
<li><a href="https://doi.org/10.2174/1871527313666140612112923">Perna G, Guerriero G, Brambilla P, Caldirola D. Panic and the brainstem: clues from neuroimaging studies. CNS &amp; Neurological Disorders – Drug Targets 2014</a></li>
<li><a href="https://doi.org/10.1001/archpsyc.1993.01820160076009">Klein DF. False suffocation alarms, spontaneous panics, and related conditions. Archives of General Psychiatry 1993</a></li>
<li><a href="https://doi.org/10.1097/00004714-200206000-00011">Perna G m.fl. Antipanic drug modulation of 35% CO2 hyperreactivity and short-term treatment outcome. Journal of Clinical Psychopharmacology 2002</a></li>
<li><a href="https://doi.org/10.1016/j.jpsychires.2020.11.032">Tural U, Iosifescu DV. A systematic review and network meta-analysis of carbon dioxide provocation in psychiatric disorders. Journal of Psychiatric Research 2021</a></li>
<li><a href="https://doi.org/10.1002/14651858.CD004364.pub2">Furukawa TA m.fl. Combined psychotherapy plus antidepressants for panic disorder with or without agoraphobia. Cochrane 2007</a></li>
<li><a href="https://doi.org/10.1136/bmj.j3927">Batelaan NM m.fl. Risk of relapse after antidepressant discontinuation in anxiety disorders, obsessive-compulsive disorder, and post-traumatic stress disorder. BMJ 2017</a></li>
<li><a href="https://doi.org/10.1080/15622975.2022.2086295">WFSBP 2022: internationella riktlinjer för behandling av ångestsyndrom</a></li>
<li><a href="https://doi.org/10.1186/1471-244X-14-S1-S1">Katzman m.fl. 2014: kanadensiska riktlinjer för ångestsyndrom</a></li>
<li><a href="https://www.socialstyrelsen.se/contentassets/5e4ef79d53d34793b4119029c1253bff/2021-4-7339.pdf">Socialstyrelsen: Nationella riktlinjer för vård vid depression och ångestsyndrom</a></li>
</ul>
<p class="muted">Texten är allmän information och ersätter inte en egen läkarbedömning.</p>
</div></section>
""" + cta_band(s, p)
    s.write(p, layout(s, p, "Panikens väg – så utvecklas panikångest | Lillakliniken",
                      "Från första panikattacken till undvikande och agorafobi. Psykiatern Giuseppe Guerriero förklarar panikångest steg för steg och vad som kan hjälpa.",
                      body))


def rx(s):
    p = "/recept-intyg-remiss/"
    h = lambda t: s.href(p, t)
    body = page_hero(s, p, "För patienter", "Recept, intyg och remiss",
                     "För dig som redan är patient hos oss. Allt beställs digitalt och hanteras inom 48 timmar på vardagar.",
                     crumbs="Recept, intyg och remiss", cta=False) + f"""
<section><div class="wrap prose">
<h2>Receptförnyelse</h2>
<p>Receptförnyelse innebär alltid en medicinsk bedömning av läkare, som går igenom journal, tidigare ordinationer och behandlingsplan. Avgiften (450 kr) gäller bedömningen, även om receptet inte förnyas.</p>
<p>Så går det till: du loggar in med BankID, går till Tidsbokning och väljer <b>Förskrivningsförnyelse</b> och din läkare. Du betalar 450 kr vid beställningen. Därefter fyller du i ett kort formulär om vilket läkemedel det gäller och hur du mår. Din läkare går igenom begäran inom 48 timmar på vardagar.</p>
<p><a class="btn btn-primary" href="{LOGIN}">Logga in och begär receptförnyelse</a></p>
<div class="note">
<h3 style="font-size:1.1rem">Beställer du för en patient?</h3>
<p>Är du sjuksköterska i hemsjukvården, personal på ett boende, god man eller annat ombud skickar du receptbegäran via vårt <a href="{CONTACT_FORM}">kontaktformulär</a> – det kräver inget BankID. Ange patientens namn och personnummer, vilka läkemedel och doser det gäller, när de tar slut, hur läkemedlen förvaras samt ditt namn, din roll och hur vi når dig. Formuläret är krypterat, så du kan skriva patientuppgifter där. Vi svarar inom två arbetsdagar. Avgiften för receptbedömning faktureras patienten.</p>
</div>
<p><b>Boka i stället en tid om</b></p>
<ul>
<li>läkaren tidigare har sagt att återbesök krävs innan nästa recept</li>
<li>du önskar dosändring eller nytt läkemedel</li>
<li>du har nya eller försämrade symtom</li>
<li>du behöver en akut bedömning – ring då 1177 eller 112</li>
</ul>
<p>För narkotikaklassade läkemedel skickas begäran normalt tidigast en vecka innan läkemedlet tar slut, om inte annat har överenskommits med läkaren.</p>
<h2>Intyg och utlåtanden</h2>
<p>Intyg är inte patientbesök och bokas separat. Läkaren skriver intyg utifrån en medicinsk bedömning och journalen. Intyg som i första hand ska användas av någon annan än vården, till exempel Transportstyrelsen, färdtjänst, försäkringsbolag, arbetsgivare eller förskola, är momspliktiga (25 %). Underlag som behövs för din fortsatta vård är momsfria.</p>
<ul>
<li>Sjukintyg till Försäkringskassan (FK7804)</li>
<li>Läkarutlåtande för aktivitets- eller sjukersättning</li>
<li>Läkarintyg till Transportstyrelsen</li>
<li>Färdtjänstintyg</li>
<li>Rättsligt intyg och medicinskt underlag</li>
<li>Specialistunderlag för din fortsatta vård</li>
<li>Läkarintyg till försäkringsbolag, arbetsgivare eller lärosäte</li>
<li>Läkarintyg för förskola</li>
<li>Reseintyg för läkemedel</li>
<li>Medicinsk sammanfattning på begäran</li>
</ul>
<h2>Remiss och provtagning</h2>
<p>Läkaren kan skriva remiss till annan vårdgivare eller till provtagning. Standardprover tas hos SYNLAB eller samarbetspartner och kostar 500 kr för provtagning och analyser. Remiss som skrivs utan läkarbesök kostar 750 kr. Prover hos annat laboratorium, t.ex. Sahlgrenska, kostar laboratoriets pris plus 150 kr och betalas i förskott.</p>
<p>Priser för intyg och remiss finns på <a href="{h('/priser/')}">prissidan</a>.</p>
<p><a class="btn btn-ghost" href="{LOGIN}">Logga in och beställ</a></p>
</div></section>"""
    s.write(p, layout(s, p, "Recept, intyg och remiss | Lillakliniken",
                      "Receptförnyelse, intyg och remisser för patienter hos Lillakliniken. Beställ digitalt med BankID – hanteras inom 48 timmar på vardagar.", body))


def prices(s):
    p = "/priser/"
    h = lambda t: s.href(p, t)

    body = page_hero(s, p, "Priser", "Priser",
                     "Vi är en privat mottagning utan avtal med regionen. Högkostnadsskyddet gäller inte. Alla priser i svenska kronor.",
                     crumbs="Priser", cta=False) + f"""
<section><div class="wrap" style="display:flex;flex-direction:column;gap:24px">
{PAY_NOTICE}
<div class="note"><strong>Vad ingår i tiden?</strong><p>När du bokar ett läkarbesök är tiden läkarens hela arbetstid för besöket. Den räcker både till mötet med dig och till efterarbetet: journal, recept och planering av uppföljningen. I tabellen ser du ungefär hur länge du träffar läkaren.</p></div>
{table("Läkarbesök", [('Nybesök hos specialistläkare i psykiatri<span class="cell-note">Cirka 50 min med läkaren. Eventuella recept ingår.</span>', "60 min", "2 500 kr"), ('Nybesök vid mer komplex frågeställning<span class="cell-note">Cirka 75 min med läkaren. Eventuella recept ingår.</span>', "90 min", "3 500 kr"), ("Journalgranskning inför övertag av pågående behandling (före nybesöket)", "30 min", "1 500 kr"), ('Återbesök<span class="cell-note">Cirka 20 min med läkaren. Eventuella recept ingår.</span>', "30 min", "1 500 kr"), ('Återbesök<span class="cell-note">Cirka 35 min med läkaren. Eventuella recept ingår.</span>', "45 min", "2 000 kr"), ('Återbesök<span class="cell-note">Cirka 45 min med läkaren. Eventuella recept ingår.</span>', "60 min", "2 500 kr"), ("Telefonrådgivning", "20 min", "750 kr"), ("Anhörigkonsultation", "30 min", "1 500 kr"), ("Anhörigkonsultation", "60 min", "2 500 kr")])}
{table("Utredning", [("ADHD-utredning (psykolog och specialistläkare, inkl. läkarbesök 90 min)", "Flera besök", "26 900 kr")])}
{table("Recept, intyg och administration", [("Receptförnyelse", "–", "450 kr"), ("Kontakt med andra vårdgivare", "20 min", "750 kr"), ("Remissutfärdande", "15 min", "750 kr"), ("Specialistunderlag för vård", "20 min", "1 000 kr"), ("Läkarintyg till försäkringsbolag / arbetsgivare (inkl. moms)", "20 min", "1 250 kr"), ("Reseintyg för läkemedel (inkl. moms)", "20 min", "1 250 kr"), ("Läkarintyg för förskola (inkl. moms)", "20 min", "1 250 kr"), ("Sjukintyg FK7804", "30 min", "1 500 kr"), ("Medicinsk sammanfattning på begäran", "30 min", "1 500 kr"), ("Journalgenomgång av externa underlag inför intyg, utlåtande eller bedömning", "30 min", "1 500 kr"), ("Journalgenomgång av externa underlag", "60 min", "2 500 kr"), ("Journalgenomgång av externa underlag", "90 min", "3 500 kr"), ("Läkarutlåtande för aktivitets- eller sjukersättning", "60 min", "2 500 kr"), ("Färdtjänstintyg (inkl. moms)", "20 min", "1 875 kr"), ("Läkarintyg Transportstyrelsen (inkl. moms)", "30 min", "1 875 kr"), ("Rättsligt intyg / medicinskt underlag (inkl. moms)", "30 min", "1 875 kr")])}
{table("Provtagning och laboratorieprover", [("Provtagning och analyser av standardprover (SYNLAB)", "–", "500 kr"), ("Remiss utan läkarbesök (tillkommer)", "15 min", "750 kr"), ("Specialprover hos annat laboratorium, t.ex. Sahlgrenska (betalas i förskott)", "–", "Labbets pris + 150 kr")])}
{table("Kroppslig undersökning", [("Läkarundersökning på mottagningen i Göteborg, separat besök", "30 min", "1 500 kr"), ("Läkarundersökning på mottagningen inom en ADHD-utredning", "–", "Ingår"), ("Läkarundersökning på extern mottagning, även inom en ADHD-utredning (remiss ingår, betalas i förskott)", "–", "1 500 kr")])}
</div></section>
<section><div class="wrap prose">
<h2>Så fungerar provtagning</h2>
<ul>
<li>Läkaren skickar en elektronisk remiss. Du lämnar proverna på en ansluten provtagningsmottagning nära dig, se <a href="https://provio.nu/new-map/v2/lillaklinikenpsykiatricura/" target="_blank" rel="noopener">kartan över provtagningsställen</a>.</li>
<li>Provtagning och analyser av standardprover kostar 500 kr, oavsett var du lämnar proverna.</li>
<li>Om remissen skrivs vid ett bokat läkarbesök ingår remissen i besöket. Om den skrivs utan besök tillkommer 750 kr för remissutfärdande.</li>
<li>Prover som inte kan analyseras via SYNLAB skickas till annat laboratorium med pappersremiss. Då betalar du laboratoriets pris plus en administrativ avgift på 150 kr i förskott. Om laboratoriet debiterar ytterligare avgifter kan dessa tillkomma.</li>
<li>Normala provsvar meddelas i Kaddio och ingår i priset. Om svaren behöver diskuteras bokar vi ett uppföljande besök.</li>
</ul>
<h2>Kroppslig undersökning</h2>
<ul>
<li>Vid en ADHD-utredning och före behandling med centralstimulerande läkemedel behövs en kroppslig undersökning hos läkare: hjärta och lungor, blodtryck, puls, längd och vikt.</li>
<li>Undersökningen på vår mottagning i Göteborg ingår i ADHD-utredningen. Den ingår också i ett nybesök på 90 minuter på mottagningen. I övriga fall kostar den 1 500 kr som separat besök.</li>
<li>Bor du långt från Göteborg kan undersökningen göras på en extern mottagning som vi samarbetar med. Den kostar 1 500 kr, även vid en ADHD-utredning, och betalas i förskott. Remiss och administration ingår i priset.</li>
<li>Du kan också gå till en läkare som du väljer själv och skicka resultatet till oss. Då betalar du den läkaren direkt.</li>
</ul>
</div></section>
<section class="band-white"><div class="wrap prose">
<h2>Villkor</h2>
<ul>
<li>Läkarbesök betalas vid bokningen. {PAY_RULE}</li>
<li>Villkor för avbokning och ombokning framgår när du bokar.</li>
<li>Tiderna är ungefärliga. I läkarbesökens tid ingår läkarens efterarbete, till exempel journal och recept.</li>
<li>Intyg och administrativa tjänster är inte patientbesök och bokas separat.</li>
<li>Genomgång av journaler och utredningar från andra vårdgivare ingår i ADHD-utredningen och, vid kortare underlag, i besöket. Vid mer omfattande underlag, till exempel inför ett utlåtande, lämnar läkaren en tidsuppskattning (30, 60 eller 90 minuter) i förväg och bokar genomgången. Arbetet påbörjas när du eller beställaren har godkänt och betalat kostnaden. Underlag som i första hand ska användas av någon annan än vården är momspliktiga (25 %).</li>
</ul>
</div></section>
{cta_band(s, p)}"""
    s.write(p, layout(s, p, "Priser | Lillakliniken Psykiatri Cura",
                      "Priser hos Lillakliniken: nybesök hos psykiater 2 500 kr (60 min), återbesök från 1 500 kr, ADHD-utredning 26 900 kr.", body))


def doctors(s):
    p = "/lakare/"
    body = page_hero(s, p, "Våra läkare", "Specialistläkare i psykiatri",
                     "Alla våra läkare är psykiatriker, det vill säga läkare som är specialister på psykiska besvär och sjukdomar. Läkaren bedömer, beslutar och följer upp, och tar personligt medicinskt ansvar för sina patienter.",
                     crumbs="Våra läkare") + f"""
<section><div class="wrap">{doctors_grid(s, p)}</div></section>
<section class="band-white"><div class="wrap prose">
<h2>Läkare som vill arbeta med oss</h2>
<p>Vi välkomnar fler specialister i psykiatri i Sverige och Danmark. Du arbetar online i den omfattning som passar dig, och vi sköter bokning, betalning och administration. Skriv till <a href="mailto:{EMAIL}">{EMAIL}</a>.</p>
</div></section>
{cta_band(s, p)}"""
    s.write(p, layout(s, p, "Våra läkare | Lillakliniken Psykiatri Cura",
                      "Möt Lillaklinikens specialistläkare i psykiatri: Giuseppe Guerriero, Nikolai Magerkurth och Cecilia Mircica.", body, jsonld=doctors_jsonld()))


def contact(s):
    p = "/kontakt/"
    body = page_hero(s, p, "Kontakt", "Kontakt",
                     "Vi har ingen telefonmottagning. Skriv till oss via vårt säkra kontaktformulär – det kräver inget BankID, och meddelandet hamnar direkt hos oss i journalsystemet.",
                     crumbs="Kontakt", cta=False) + f"""
<section><div class="wrap">
<div class="grid grid-3">
<div class="card"><h3>Skriv till oss</h3><p class="grow">Gäller det pris eller bokning? Svaret finns oftast redan bland <a href="{s.href(p, '/vanliga-fragor/')}">vanliga frågor</a>. Frågor om vård, recept, intyg eller bokning – ny patient eller redan patient. Meddelandet hamnar säkert hos oss i journalsystemet. Vi svarar inom två arbetsdagar.</p><a class="btn btn-primary" href="{CONTACT_FORM}">Öppna kontaktformuläret</a><a class="small" href="{LOGIN}">Redan patient? Logga in med BankID →</a></div>
<div class="card"><h3>Ny patient?</h3><p class="grow">Du behöver inte ringa eller skriva först. Boka en läkarbedömning direkt med BankID – det går snabbast.</p><a class="btn btn-ghost" href="{s.href(p, '/boka/')}">Boka läkarbedömning</a></div>
<div class="card"><h3>Mottagning</h3><p class="grow">{ADDRESS}. Alla besök är tidsbokade. Nybesök på plats bokar du direkt, återbesök när du är inloggad.</p><p class="small">E-post för allmänna frågor (inte för personuppgifter eller hälsofrågor): {EMAIL}</p></div>
</div>
<div class="note" style="margin-top:24px">
<h2 style="font-size:1.3rem">Vårdpersonal, kommun, boende eller ombud?</h2>
<p>Skriver du för en patients räkning – till exempel som sjuksköterska i hemsjukvården, personal på ett boende eller god man – använder du samma <a href="{CONTACT_FORM}">kontaktformulär</a>. Du behöver inget BankID. Ange patientens namn och personnummer, ditt namn, din roll och hur vi når dig. Formuläret är krypterat, så du kan skriva patientuppgifter där. Vi svarar inom två arbetsdagar.</p>
</div>
</div></section>
<section><div class="wrap">{NOT_FOR_US}</div></section>
<section class="band-white"><div class="wrap prose">
<h2>Vårdgivare</h2>
<p>Lillakliniken Psykiatri Cura drivs av {ORG}, {ADDRESS}.</p>
</div></section>"""
    s.write(p, layout(s, p, "Kontakt | Lillakliniken Psykiatri Cura",
                      "Kontakta Lillakliniken via vårt säkra kontaktformulär – utan BankID. Mottagning på Vändgatan 9 i Göteborg.", body))


def research(s):
    p = "/forskning/"
    body = page_hero(s, p, "Forskning", "Publikationer",
                     "Giuseppe Guerriero är, utöver sitt kliniska arbete, forskare vid Sahlgrenska akademin, Göteborgs universitet. I publikationerna nedan anges Lillakliniken Psykiatri Cura som en av hans anknytningar.",
                     crumbs="Publikationer", cta=False) + """
<section><div class="wrap prose">
<h2>2026</h2>
<p>Guerriero G, Ruocco AC, Carlsen HK, Daros AR, Kosara D, Steingrimsson S. <em>Transcutaneous auricular vagus nerve stimulation and emotional responding in borderline personality disorder: a randomized single-blind, sham-controlled study.</em> Borderline Personality Disorder and Emotion Dysregulation, 2026;13. <a href="https://doi.org/10.1186/s40479-026-00367-x" rel="noopener">doi:10.1186/s40479-026-00367-x</a></p>
<p>Ruocco AC, Carnovale M, Guerriero G. <em>Integrating Dimensional Neurobiology and Personality Psychopathology Frameworks to Understand Personality Functioning and Impairment.</em> Kapitel 12 i <em>Personality Functioning and Personality Pathology: Integrating Theory, Assessment, and Treatment</em>, red. Uliaszek AA och Hopwood CJ. New York: Guilford Press, 2026. <a href="https://www.guilford.com/books/Personality-Functioning-and-Personality-Pathology/Uliaszek-Hopwood/9781462564095/contents" rel="noopener">Bokens innehåll hos Guilford Press</a></p>
<p class="small">Fullständig publikationslista finns i Giuseppe Guerrieros <a href="https://orcid.org/0000-0002-3423-8661" rel="noopener">ORCID-profil (0000-0002-3423-8661)</a>.</p>
</div></section>"""
    s.write(p, layout(s, p, "Publikationer | Lillakliniken Psykiatri Cura",
                      "Vetenskapliga publikationer där Lillakliniken Psykiatri Cura anges som anknytning.", body))


def legal(s, p, title, lead, sections, meta_desc):
    body = page_hero(s, p, "Information", title, lead, crumbs=title, cta=False)
    body += '<section><div class="wrap prose">' + "".join(f"<h2>{h2}</h2>{html}" for h2, html in sections)
    body += f'<p class="small">Senast uppdaterad {UPDATED}.</p></div></section>'
    s.write(p, layout(s, p, f"{title} | Lillakliniken", meta_desc, body))


def legals(s):
    legal(s, "/integritetspolicy/", "Integritetspolicy",
          "Så behandlar vi dina personuppgifter.",
          [("Personuppgiftsansvarig", f"<p>{ORG}, {ADDRESS}, är personuppgiftsansvarig för behandlingen av dina personuppgifter.</p>"),
           ("Vilka uppgifter vi behandlar", "<p>När du är patient behandlar vi uppgifter som behövs för din vård: namn, personnummer, kontaktuppgifter, hälsouppgifter i journalen och uppgifter om bokningar och betalningar.</p>"),
           ("Varför och med vilket stöd", "<p>Vi behandlar uppgifterna för att ge dig vård, föra journal enligt patientdatalagen, administrera bokningar och fakturering samt uppfylla lagkrav. Behandlingen sker med stöd av rättslig förpliktelse och, för hälsouppgifter, för att tillhandahålla hälso- och sjukvård.</p>"),
           ("Var uppgifterna lagras", "<p>Journal, bokning och meddelanden hanteras i vårt journalsystem Kaddio, med inloggning via BankID. Vi skickar inte hälsouppgifter via vanlig e-post eller via webbplatsen.</p>"),
           ("Hur länge vi sparar uppgifterna", "<p>Journaluppgifter sparas så länge patientdatalagen kräver, normalt minst tio år efter den sista anteckningen. Övriga uppgifter sparas så länge de behövs för ändamålet.</p>"),
           ("Dina rättigheter", "<p>Du har rätt att få information om och tillgång till dina uppgifter, begära rättelse och i vissa fall begära begränsning. Journaluppgifter kan inte raderas på begäran utom i de fall lagen medger. Du kan klaga till Integritetsskyddsmyndigheten (IMY).</p>"),
           ("Kontakt", "<p>Frågor om personuppgifter skickar du via vårt kontaktformulär (lillakliniken.kaddio.com/contact-us), eller till vår postadress.</p>")],
          "Integritetspolicy för Lillakliniken Psykiatri Cura.")
    legal(s, "/cookies/", "Cookies",
          "Den här webbplatsen använder inga cookies för spårning eller marknadsföring.",
          [("Den här webbplatsen", "<p>Webbplatsen sätter inga egna cookies och använder inga analys- eller annonsverktyg. Typsnitten laddas från vår egen server, inte från externa tjänster.</p>"),
           ("Bokning och inloggning", "<p>När du bokar eller loggar in kommer du till vårt journalsystem Kaddio. Där används nödvändiga cookies för inloggning och säkerhet.</p>")],
          "Information om cookies på lillakliniken.com.")
    legal(s, "/patientsakerhet/", "Patientsäkerhet",
          "Så arbetar vi för att vården ska vara säker.",
          [("Vårt arbete", "<p>Vi arbetar systematiskt med kvalitet och patientsäkerhet enligt vårt ledningssystem. Händelser som har medfört eller hade kunnat medföra vårdskada utreds, och allvarliga händelser anmäls till IVO enligt lex Maria.</p>"),
           ("Patientsäkerhetsberättelse", "<p>Varje år sammanfattar vi vårt patientsäkerhetsarbete i en patientsäkerhetsberättelse. Den kan beställas via kontaktformuläret.</p>"),
           ("Förskrivning", "<p>Läkemedel förskrivs alltid efter individuell medicinsk bedömning. För narkotikaklassade läkemedel gäller särskilda rutiner för uppföljning.</p>")],
          "Patientsäkerhet hos Lillakliniken Psykiatri Cura.")
    legal(s, "/klagomal/", "Klagomål och synpunkter",
          "Vi vill veta om något inte blev som du förväntade dig.",
          [("Kontakta oss först", "<p>Skriv till oss via vårt kontaktformulär (lillakliniken.kaddio.com/contact-us). Vi svarar och utreder ditt klagomål så snart vi kan.</p>"),
           ("Om du inte är nöjd", "<p>Du kan också vända dig till Patientnämnden i din region, som ger stöd och kan hjälpa dig att föra fram dina synpunkter. Inspektionen för vård och omsorg (IVO) tar emot klagomål på vården i vissa fall.</p>")],
          "Så lämnar du klagomål och synpunkter till Lillakliniken.")


# ---------------------------------------------------------------------------
# Danske sider
# ---------------------------------------------------------------------------

def dk_home(s):
    p = "/dk/"
    h = lambda t: s.href(p, t)
    if DK_NYE_PATIENTER:
        pause = ""
        def visit(minutes, price, url):
            return (f'<div class="pick-visit"><div class="price-row"><span>{minutes} minutter</span><strong>{price} kr.</strong></div>'
                    f'<a class="pick" data-boka href="{url}" aria-label="Book {minutes} minutter via video hos Giuseppe Guerriero, {price} kr.">'
                    f'<img src="{s.asset(p, "img/giuseppe-guerriero.jpg")}" alt="" width="44" height="44"><b>Giuseppe</b>'
                    '<span aria-hidden="true">Se tider →</span></a></div>')
        visits = visit("60", "2 500", DK_FIRST_60) + visit("90", "3 500", DK_FIRST_90)
        cta = f'<a class="btn btn-primary btn-lg" href="#book">Book første konsultation</a>'
        meta = ("Privat psykiater online: speciallæge i psykiatri via video i hele Danmark. "
                "Første konsultation fra 2 500 kr. Log ind med MitID.")
    else:
        pause = ('<div class="note"><p><b>Vi tager ikke imod nye patienter i Danmark lige nu.</b> '
                 'Er du allerede patient hos os, fortsætter din behandling som planlagt. '
                 'Log ind for at booke opfølgning eller skrive til os.</p></div>')
        visits = ('<div class="price-row"><span>60 minutter</span><strong>2 500 kr.</strong></div>'
                  '<div class="price-row"><span>90 minutter</span><strong>3 500 kr.</strong></div>')
        cta = f'<a class="btn btn-primary btn-lg" href="{DK_LOGIN}">Allerede patient? Log ind</a>'
        meta = ("Speciallæge i psykiatri via video i Danmark. Vi tager ikke imod nye patienter lige nu. "
                "Er du allerede patient, kan du logge ind med MitID.")
    body = f"""
<div class="hero"><div class="wrap">
<div class="hero-main">
<span class="eyebrow">Speciallæge i psykiatri</span>
<h1>Psykiater online – i hele Danmark</h1>
<p class="lead">Psykiatrisk vurdering, medicinsk behandling og opfølgning hos speciallæge i psykiatri. Alle konsultationer foregår som videokonsultation.</p>
{pause}{DK_PAY_NOTICE}
<div class="actions">{cta}
<a class="btn btn-ghost btn-lg" href="#sadan">Sådan foregår det</a></div>
</div>
<aside class="hero-side"><div class="price-card" id="book">
<h2>Første konsultation</h2>
{visits}
<ul class="checks">
<li>{CHECK}Kun videokonsultation</li>
<li>{CHECK}Log ind med MitID</li>
<li>{CHECK}Betales ved booking</li>
</ul>
</div></aside>
</div></div>
<section id="sadan" class="band-white"><div class="wrap">
<div class="section-head"><h2>Sådan foregår det</h2></div>
<ol class="steps">
<li><b>Book og udfyld</b><span>Du booker online, logger ind med MitID, betaler og udfylder en helbredserklæring.</span></li>
<li><b>Videokonsultation</b><span>Du taler med en speciallæge i psykiatri via video.</span></li>
<li><b>Vurdering og plan</b><span>Lægen foretager en psykiatrisk vurdering og foreslår næste skridt.</span></li>
<li><b>Opfølgning</b><span>Ved behov fortsætter du med opfølgende konsultationer hos samme læge.</span></li>
</ol>
</div></section>
<section id="priser"><div class="wrap">
<div class="section-head"><h2>Priser</h2><p class="muted">Alle priser i danske kroner.</p></div>
<div class="table-box"><table><thead><tr><th scope="col">Ydelse</th><th scope="col">Tid</th><th scope="col" class="num">Pris</th></tr></thead><tbody>
<tr><td>Første konsultation</td><td>60 min</td><td class="num">2 500 kr.</td></tr>
<tr><td>Første konsultation ved mere kompleks problemstilling</td><td>90 min</td><td class="num">3 500 kr.</td></tr>
<tr><td>Journalgennemgang ved overtagelse af igangværende behandling (før første konsultation)</td><td>30 min</td><td class="num">1 500 kr.</td></tr>
<tr><td>Opfølgende konsultation</td><td>30 min</td><td class="num">1 500 kr.</td></tr>
<tr><td>Opfølgende konsultation</td><td>60 min</td><td class="num">2 500 kr.</td></tr>
</tbody></table></div>
</div></section>
<section><div class="wrap prose">
<h2>Hvad er forskellen på en psykiater og en psykolog?</h2>
<p>En psykiater er læge med speciale i psykiatri. Lægen kan stille en diagnose og ordinere medicin, når det er lægefagligt begrundet. En psykolog er ikke læge og kan ikke ordinere medicin, men arbejder især med samtaleterapi. Hos os taler du altid med en speciallæge i psykiatri.</p>
</div></section>
<section id="laege" class="band-white"><div class="wrap">
<div class="section-head"><h2>Lægen</h2></div>
<div class="doctors"><div class="doctor"><img class="photo" src="{s.asset(p, 'img/giuseppe-guerriero.jpg')}" alt="Giuseppe Guerriero" width="120" height="120" loading="lazy"><h3>Giuseppe Guerriero</h3>
<span class="role">Speciallæge i psykiatri</span>
<p>Ser hele mennesket, hvor symptomer er udtryk for samspillet mellem krop, psyke og livssituation. Mange års klinisk erfaring i Sverige og internationalt, og ph.d.-studerende ved Göteborgs Universitet.</p>
<span class="langs">Sprog: dansk, svensk, engelsk, italiensk</span></div></div>
</div></section>
<section><div class="wrap"><div class="note">
<h2 style="font-size:1.3rem">Vi er ikke det rette sted, hvis du</h2>
<ul><li>har brug for akut hjælp eller har tanker om at tage dit liv – ring 112</li>
<li>har et aktivt misbrug, der skal behandles først</li>
<li>kun ønsker ordination af et bestemt lægemiddel</li></ul>
<p>Ved akut behov: kontakt egen læge eller lægevagten.</p>
</div></div></section>"""
    s.write(p, layout(s, p, "Psykiater online i Danmark | Lillakliniken",
                      meta,
                      body, lang="da", alt={"sv": "/", "da": "/dk/"}))


def dk_contact(s):
    p = "/dk/kontakt/"
    body = f"""<div class="page-hero"><div class="wrap"><span class="eyebrow">Kontakt</span><h1>Kontakt</h1>
<p class="lead">Vi har ingen telefon. Skriv til os via kontaktformularen – så havner din besked sikkert hos os i journalsystemet.</p>
<div class="actions"><a class="btn btn-primary" href="{DK_CONTACT_FORM}">Åbn kontaktformularen</a><a class="btn btn-ghost" href="{DK_LOGIN}">Allerede patient? Log ind med MitID</a></div></div></div>
<section><div class="wrap prose">
<p>Generelle spørgsmål (ikke helbredsoplysninger): {EMAIL_DK}</p>
<p>Alle konsultationer i Danmark foregår som videokonsultation. Vi har ingen klinik i Danmark, hvor du kan møde op.</p>
<h2 id="klage">Klagevejledning</h2>
<p>Er du utilfreds, så kontakt os først. Du kan også klage til Styrelsen for Patientklager.</p>
<h2 id="privatliv">Privatliv</h2>
<p>{ORG} er dataansvarlig. Journal, booking og beskeder håndteres i vores journalsystem Kaddio med sikker log ind. Vi sender ikke helbredsoplysninger via almindelig e-mail eller via hjemmesiden. Hjemmesiden bruger ingen cookies til sporing.</p>
</div></section>"""
    s.write(p, layout(s, p, "Kontakt | Lillakliniken Danmark",
                      "Kontakt Lillakliniken i Danmark via sikker kontaktformular. Klagevejledning og privatliv.", body, lang="da"))


def not_found(s):
    p = "/404"
    body = page_hero(s, "/", "404", "Sidan finns inte", "Sidan kan ha flyttats när vi gjorde om webbplatsen.", cta=False)
    body += f'<section><div class="wrap"><div class="actions"><a class="btn btn-primary" href="{s.href("/", "/")}">Till startsidan</a><a class="btn btn-ghost" href="{s.href("/", "/priser/")}">Priser</a></div></div></section>'
    s.write(p, layout(s, "/", "Sidan finns inte | Lillakliniken", "Sidan finns inte.", body))


# ---------------------------------------------------------------------------

def build(out, preview=False):
    if os.path.isdir(out):
        shutil.rmtree(out)
    os.makedirs(out)
    s = Site(out, preview)
    home(s); how(s); online(s); goteborg(s); private(s); questions(s); boka(s); adhd(s); adhd_treatment(s); conditions(s); anxiety(s); panic(s); panic_march(s); rx(s); prices(s)
    doctors(s); contact(s); research(s); legals(s); dk_home(s); dk_contact(s); not_found(s)
    for item in os.listdir(STATIC):
        src = os.path.join(STATIC, item)
        dst = os.path.join(out, item)
        (shutil.copytree if os.path.isdir(src) else shutil.copy2)(src, dst)
    if not preview:
        urls = "".join(f"<url><loc>{SITE_URL}{p}</loc></url>" for p in s.pages)
        with open(os.path.join(out, "sitemap.xml"), "w", encoding="utf-8") as f:
            f.write(f'<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{urls}</urlset>')
    else:
        for name in ("_headers", "_redirects", "robots.txt"):
            fp = os.path.join(out, name)
            if os.path.exists(fp):
                os.remove(fp)
    return s.pages


if __name__ == "__main__":
    if len(sys.argv) > 2 and sys.argv[1] == "--preview":
        pages = build(sys.argv[2], preview=True)
    else:
        pages = build(os.path.join(ROOT, "public"))
    print(f"Byggde {len(pages)} sidor")
