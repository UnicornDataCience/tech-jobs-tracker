"""Busca ofertas en Indeed, InfoJobs y Tecnoempleo vía Apify.

Solo se conservan las ofertas que encajan con uno de los perfiles de
config.PROFILES y que están en Madrid, Barcelona, Andalucía o en remoto.
El resultado se acumula en scraper/data/jobs.json.

Uso:
    python scraper/scrape_jobs.py              # consulta Apify (gasta créditos)
    python scraper/scrape_jobs.py --reuse-raw  # reprocesa la última descarga, sin Apify
    python scraper/scrape_jobs.py --plan       # muestra las ejecuciones previstas y sale
    python scraper/scrape_jobs.py --only indeed_hcm_madrid,infojobs_hcm   # solo algunas
"""

from __future__ import annotations

import argparse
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


# ---------------------------------------------------------------------------
# Plan de ejecuciones
# ---------------------------------------------------------------------------

def _indeed_from_days() -> str:
    """Mayor valor admitido por Indeed (1, 3, 7, 14) que no supera POSTED_WITHIN_DAYS."""
    allowed = [d for d in (1, 3, 7, 14) if d <= config.POSTED_WITHIN_DAYS]
    return str(allowed[-1]) if allowed else "1"


def _infojobs_since() -> str:
    days = config.POSTED_WITHIN_DAYS
    return "last-24-hours" if days <= 1 else "last-7-days" if days <= 7 else "last-15-days"


def build_runs() -> list[dict]:
    """Lista de ejecuciones de actores Apify a lanzar."""
    runs = []
    remote_key = config.REMOTE["key"]
    for pkey, profile in config.PROFILES.items():
        if config.SOURCES_ENABLED.get("indeed"):
            base = {"country": "ES", "keyword": profile["indeed_keyword"],
                    "maxItems": config.INDEED_MAX_ITEMS, "sort": "date"}
            for loc in config.LOCATIONS:
                runs.append({
                    "name": f"indeed_{pkey}_{loc['key']}",
                    "source": "indeed",
                    "payload": {**base, "location": loc["indeed_location"], "fromDays": _indeed_from_days()},
                })
            # En el modo básico del actor, "fromDays" anula el filtro "remote",
            # así que aquí no se usa: la antigüedad se filtra después por fecha.
            runs.append({
                "name": f"indeed_{pkey}_{remote_key}",
                "source": "indeed",
                "payload": {**base, "location": "España", "remote": "remote"},
            })
        if config.SOURCES_ENABLED.get("infojobs"):
            queries = profile["infojobs_queries"]
            for qi, query in enumerate(queries, 1):
                suffix = f"_q{qi}" if len(queries) > 1 else ""
                base = {"query": query, "maxItems": config.INFOJOBS_MAX_ITEMS,
                        "sortBy": "recent", "sinceDate": _infojobs_since()}
                for loc in config.LOCATIONS:
                    for province in loc["infojobs_provinces"]:
                        runs.append({
                            "name": f"infojobs_{pkey}{suffix}_{province}",
                            "source": "infojobs",
                            "payload": {**base, "province": province},
                        })
                runs.append({
                    "name": f"infojobs_{pkey}{suffix}_{remote_key}",
                    "source": "infojobs",
                    "payload": {**base, "teleworking": ["remote-only"]},
                })
    if config.SOURCES_ENABLED.get("tecnoempleo"):
        queries = list(dict.fromkeys(q for p in config.PROFILES.values() for q in p["tecnoempleo_queries"]))
        # El actor admite como máximo 20 búsquedas por ejecución.
        chunks = [queries[i:i + 20] for i in range(0, len(queries), 20)]
        for ci, chunk in enumerate(chunks, 1):
            suffix = f"_{ci}" if len(chunks) > 1 else ""
            base = {
                "schemaVersion": "nomad-agent-simple-inventory-search-v2",
                "queries": chunk,
                "maxItems": config.TECNOEMPLEO_MAX_ITEMS,
                "postedWithin": f"{config.POSTED_WITHIN_DAYS}d",
                # Sin supresión de repetidas: queremos volver a ver las ofertas
                # que siguen abiertas para actualizar su fecha de "última vez vista".
                "dedupe": {"enabled": False, "key": ""},
            }
            runs.append({
                "name": f"tecnoempleo_zonas{suffix}",
                "source": "tecnoempleo",
                "payload": {**base, "locations": [loc["tecnoempleo_location"] for loc in config.LOCATIONS]},
            })
            runs.append({
                "name": f"tecnoempleo_{remote_key}{suffix}",
                "source": "tecnoempleo",
                "payload": {**base, "locations": ["ES"], "locationTypes": ["remote"]},
            })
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


