"""Busca ofertas en Indeed, InfoJobs, Tecnoempleo, Glassdoor y Michael Page vía Apify.

Se usa un actor de Apify por portal (ver config.APIFY_ACTORS). Solo se
conservan las ofertas que encajan con uno de los perfiles de config.PROFILES y
que están en Madrid, Barcelona, Andalucía o en remoto. El resultado se acumula
en scraper/data/jobs.json.

Uso:
    python scraper/scrape_jobs.py              # consulta Apify (gasta créditos)
    python scraper/scrape_jobs.py --reuse-raw  # reprocesa la última descarga, sin Apify
    python scraper/scrape_jobs.py --plan       # muestra las ejecuciones previstas y sale
    python scraper/scrape_jobs.py --only indeed_zonas,michaelpage_hcm_1   # solo algunas
"""

from __future__ import annotations

import argparse
import html
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from typing import Any

import config
import core

API = "https://api.apify.com/v2"
TERMINAL_STATUSES = {"SUCCEEDED", "FAILED", "ABORTED", "TIMED-OUT"}
EMAIL_RE = re.compile(r"[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}")
INVENTORY_SCHEMA = "nomad-agent-simple-inventory-search-v2"
INVENTORY_MAX_QUERIES = 20


# ---------------------------------------------------------------------------
# Plan de ejecuciones
# ---------------------------------------------------------------------------

def _allowed(values: tuple[int, ...]) -> int:
    """Mayor valor admitido que no supera POSTED_WITHIN_DAYS."""
    ok = [v for v in values if v <= config.POSTED_WITHIN_DAYS]
    return ok[-1] if ok else values[0]


def _chunks(values: list[str], size: int) -> list[list[str]]:
    return [values[i:i + size] for i in range(0, len(values), size)] or [[]]


def _slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", core.normalize(text)).strip("-")


INDEED_MAX_QUERY_LEN = 200   # límite del actor por búsqueda


def split_indeed_query(query: str, limit: int = INDEED_MAX_QUERY_LEN) -> list[str]:
    """Parte 'title:(a or b or ...)' en varias búsquedas de menos de `limit` caracteres."""
    m = re.fullmatch(r"\s*title:\((.*)\)\s*", query, re.S)
    if not m or len(query) <= limit:
        return [query]
    terms = [t.strip() for t in re.split(r"\s+or\s+", m.group(1)) if t.strip()]
    parts, current = [], []
    for term in terms:
        candidate = current + [term]
        if current and len(f"title:({' or '.join(candidate)})") > limit:
            parts.append(current)
            current = [term]
        else:
            current = candidate
    if current:
        parts.append(current)
    return [f"title:({' or '.join(p)})" for p in parts]


def _indeed_runs() -> list[dict]:
    queries = [q for p in config.PROFILES.values() for q in split_indeed_query(p["indeed_keyword"])]
    days = _allowed((1, 3, 7, 14, 30))
    base = {
        "country": "ES",
        "searchQueries": queries,
        "maxItemsPerQuery": config.INDEED_MAX_ITEMS_PER_SEARCH,
        "datePosted": "24h" if days == 1 else f"{days}d",
        "sortBy": "date",
        "descriptionFormat": "text",
    }
    if config.INDEED_TRACK_CLOSED:
        # Solo ofertas nuevas + aviso de las cerradas desde la pasada anterior.
        base.update(onlyNew=True, trackClosedJobs=True)
    zones = [loc["indeed_location"] for loc in config.LOCATIONS]
    runs = [
        {"name": "indeed_zonas", "payload": {
            **base, "locations": zones, "stateKey": "tracker-zonas",
            "maxItems": config.INDEED_MAX_ITEMS_PER_SEARCH * len(queries) * len(zones)}},
        {"name": f"indeed_{config.REMOTE['key']}", "payload": {
            **base, "location": "", "remoteType": "remote", "stateKey": "tracker-remoto",
            "maxItems": config.INDEED_MAX_ITEMS_PER_SEARCH * len(queries)}},
    ]
    for r in runs:
        if not config.INDEED_TRACK_CLOSED:
            r["payload"].pop("stateKey")
        r["source"] = "indeed"
    return runs


