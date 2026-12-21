"""Lee las ofertas de los portales de empleo propios de los proveedores HR Tech.

Bizneo, Factorial, Endalia, Sage, Zoho y Lucca publican muchas ofertas solo en
su web. Este script las lee directamente (sin Apify, sin coste), les aplica los
mismos filtros de perfil y zona que al resto y las une a scraper/data/jobs.json.

Como estas páginas solo muestran ofertas abiertas, una oferta que desaparece de
la web de su empresa se da por cerrada: se quita del listado y queda marcada
como "caducada" en el registro de seguimiento (no vuelve a cargarse).

Uso:
    python scraper/scrape_vendors.py            # leer, filtrar y guardar
    python scraper/scrape_vendors.py --dry-run  # solo mostrar qué encontraría
"""

from __future__ import annotations

import argparse
import html
import http.cookiejar
import re
import sys
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from email.utils import parsedate_to_datetime
from typing import Callable

import config
import core

USER_AGENT = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
              "(KHTML, like Gecko) Chrome/120.0 Safari/537.36")
SOURCE_LABEL = "Web de la empresa"
# Ciudades que se buscan en el texto de una oferta cuando la web no da la ubicación.
CITY_RE = re.compile(
    r"\b(Madrid|Barcelona|Sevilla|M[aá]laga|Granada|C[oó]rdoba|C[aá]diz|Almer[ií]a|Huelva|Ja[eé]n|"
    r"Zaragoza|Valencia|Bilbao|Valladolid|Remot[oe]|Remote|100\s?% (?:en )?remoto)\b", re.I)


# ---------------------------------------------------------------------------
# Utilidades
# ---------------------------------------------------------------------------

def _opener() -> urllib.request.OpenerDirector:
    return urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))


def fetch(url: str, data: bytes | None = None, opener: urllib.request.OpenerDirector | None = None) -> str:
    headers = {"User-Agent": USER_AGENT, "Accept-Language": "es-ES,es;q=0.9,en;q=0.8"}
    if data is not None:
        headers["Content-Type"] = "application/x-www-form-urlencoded"
    req = urllib.request.Request(url, data=data, headers=headers)
    with (opener or _opener()).open(req, timeout=30) as resp:
        return resp.read().decode("utf-8", errors="ignore")