def run_actor(run: dict, token: str) -> list[dict]:
    """Lanza un actor, espera a que termine y guarda los items en data/raw."""
    actor = config.APIFY_ACTORS[run["source"]]
    name = run["name"]
    try:
        info = _request(f"{API}/acts/{actor}/runs?waitForFinish=60", token, run["payload"])["data"]
        deadline = time.monotonic() + config.RUN_TIMEOUT_SECONDS
        while info["status"] not in TERMINAL_STATUSES and time.monotonic() < deadline:
            info = _request(f"{API}/actor-runs/{info['id']}?waitForFinish=60", token)["data"]
        if info["status"] != "SUCCEEDED":
            print(f"[{name}] La ejecución terminó con estado {info['status']}")
            return []
        items = _request(f"{API}/datasets/{info['defaultDatasetId']}/items?format=json&clean=true", token)
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")[:400]
        print(f"[{name}] Error HTTP {exc.code}: {detail}")
        return []
    except (urllib.error.URLError, KeyError, ValueError, TimeoutError) as exc:
        print(f"[{name}] Error: {exc}")
        return []
    if not isinstance(items, list):
        items = []
    core.RAW_DIR.mkdir(parents=True, exist_ok=True)
    (core.RAW_DIR / f"{name}.json").write_text(json.dumps(items, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[{name}] {len(items)} ofertas descargadas")
    return items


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
    return f"{' – '.join(parts)} {period}".strip() if parts else ""


def _indeed(item: dict) -> dict:
    salary = item.get("salary") if isinstance(item.get("salary"), dict) else {}
    arrangement = item.get("workArrangement") if isinstance(item.get("workArrangement"), dict) else {}
    remote_hint = " ".join(filter(None, [
        "remote" if arrangement.get("isRemote") else "",
        core.text_of(arrangement.get("remoteWorkType")),
        core.text_of(arrangement.get("locationType")),
    ]))
    url = core.text_of(_get(item, "urls", "indeed"))
    if not url and item.get("id"):
        url = f"https://es.indeed.com/viewjob?jk={item['id']}"
    return {
        "title": core.text_of(item.get("title")),
        "company": core.text_of(_get(item, "company", "name")),
        "location": core.text_of(_get(item, "location", "formatted")) or core.text_of(item.get("location")),
        "url": url,
        "salary": core.text_of(salary.get("text"))
                  or _money_range(salary.get("min") or salary.get("exact"), salary.get("max"),
                                  core.text_of(salary.get("period"))),
        "published": _date(_get(item, "dates", "posted")),
        "description": core.text_of(_get(item, "description", "text")) or core.text_of(item.get("snippet")),
        "remote_hint": remote_hint,
    }


def _infojobs(item: dict) -> dict:
    city = core.text_of(item.get("city"))
    province = core.text_of(_get(item, "province", "value"))
    location = city if not province or normalize_eq(city, province) else f"{city}, {province}".strip(", ")
    telework = core.text_of(_get(item, "teleworking", "value"))
    return {
        "title": core.text_of(item.get("title")),
        "company": core.text_of(_get(item, "author", "name")),
        "location": location,
        "url": core.text_of(item.get("link")),
        "salary": core.text_of(item.get("salaryDescription"))
                  or _money_range(_get(item, "salaryMin", "value"), _get(item, "salaryMax", "value"),
                                  core.text_of(_get(item, "salaryPeriod", "value"))),
        "published": _date(item.get("published")),
        "description": core.text_of(item.get("requirementMin")) or core.text_of(item.get("description")),
        # InfoJobs: "Solo teletrabajo", "Híbrido" o "Presencial".
        "remote_hint": "remote" if "solo teletrabajo" in core.normalize(telework) else "",
    }


def _generic(item: dict) -> dict:
    """Tecnoempleo y cualquier otro portal: prueba los nombres de campo habituales."""
    remote_hint = " ".join(
        core.text_of(v) if not isinstance(v, bool) else ("remote" if v else "")
        for k, v in item.items()
        if any(s in k.lower() for s in ("remot", "telework", "worktype", "locationtype", "workplace", "modalit"))
    )
    return {
        "title": core.first_of(item, "title", "jobTitle", "positionName"),
        "company": core.first_of(item, "company", "companyName", "employer", "hiringOrganization"),
        "location": core.first_of(item, "location", "locations", "city", "province", "region"),
        "url": core.first_of(item, "url", "link", "applyUrl", "jobUrl"),
        "salary": core.first_of(item, "salary", "salaryText", "salaryRange")
                  or _money_range(item.get("salaryMin"), item.get("salaryMax")),
        "published": next((d for d in (_date(item.get(k)) for k in
                          ("postedAt", "datePosted", "publishedAt", "published", "date", "firstSeenAt")) if d), ""),
        "description": core.first_of(item, "description", "descriptionText", "requirements", "snippet"),
        "remote_hint": remote_hint,
    }


def normalize_eq(a: str, b: str) -> bool:
    return core.normalize(a).strip() == core.normalize(b).strip()


PARSERS = {"indeed": (_indeed, "Indeed"), "infojobs": (_infojobs, "InfoJobs"), "tecnoempleo": (_generic, "Tecnoempleo")}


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


def filter_and_classify(source: str, items: list[dict], today: date | None = None) -> list[dict]:
    oldest = ((today or date.today()) - timedelta(days=config.POSTED_WITHIN_DAYS)).isoformat()
    kept = []
    for item in items:
        if not isinstance(item, dict):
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
        kept.append(job)
    return kept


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
            print(f"{r['name']:<32} {json.dumps(r['payload'], ensure_ascii=False)}")
        print(f"\nTotal: {len(runs)} ejecuciones de Apify")
        return 0

    results: list[tuple[str, list[dict]]] = []
    if args.reuse_raw:
        for r in runs:
            path = core.RAW_DIR / f"{r['name']}.json"
            if path.exists():
                results.append((r["source"], json.loads(path.read_text(encoding="utf-8"))))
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
        results = [(r["source"], items) for r, items in zip(runs, fetched)]

    new_jobs = []
    for source, items in results:
        new_jobs.extend(filter_and_classify(source, items))
    total_raw = sum(len(items) for _, items in results)

    tracking = core.load_tracking()
    if not tracking:
        # Primera vez con registro: las ofertas ya guardadas cuentan como cargadas.
        for job in core.load_jobs():
            core.track(tracking, job, core.ACTIVE, job.get("last_seen", date.today().isoformat()))
    merged, stats = core.merge_jobs(core.load_jobs(), new_jobs, tracking)
    jobs = core.sort_jobs(merged)
    core.save_jobs(jobs)
    core.save_tracking(tracking)

    print(f"\n{total_raw} ofertas descargadas -> {len(new_jobs)} encajan con tus perfiles y zonas")
    print(f"  nuevas: {stats['nuevas']} | ya cargadas (no se duplican): {stats['ya_cargadas']} | "
          f"caducadas/retiradas antes (no vuelven): {stats['bloqueadas']} | retiradas hoy: {stats['retiradas']}")
    print(f"{len(jobs)} ofertas guardadas en {core.JOBS_FILE}")
    for pkey, profile in config.PROFILES.items():
        print(f"  {profile['label']:<26} {sum(j['profile'] == pkey for j in jobs)}")
    print("\nSiguiente paso: python scraper/render_pages.py")
    return 0


if __name__ == "__main__":
    sys.exit(main())