def _infojobs_runs() -> list[dict]:
    """InfoJobs: todas las búsquedas en una ejecución por zonas y otra en remoto."""
    queries = list(dict.fromkeys(q for k in config.INFOJOBS_PROFILE_ORDER
                                 for q in config.PROFILES[k]["infojobs_keywords"]))
    days = config.POSTED_WITHIN_DAYS
    base = {
        "searchKeywords": queries,
        # La web solo admite 24 h, 7 o 15 días.
        "sinceDate": "_24_HOURS" if days <= 1 else "_7_DAYS" if days <= 7 else "_15_DAYS",
        "sortBy": "RELEVANCE",
        "maxPages": 1,   # 20 ofertas por búsqueda
        "maxItems": config.INFOJOBS_MAX_ITEMS,
        "proxyConfiguration": {"useApifyProxy": False},
    }
    # El actor solo entiende provincias, no comunidades autónomas.
    zones = [z for loc in config.LOCATIONS for z in loc["inventory_locations"] if z != "Andalucía"]
    return [
        {"name": "infojobs_zonas", "source": "infojobs", "payload": {**base, "locations": zones}},
        {"name": f"infojobs_{config.REMOTE['key']}", "source": "infojobs",
         "payload": {**base, "workMode": "remote"}},
    ]


def _inventory_runs(source: str, max_items: int) -> list[dict]:
    """Tecnoempleo (actor de nomad-agent)."""
    queries = list(dict.fromkeys(q for p in config.PROFILES.values() for q in p["keywords"]))
    chunks = _chunks(queries, INVENTORY_MAX_QUERIES)
    zones = [z for loc in config.LOCATIONS for z in loc["inventory_locations"]]
    runs = []
    for ci, chunk in enumerate(chunks, 1):
        suffix = f"_{ci}" if len(chunks) > 1 else ""
        base = {
            "schemaVersion": INVENTORY_SCHEMA,
            "queries": chunk,
            "maxItems": max_items,
            "postedWithin": f"{config.POSTED_WITHIN_DAYS}d",
            # Sin supresión de repetidas: queremos volver a ver las ofertas
            # que siguen abiertas para actualizar su fecha de "última vez vista".
            "dedupe": {"enabled": False, "key": ""},
        }
        runs.append({"name": f"{source}_zonas{suffix}", "source": source,
                     "payload": {**base, "locations": zones}})
        runs.append({"name": f"{source}_{config.REMOTE['key']}{suffix}", "source": source,
                     "payload": {**base, "locations": ["ES"], "locationTypes": ["remote"]}})
    return runs


def _glassdoor_runs() -> list[dict]:
    base = {"maxJobs": config.GLASSDOOR_MAX_ITEMS,
            "fromAge": str(_allowed((1, 3, 7, 14, 30)))}
    runs = []
    for pkey, profile in config.PROFILES.items():
        for qi, keyword in enumerate(profile["portal_keywords"], 1):
            for loc in config.LOCATIONS:
                for place in loc["glassdoor_locations"]:
                    runs.append({
                        "name": f"glassdoor_{pkey}_{qi}_{_slug(place.split(',')[0])}",
                        "source": "glassdoor",
                        "payload": {**base, "keyword": keyword, "location": place},
                    })
            runs.append({
                "name": f"glassdoor_{pkey}_{qi}_{config.REMOTE['key']}",
                "source": "glassdoor",
                "payload": {**base, "keyword": keyword, "location": "Spain", "remoteWorkType": ["1"]},
            })
    return runs


def _michaelpage_runs() -> list[dict]:
    runs = []
    seen: set[str] = set()
    for pkey, profile in config.PROFILES.items():
        for qi, keyword in enumerate(profile.get("michaelpage_keywords", []), 1):
            if keyword in seen:   # la misma búsqueda sirve para varios perfiles
                continue
            seen.add(keyword)
            runs.append({
                "name": f"michaelpage_{pkey}_{qi}",
                "source": "michaelpage",
                "payload": {"keyword": keyword, "domain": "www.michaelpage.es",
                            "results_wanted": config.MICHAELPAGE_MAX_ITEMS, "max_pages": 3,
                            "includeJobDetails": True},
            })
    return runs