def text_of_html(markup: str) -> str:
    markup = re.sub(r"<(script|style|noscript)\b.*?</\1>", " ", markup or "", flags=re.S | re.I)
    return html.unescape(re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", markup))).strip()


def guess_city(text: str, default: str = "") -> str:
    found = list(dict.fromkeys(m.group(0) for m in CITY_RE.finditer(text or "")))
    return ", ".join(found[:3]) or default


def job(company: str, title: str, url: str, location: str = "", description: str = "",
        published: str = "", remote_hint: str = "") -> dict:
    return {"company": company, "title": title.strip(), "url": url, "location": location,
            "description": description, "published": published, "remote_hint": remote_hint}


def with_details(jobs: list[dict], extract: Callable[[str], str] = text_of_html,
                 location_default: str = "") -> list[dict]:
    """Descarga la ficha de cada oferta para tener descripción y ubicación."""
    def fill(j: dict) -> dict:
        try:
            page = fetch(j["url"])
        except Exception:
            return j
        text = extract(page)
        j["description"] = j["description"] or text[:4000]
        j["location"] = j["location"] or guess_city(text[:4000], location_default)
        return j
    with ThreadPoolExecutor(max_workers=6) as pool:
        return list(pool.map(fill, jobs))


# ---------------------------------------------------------------------------
# Un lector por empresa
# ---------------------------------------------------------------------------

def factorial() -> list[dict]:
    page = fetch("https://careers.factorial.com/")
    jobs = []
    for li in re.findall(r"<li class='job-offer-item.*?</li>", page, re.S):
        url = re.search(r"data-job-postings-url='([^']+)'", li)
        title = re.search(r"factorial__headingFontFamily\">([^<]+)<", li)
        if not url or not title:
            continue
        city = re.search(r"data-location-key='city:([^']+)'", li)
        remote = "data-is-remote='true'" in li
        jobs.append(job("Factorial", html.unescape(title.group(1)), url.group(1),
                        location=(city.group(1).replace("-", " ").title() if city else ""),
                        remote_hint="remote" if remote else ""))
    return with_details(jobs)


def lucca() -> list[dict]:
    base = "https://jobs.world.luccasoftware.com"
    page = fetch(f"{base}/lucca-spain")
    urls = list(dict.fromkeys(re.findall(r'href="(/lucca-spain/[^"#?]+)"', page)))
    jobs = []
    for path in urls:
        jobs.append(job("Lucca", "", base + path))

    def detail(j: dict) -> dict:
        try:
            p = fetch(j["url"])
        except Exception:
            return j
        title = re.search(r"<h1[^>]*>(.*?)</h1>", p, re.S) or re.search(r"<title>(.*?)</title>", p, re.S)
        j["title"] = text_of_html(title.group(1)) if title else ""
        text = text_of_html(p)
        j["description"] = text[:4000]
        # Lucca España tiene su oficina en Barcelona.
        j["location"] = guess_city(text[:3000], "Barcelona")
        return j
    with ThreadPoolExecutor(max_workers=6) as pool:
        return [j for j in pool.map(detail, jobs) if j["title"]]


def endalia() -> list[dict]:
    """Teamtailor publica un RSS con todas las ofertas abiertas."""
    feed = fetch("https://career.endalia.com/jobs.rss")
    jobs = []
    for item in re.findall(r"<item>(.*?)</item>", feed, re.S):
        def tag(name: str) -> str:
            m = re.search(rf"<{name}[^>]*>(.*?)</{name}>", item, re.S)
            return html.unescape(m.group(1).strip()) if m else ""
        cities = [html.unescape(c) for c in re.findall(r"<tt:city>(.*?)</tt:city>", item, re.S) if c.strip()]
        published = ""
        try:
            published = parsedate_to_datetime(tag("pubDate")).date().isoformat()
        except (TypeError, ValueError):
            pass
        description = text_of_html(tag("description"))
        remote = tag("remoteStatus")
        jobs.append(job("Endalia", tag("title"), tag("link"),
                        location=", ".join(cities) or guess_city(description),
                        description=description[:4000], published=published,
                        remote_hint="remote" if remote.lower() in ("fully", "remote") else remote))
    return jobs


def bizneo() -> list[dict]:
    page = fetch("https://jobs.bizneo.com/jobs")
    if "no tenemos vacantes" in core.normalize(text_of_html(page)):
        return []
    jobs = []
    for href, label in re.findall(r'<a[^>]+href="(https://jobs\.bizneo\.com/jobs/[^"#?]+)"[^>]*>(.*?)</a>', page, re.S):
        title = text_of_html(label)
        if title:
            jobs.append(job("Bizneo", title, href))
    return with_details(list({j["url"]: j for j in jobs}.values()))


def zoho() -> list[dict]:
    """Zoho Recruit publica un RSS con las ofertas de su web de empleo."""
    feed = fetch("https://careers.zohorecruit.com/jobs/Careers/rss")
    jobs = []
    for item in re.findall(r"<item>(.*?)</item>", feed, re.S):
        def tag(name: str) -> str:
            m = re.search(rf"<{name}[^>]*>(.*?)</{name}>", item, re.S)
            return html.unescape(m.group(1).strip()) if m else ""
        description = text_of_html(tag("description"))
        if not re.search(r"spain|espa[nñ]a|madrid|barcelona|valencia", description + tag("title"), re.I):
            continue
        jobs.append(job("Zoho", tag("title"), tag("link"), location=guess_city(description),
                        description=description[:4000]))
    return jobs


def sage() -> list[dict]:
    """Portal de Sage en español (Salesforce): pagina con un formulario."""
    site = "https://sagehr.my.salesforce-sites.com/careers"
    opener = _opener()
    page = fetch(f"{site}/fRecruit__ApplyJobList?portal=Spanish", opener=opener)
    rows: dict[str, str] = {}
    for _ in range(20):
        for row in re.findall(r"<tr[^>]*>(.*?)</tr>", page, re.S):
            vacancy = re.search(r"vacancyNo=(VN\d+)", row)
            cells = [text_of_html(c) for c in re.findall(r"<td[^>]*>(.*?)</td>", row, re.S)]
            if vacancy and len(cells) >= 4 and "spain" in core.normalize(" ".join(cells)):
                rows[vacancy.group(1)] = cells[1]
        nxt = re.search(r"jsfcljs\(document\.getElementById\('([^']+)'\),'([^,']+),[^']*',''\);\}"
                        r"return false\" class=\"link-pagination\">Siguiente", page)
        if not nxt:
            break
        form_id, link = nxt.groups()
        form = page[page.find(f'<form id="{form_id}"'):]
        form = form[:form.find("</form>")]
        data = {n: html.unescape(v) for n, v in re.findall(r'<input[^>]*name="([^"]+)"[^>]*value="([^"]*)"', form)}
        for n, v in re.findall(r'<input[^>]*id="(com\.salesforce\.visualforce\.[^"]+)"[^>]*value="([^"]*)"', page):
            data[n] = html.unescape(v)
        data[link] = link
        page = fetch(f"{site}/fRecruit__ApplyJobList", urllib.parse.urlencode(data).encode(), opener)
    jobs = [job("Sage", title, f"{site}/fRecruit__ApplyJob?vacancyNo={vn}&portal=Spanish")
            for vn, title in rows.items()]

    def extract(p: str) -> str:
        text = text_of_html(p)
        i = text.find("Nombre de vacante")
        return text[i:] if i >= 0 else text
    # Sage España tiene su sede en Barcelona; si la ficha no dice otra cosa, es allí.
    return with_details(jobs, extract, location_default="Barcelona")


VENDORS: dict[str, Callable[[], list[dict]]] = {
    "Bizneo": bizneo,
    "Factorial": factorial,
    "Endalia": endalia,
    "Sage": sage,
    "Zoho": zoho,
    "Lucca": lucca,
}


# ---------------------------------------------------------------------------
# Filtrado y guardado
# ---------------------------------------------------------------------------

def classify(raw: dict) -> dict | None:
    """Mismos filtros de perfil y zona que el resto de portales (sin filtro de
    antigüedad: si la empresa la publica, está abierta)."""
    profile = core.classify_profile(raw["title"], raw["company"], raw["description"])
    if not profile:
        return None
    area, is_remote = core.classify_location(raw["location"], raw["title"], raw["description"],
                                             raw["remote_hint"])
    if not area:
        return None
    return {
        "title": raw["title"], "company": raw["company"], "location": raw["location"] or "España",
        "url": raw["url"], "salary": "", "published": raw["published"],
        "description": raw["description"][:600], "source": SOURCE_LABEL, "recruiter_email": "",
        "profile": profile, "area": area, "remote": is_remote,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--dry-run", action="store_true", help="mostrar lo encontrado sin guardar")
    args = parser.parse_args()

    found: dict[str, list[dict]] = {}
    failed: list[str] = []
    for name, reader in VENDORS.items():
        try:
            found[name] = reader()
        except Exception as exc:   # una web caída no debe parar el resto
            failed.append(name)
            print(f"[{name}] Error al leer su web: {exc}")
            continue
        print(f"[{name}] {len(found[name])} ofertas publicadas")

    new_jobs: list[dict] = []
    for name, raws in found.items():
        for raw in raws:
            kept = classify(raw)
            mark = "✔" if kept else "·"
            if args.dry_run or kept:
                extra = f"{kept['profile']} / {kept['area']}" if kept else "no encaja"
                print(f"  {mark} {name:<9} {raw['title'][:60]:<60} | {raw['location'][:25]:<25} | {extra}")
            if kept:
                new_jobs.append(kept)
    if args.dry_run:
        return 0

    today = date.today()
    tracking = core.load_tracking()
    existing = core.load_jobs()
    existing, reclassified_out = core.reclassify_jobs(existing, tracking)
    if reclassified_out:
        print(f"{reclassified_out} ofertas guardadas ya no encajan con los filtros y se retiran")
    # Ofertas de una empresa que ya no aparecen en su web: cerradas.
    open_urls = {r["url"] for raws in found.values() for r in raws}
    gone = [j for j in existing if j.get("source") == SOURCE_LABEL
            and j.get("company") in found and j["url"] not in open_urls]
    core.close_jobs(tracking, gone, core.EXPIRED, "ya no aparece en la web de la empresa", today)
    existing = [j for j in existing if j not in gone]
    merged, stats = core.merge_jobs(existing, new_jobs, tracking, today)
    core.save_jobs(core.sort_jobs(merged))
    core.save_tracking(tracking)

    print(f"\n{len(new_jobs)} ofertas de proveedores encajan con tus perfiles y zonas")
    print(f"  nuevas: {stats['nuevas']} | ya cargadas: {stats['ya_cargadas']} | "
          f"caducadas antes (no vuelven): {stats['bloqueadas']} | cerradas en su web: {len(gone)}")
    if failed:
        print(f"  webs que no se pudieron leer: {', '.join(failed)}")
    print(f"{len(merged)} ofertas guardadas en {core.JOBS_FILE}")
    print("Siguiente paso: python scraper/render_pages.py")
    return 0


if __name__ == "__main__":
    sys.exit(main())
