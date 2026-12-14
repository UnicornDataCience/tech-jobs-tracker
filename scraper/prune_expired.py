"""Elimina del listado las ofertas que ya no admiten candidatos.

Visita cada enlace y da la oferta por cerrada si responde 404/410 o si la
página dice que está cerrada. Las ofertas cerradas se quitan de
scraper/data/jobs.json y quedan marcadas como "caducada" en el registro de
seguimiento (scraper/data/seguimiento.json), así que no vuelven a cargarse.

Si un portal bloquea la comprobación (Indeed e InfoJobs suelen pedir un
navegador real) la oferta se conserva: se retirará sola cuando deje de
aparecer en las búsquedas durante MAX_AGE_DAYS días.

Uso:
    python scraper/prune_expired.py
"""

from __future__ import annotations

import urllib.error
import urllib.request
from collections import Counter
from concurrent.futures import ThreadPoolExecutor

import core

EXPIRED_MARKERS = [
    "oferta caducada",
    "este empleo ha caducado",
    "esta oferta ha caducado",
    "oferta cerrada",
    "oferta finalizada",
    "ya no admite candidatos",
    "ya no se aceptan mas candidaturas",   # InfoJobs
    "este empleo ha caducado en indeed",   # Indeed
    "ya no acepta candidaturas",
    "no admite mas inscripciones",
    "proceso cerrado",
    "no longer available",
    "no longer accepting applications",
    "job has expired",
    "this job has expired",
    "this job is no longer",
    "la oferta ya no esta disponible",
    "puesto cerrado",
    "la vacante ha sido cerrada",
    "plazo de inscripcion cerrado",
]

# Páginas de bloqueo anti-bots: no dicen nada sobre la oferta.
BLOCKED_MARKERS = [
    "no podemos identificar tu navegador",
    "enable javascript and cookies",
    "please make sure that cookies and javascript are enabled",
    "verify you are human",
    "eres humano o un robot",
    "verificacion adicional requerida",
]

USER_AGENT = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36"

OPEN, CLOSED, UNKNOWN = "abierta", "cerrada", "no verificable"


def check(url: str) -> str:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            if "offer-no-accesible" in resp.geturl():   # InfoJobs redirige así las cerradas
                return CLOSED
            body = core.normalize(resp.read(400_000).decode("utf-8", errors="ignore"))
    except urllib.error.HTTPError as exc:
        return CLOSED if exc.code in (404, 410) else UNKNOWN
    except Exception:
        return UNKNOWN
    if any(marker in body for marker in BLOCKED_MARKERS):
        return UNKNOWN
    return CLOSED if any(marker in body for marker in EXPIRED_MARKERS) else OPEN


def main() -> None:
    jobs = core.load_jobs()
    if not jobs:
        print("No hay ofertas guardadas.")
        return
    with ThreadPoolExecutor(max_workers=8) as pool:
        results = list(pool.map(check, (j["url"] for j in jobs)))

    tracking = core.load_tracking()
    closed = [j for j, r in zip(jobs, results) if r == CLOSED]
    kept = [j for j, r in zip(jobs, results) if r != CLOSED]
    core.close_jobs(tracking, closed, core.EXPIRED, "el portal la da por cerrada")
    core.save_jobs(kept)
    core.save_tracking(tracking)

    by_source: dict[str, Counter] = {}
    for job, result in zip(jobs, results):
        by_source.setdefault(job["source"], Counter())[result] += 1
    for source, counts in sorted(by_source.items()):
        print(f"  {source:<12} " + ", ".join(f"{n} {r}" for r, n in counts.most_common()))
    for job in closed:
        print(f"  - cerrada: {job['title']} ({job['company']})")
    print(f"{len(closed)} ofertas cerradas eliminadas, {len(kept)} en el listado")
    print("Siguiente paso: python scraper/render_pages.py")


if __name__ == "__main__":
    main()