def build_runs() -> list[dict]:
    """Lista de ejecuciones de actores Apify a lanzar."""
    enabled = config.SOURCES_ENABLED
    runs: list[dict] = []
    if enabled.get("indeed"):
        runs += _indeed_runs()
    if enabled.get("infojobs"):
        runs += _infojobs_runs()
    if enabled.get("tecnoempleo"):
        runs += _inventory_runs("tecnoempleo", config.TECNOEMPLEO_MAX_ITEMS)
    if enabled.get("glassdoor"):
        runs += _glassdoor_runs()
    if enabled.get("michaelpage"):
        runs += _michaelpage_runs()
    return runs


# ---------------------------------------------------------------------------
# Apify
# ---------------------------------------------------------------------------

def _request(url: str, token: str, payload: dict | None = None) -> dict:
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    req = urllib.request.Request(
        url,
        data=data,
        method="POST" if data is not None else "GET",
        headers={"Content-Type": "application/json", "Authorization": f"Bearer {token}"},
    )
    with urllib.request.urlopen(req, timeout=90) as resp:
        return json.loads(resp.read().decode("utf-8"))


def _start_run(actor: str, payload: dict, token: str) -> dict:
    """Arranca un actor; si se supera el límite de ejecuciones simultáneas del
    plan de Apify, espera y vuelve a intentarlo."""
    for attempt in range(20):
        try:
            return _request(f"{API}/acts/{actor}/runs?waitForFinish=60", token, payload)["data"]
        except urllib.error.HTTPError as exc:
            body = exc.read().decode("utf-8", errors="replace")
            if exc.code == 402 and "concurrent" in body and attempt < 19:
                time.sleep(20)
                continue
            raise urllib.error.HTTPError(exc.url, exc.code, body[:400], exc.headers, None)
    raise RuntimeError("no se pudo arrancar el actor")


def run_actor(run: dict, token: str) -> tuple[bool, list[dict]]:
    """Lanza un actor, espera a que termine y guarda los items en data/raw.

    Devuelve (terminó_bien, items).
    """
    actor = config.APIFY_ACTORS[run["source"]]
    name = run["name"]
    try:
        info = _start_run(actor, run["payload"], token)
        deadline = time.monotonic() + config.RUN_TIMEOUT_SECONDS
        while info["status"] not in TERMINAL_STATUSES and time.monotonic() < deadline:
            info = _request(f"{API}/actor-runs/{info['id']}?waitForFinish=60", token)["data"]
        if info["status"] != "SUCCEEDED":
            if run["source"] == "michaelpage" and info.get("exitCode") == 91:
                # El actor de Michael Page falla (código 91) cuando la búsqueda no da resultados.
                print(f"[{name}] 0 ofertas descargadas (búsqueda sin resultados)")
                return True, []
            print(f"[{name}] La ejecución terminó con estado {info['status']}")
            return False, []
        items = _request(f"{API}/datasets/{info['defaultDatasetId']}/items?format=json&clean=true", token)
    except urllib.error.HTTPError as exc:
        detail = exc.msg if exc.fp is None else exc.read().decode("utf-8", errors="replace")[:400]
        print(f"[{name}] Error HTTP {exc.code}: {detail}")
        return False, []
    except (urllib.error.URLError, KeyError, ValueError, TimeoutError, RuntimeError) as exc:
        print(f"[{name}] Error: {exc}")
        return False, []
    if not isinstance(items, list):
        items = []
    core.RAW_DIR.mkdir(parents=True, exist_ok=True)
    (core.RAW_DIR / f"{name}.json").write_text(json.dumps(items, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[{name}] {len(items)} ofertas descargadas")
    return True, items


# ---------------------------------------------------------------------------
# Normalización de cada portal a un formato común
# ---------------------------------------------------------------------------

def _get(item: Any, *path: str) -> Any:
    """item["a"]["b"]... sin fallar si falta algún nivel."""
    for key in path:
        if not isinstance(item, dict):
            return None
        item = item.get(key)
    return item


def _date(value: Any) -> str:
    if isinstance(value, (int, float)) and value > 1e9:  # timestamp (s o ms)
        return time.strftime("%Y-%m-%d", time.gmtime(value / 1000 if value > 1e11 else value))
    if isinstance(value, str):
        m = re.match(r"(\d{4}-\d{2}-\d{2})", value)
        if m:
            return m.group(1)
    return ""


def _money_range(lo: Any, hi: Any, period: str = "") -> str:
    def fmt(v: Any) -> str:
        try:
            return f"{int(float(v)):,} €".replace(",", ".")
        except (TypeError, ValueError):
            return ""
    parts = [p for p in (fmt(lo), fmt(hi)) if p]
    period = {"year": "al año", "annual": "al año", "month": "al mes", "monthly": "al mes",
              "hour": "por hora", "hourly": "por hora"}.get(core.normalize(period), period)
    return f"{' – '.join(parts)} {period}".strip() if parts else ""


def _strip_html(text: str) -> str:
    return html.unescape(re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", text or ""))).strip()


def _indeed(item: dict) -> dict:
    return {
        "title": core.text_of(item.get("title")),
        "company": core.text_of(item.get("companyName")),
        "location": core.text_of(item.get("location")) or core.text_of(item.get("city")),
        "url": core.text_of(item.get("url")),
        "salary": core.text_of(item.get("salaryText"))
                  or _money_range(item.get("salaryMin"), item.get("salaryMax"),
                                  core.text_of(item.get("salaryPeriod"))),
        "published": _date(item.get("publishedAt")) or _date(item.get("dateOnIndeed")),
        "description": core.text_of(item.get("descriptionText")) or core.text_of(item.get("snippet")),
        "remote_hint": "remote" if item.get("isRemote") or item.get("remoteType") == "remote" else "",
    }


def _infojobs(item: dict) -> dict:
    """InfoJobs (crawloop). Ojo: "province" repite las provincias buscadas, no la de la oferta."""
    return {
        "title": core.text_of(item.get("title")),
        "company": core.text_of(item.get("employer")),
        "location": core.text_of(item.get("city")) or core.text_of(item.get("location")),
        "url": core.text_of(item.get("url")),
        "salary": core.text_of(item.get("salaryNote")),
        "published": _date(item.get("publishedAt")),
        "description": core.text_of(item.get("description")),
        "remote_hint": {"remote": "remote", "hybrid": "hybrid"}.get(item.get("workMode"), ""),
    }


def _inventory(item: dict) -> dict:
    """Tecnoempleo (actor de nomad-agent)."""
    work_type = core.text_of(item.get("workType"))
    return {
        "title": core.text_of(item.get("title")),
        "company": core.text_of(item.get("company")),
        "location": core.text_of(item.get("locations")),
        "url": core.text_of(item.get("url")),
        "salary": core.text_of(item.get("salary")),
        "published": _date(item.get("postedAt")),
        "description": core.text_of(item.get("description")),
        "remote_hint": "remote" if work_type == "remote" else "",
    }


def _glassdoor(item: dict) -> dict:
    profile = item.get("profile") if isinstance(item.get("profile"), dict) else {}
    loc = item.get("location") if isinstance(item.get("location"), dict) else {}
    comp = item.get("compensation") if isinstance(item.get("compensation"), dict) else {}
    remote_types = " ".join(core.text_of(v) for v in profile.get("remoteWorkTypes") or [])
    return {
        "title": core.text_of(profile.get("title")),
        "company": core.text_of(_get(item, "employer", "name")),
        "location": ", ".join(p for p in (core.text_of(loc.get("city")) or core.text_of(loc.get("name")),
                                          core.text_of(loc.get("state"))) if p),
        "url": core.text_of(item.get("url")),
        "salary": _money_range(comp.get("salaryMin"), comp.get("salaryMax"), core.text_of(comp.get("period"))),
        "published": _date(profile.get("postedDate")),
        "description": _strip_html(core.text_of(profile.get("description")))
                       or core.text_of(profile.get("descriptionSnippet")),
        "remote_hint": "remote" if re.search(r"remote", remote_types, re.I) else "",
    }


def _michaelpage(item: dict) -> dict:
    nature = core.text_of(item.get("job_nature"))
    remote = item.get("job_location_type") == "TELECOMMUTE" and not re.search(r"h[ií]brid", nature, re.I)
    return {
        "title": core.text_of(item.get("title")),
        # Michael Page es la consultora; el cliente final no se publica.
        "company": "Michael Page (cliente confidencial)",
        "location": core.text_of(item.get("location")),
        "url": core.text_of(item.get("url")),
        "salary": core.text_of(item.get("salary")),
        "published": _date(item.get("date_posted")),
        "description": core.text_of(item.get("description_text")) or core.text_of(item.get("summary")),
        "remote_hint": f"remote {nature}" if remote else nature,
    }


PARSERS = {
    "indeed": (_indeed, "Indeed"),
    "infojobs": (_infojobs, "InfoJobs"),
    "tecnoempleo": (_inventory, "Tecnoempleo"),
    "glassdoor": (_glassdoor, "Glassdoor"),
    "michaelpage": (_michaelpage, "Michael Page"),
}


def normalize_item(source: str, item: dict) -> dict:
    parse, label = PARSERS[source]
    job = parse(item)
    desc = job["description"] or ""
    email = EMAIL_RE.search(desc)
    job.update(
        source=label,
        company=job["company"] or "Empresa confidencial",
        salary=job["salary"] if any(ch.isdigit() for ch in job["salary"] or "") else "",
        recruiter_email=email.group(0) if email else "",
        description=desc[:600],
    )
    return job


def is_closed_item(source: str, item: dict) -> bool:
    """Indeed marca así las ofertas entregadas antes que ya se han cerrado."""
    return source == "indeed" and (item.get("changeStatus") == "closed" or item.get("isExpired") is True)


def filter_and_classify(source: str, items: list[dict], today: date | None = None) -> list[dict]:
    oldest = ((today or date.today()) - timedelta(days=config.POSTED_WITHIN_DAYS)).isoformat()
    kept = []
    for item in items:
        if not isinstance(item, dict) or is_closed_item(source, item):
            continue
        job = normalize_item(source, item)
        hint = job.pop("remote_hint")
        if not job["title"] or not job["url"].startswith(("http://", "https://")):
            continue
        if job["published"] and job["published"] < oldest:
            continue
        profile = core.classify_profile(job["title"], job["company"], job["description"])
        if not profile:
            continue
        area, is_remote = core.classify_location(job["location"], job["title"], job["description"], hint)
        if not area:
            continue
        job.update(profile=profile, area=area, remote=is_remote)
        if source == "indeed" and config.INDEED_TRACK_CLOSED:
            job["tracked"] = True   # Indeed avisará cuando se cierre
        kept.append(job)
    return kept


def closed_urls(source: str, items: list[dict]) -> set[str]:
    return {core.text_of(i.get("url")) for i in items if isinstance(i, dict) and is_closed_item(source, i)}


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--reuse-raw", action="store_true", help="reprocesar scraper/data/raw sin llamar a Apify")
    parser.add_argument("--plan", action="store_true", help="mostrar las ejecuciones previstas y salir")
    parser.add_argument("--only", metavar="NOMBRES",
                        help="lanzar solo estas ejecuciones, separadas por comas (ver --plan)")
    args = parser.parse_args()

    runs = build_runs()
    if args.only:
        wanted = {n.strip() for n in args.only.split(",") if n.strip()}
        unknown = wanted - {r["name"] for r in runs}
        if unknown:
            print(f"Ejecuciones desconocidas: {', '.join(sorted(unknown))}. Usa --plan para ver los nombres.")
            return 1
        runs = [r for r in runs if r["name"] in wanted]
    if args.plan:
        for r in runs:
            print(f"{r['name']:<36} {json.dumps(r['payload'], ensure_ascii=False)}")
        by_source: dict[str, int] = {}
        for r in runs:
            by_source[r["source"]] = by_source.get(r["source"], 0) + 1
        print(f"\nTotal: {len(runs)} ejecuciones de Apify "
              f"({', '.join(f'{k}: {v}' for k, v in by_source.items())})")
        return 0

    results: list[tuple[dict, bool, list[dict]]] = []
    if args.reuse_raw:
        for r in runs:
            path = core.RAW_DIR / f"{r['name']}.json"
            if path.exists():
                results.append((r, True, json.loads(path.read_text(encoding="utf-8"))))
        if not results:
            print(f"No hay datos en {core.RAW_DIR}. Ejecuta primero sin --reuse-raw.")
            return 1
    else:
        core.load_dotenv()
        token = os.environ.get("APIFY_TOKEN")
        if not token:
            print("Falta APIFY_TOKEN. Defínelo en el entorno o en el archivo .env (ver .env.example).")
            return 1
        print(f"Lanzando {len(runs)} ejecuciones de Apify ({config.MAX_PARALLEL_RUNS} en paralelo)...")
        with ThreadPoolExecutor(max_workers=config.MAX_PARALLEL_RUNS) as pool:
            fetched = list(pool.map(lambda r: run_actor(r, token), runs))
        results = [(r, ok, items) for r, (ok, items) in zip(runs, fetched)]

    new_jobs: list[dict] = []
    closed: set[str] = set()
    for run, _, items in results:
        new_jobs.extend(filter_and_classify(run["source"], items))
        closed |= closed_urls(run["source"], items)
    total_raw = sum(len(items) for _, _, items in results)

    # Indeed solo devuelve lo nuevo: las ofertas que ya teníamos siguen abiertas
    # mientras no las marque como cerradas (y si sus ejecuciones han ido bien).
    indeed_runs = [ok for r, ok, _ in results if r["source"] == "indeed"]
    indeed_ok = (config.INDEED_TRACK_CLOSED and not args.reuse_raw
                 and len(indeed_runs) == len(_indeed_runs()) and all(indeed_runs))

    tracking = core.load_tracking()
    existing = core.load_jobs()
    if not tracking:
        # Primera vez con registro: las ofertas ya guardadas cuentan como cargadas.
        for job in existing:
            core.track(tracking, job, core.ACTIVE, job.get("last_seen", date.today().isoformat()))
    existing, reclassified_out = core.reclassify_jobs(existing, tracking)
    if reclassified_out:
        print(f"{reclassified_out} ofertas guardadas ya no encajan con los filtros y se retiran")
    closed_jobs = [j for j in existing if j["url"] in closed]
    core.close_jobs(tracking, closed_jobs, core.EXPIRED, "Indeed la da por cerrada")
    existing = [j for j in existing if j["url"] not in closed]
    merged, stats = core.merge_jobs(existing, new_jobs, tracking, keep_alive_tracked=indeed_ok)
    jobs = core.sort_jobs(merged)
    core.save_jobs(jobs)
    core.save_tracking(tracking)

    failed = [r["name"] for r, ok, _ in results if not ok]
    print(f"\n{total_raw} ofertas descargadas -> {len(new_jobs)} encajan con tus perfiles y zonas")
    print(f"  nuevas: {stats['nuevas']} | ya cargadas (no se duplican): {stats['ya_cargadas']} | "
          f"caducadas/retiradas antes (no vuelven): {stats['bloqueadas']} | "
          f"cerradas en Indeed: {len(closed_jobs)} | retiradas hoy: {stats['retiradas']}")
    if failed:
        print(f"  ejecuciones fallidas: {', '.join(failed)}")
    print(f"{len(jobs)} ofertas guardadas en {core.JOBS_FILE}")
    for pkey, profile in config.PROFILES.items():
        print(f"  {profile['label']:<32} {sum(j['profile'] == pkey for j in jobs)}")
    print("\nSiguiente paso: python scraper/render_pages.py")
    return 0


if __name__ == "__main__":
    sys.exit(main())
