"""Lógica común: normalizar ofertas, clasificarlas y guardarlas."""

from __future__ import annotations

import json
import os
import re
import sys
import unicodedata
from datetime import date, timedelta
from difflib import SequenceMatcher
from pathlib import Path
from typing import Any

import config

# La consola de Windows usa cp1252 por defecto: evita errores al imprimir
# tildes o símbolos.
for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(encoding="utf-8", errors="replace")

SCRAPER_DIR = Path(__file__).resolve().parent
ROOT = SCRAPER_DIR.parent
DATA_DIR = SCRAPER_DIR / "data"
RAW_DIR = DATA_DIR / "raw"
JOBS_FILE = DATA_DIR / "jobs.json"
TRACKING_FILE = DATA_DIR / config.TRACKING_FILE_NAME


# ---------------------------------------------------------------------------
# Entorno
# ---------------------------------------------------------------------------

def load_dotenv(path: Path = ROOT / ".env") -> None:
    """Carga variables KEY=VALUE de un .env sin sobrescribir las existentes."""
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


# ---------------------------------------------------------------------------
# Texto
# ---------------------------------------------------------------------------

def normalize(text: str) -> str:
    """Minúsculas y sin tildes, para comparar con las regex de config."""
    text = unicodedata.normalize("NFKD", text or "")
    return "".join(c for c in text if not unicodedata.combining(c)).lower()


def _compile(pattern: str | None) -> re.Pattern | None:
    return re.compile(pattern) if pattern else None


def text_of(value: Any, default: str = "") -> str:
    """Extrae un texto legible de un campo que puede ser str, número, dict o lista."""
    if value is None or value == "":
        return default
    if isinstance(value, str):
        return value.strip() or default
    if isinstance(value, (int, float)):
        return str(value)
    if isinstance(value, dict):
        for key in ("text", "formatted", "formattedAddressShort", "display", "name",
                    "title", "city", "viewJob", "canonical", "url", "value"):
            if isinstance(value.get(key), str) and value[key].strip():
                return value[key].strip()
        return default
    if isinstance(value, list):
        parts = [text_of(v) for v in value]
        return ", ".join(p for p in parts if p) or default
    return default


def first_of(item: dict, *keys: str, default: str = "") -> str:
    for key in keys:
        val = text_of(item.get(key))
        if val:
            return val
    return default


# ---------------------------------------------------------------------------
# Clasificación por perfil
# ---------------------------------------------------------------------------

_TITLE_RE = {k: _compile(p["title_regex"]) for k, p in config.PROFILES.items()}
_PROFILE_EXCLUDE_RE = {k: _compile(p.get("exclude_title_regex")) for k, p in config.PROFILES.items()}
_PROFILE_CONTEXT_RE = {k: _compile(p.get("context_regex")) for k, p in config.PROFILES.items()}
_EXCLUDE_RE = _compile(config.EXCLUDE_TITLE_REGEX)
_HCM_ROLE = _compile(config.HCM_RULES["role_regex"])
_HCM_HR = _compile(config.HCM_RULES["hr_regex"])
_HCM_VENDOR = _compile(config.HCM_RULES["vendor_regex"])
_HCM_HR_SOFTWARE = _compile(config.HCM_RULES["hr_software_regex"])
_HCM_SOFTWARE = _compile(config.HCM_RULES["software_regex"])
_HCM_COMPANY = _compile(config.HCM_RULES["company_regex"])
_HCM_EXCLUDE = _compile(config.HCM_RULES["exclude_regex"])
_HCM_HR_ONLY_COMPANY = _compile(config.HCM_RULES["hr_only_company_regex"])
# "Consultor/a", "Ingeniero/a", "Técnico(a)" -> "consultor", "ingeniero", "tecnico"
_GENDER_RE = re.compile(r"\s?/\s?(a|as|o|os|e|es|x)\b|\((a|as|o|e)\)")


def _is_hcm(title: str, company: str, desc: str) -> bool:
    if not _HCM_ROLE.search(title):
        return False
    everything = f"{title} {company} {desc}"
    hr_in_title = bool(_HCM_HR.search(title) or _HCM_HR_SOFTWARE.search(title))
    vendor = bool(_HCM_VENDOR.search(everything) or _HCM_HR_SOFTWARE.search(everything))
    hr_context = (hr_in_title or (vendor and _HCM_HR.search(desc))
                  or _HCM_HR_ONLY_COMPANY.search(company))
    software_context = vendor or _HCM_SOFTWARE.search(title) or _HCM_SOFTWARE.search(desc)
    return bool(hr_context and software_context)


def _matches_profile(key: str, title: str, desc: str) -> bool:
    if not (_TITLE_RE[key] and _TITLE_RE[key].search(title)):
        return False
    if _PROFILE_EXCLUDE_RE[key] and _PROFILE_EXCLUDE_RE[key].search(title):
        return False
    context = _PROFILE_CONTEXT_RE[key]
    return not context or bool(context.search(title) or context.search(desc))


def classify_profile(title: str, company: str = "", desc: str = "") -> str | None:
    """Devuelve la clave del perfil de la oferta, o None si no es de interés."""
    t = _GENDER_RE.sub("", normalize(title))
    c, d = normalize(company), normalize(desc)
    if not t or _EXCLUDE_RE.search(t):
        return None
    for key in config.CLASSIFY_ORDER:
        if key == "hcm":
            if _is_hcm(t, c, d):
                # Una oferta HCM de SAP o de una empresa que no es fabricante se
                # descarta del todo (no se recoloca en otro perfil).
                if _HCM_EXCLUDE.search(f"{t} {d}") or not _HCM_COMPANY.search(c):
                    return None
                return key
        elif _matches_profile(key, t, d):
            return key
    return None


# ---------------------------------------------------------------------------
# Ubicación
# ---------------------------------------------------------------------------

_LOC_RE = [(loc["key"], _compile(loc["regex"])) for loc in config.LOCATIONS]
_REMOTE_RE = _compile(config.REMOTE["regex"])
_REMOTE_DESC_RE = _compile(config.REMOTE["description_regex"])
_HYBRID_RE = _compile(config.REMOTE["hybrid_regex"])
LOCATION_PRIORITY = {loc["key"]: i for i, loc in enumerate(config.LOCATIONS)}
LOCATION_PRIORITY[config.REMOTE["key"]] = len(config.LOCATIONS)


def classify_location(location: str, title: str = "", desc: str = "",
                      remote_hint: str = "") -> tuple[str | None, bool]:
    """Devuelve (zona, es_remoto).

    zona es la clave de la primera ubicación preferida que aparece en el campo
    de ubicación, "remoto" si solo es remota, o None si no nos interesa.
    """
    loc, t, d, hint = normalize(location), normalize(title), normalize(desc), normalize(remote_hint)
    head = f"{loc} {t}"
    if _HYBRID_RE.search(head) and not _REMOTE_DESC_RE.search(head):
        is_remote = False
    else:
        is_remote = bool(
            _REMOTE_RE.search(head) or _REMOTE_RE.search(hint) or _REMOTE_DESC_RE.search(d)
        )
    for key, regex in _LOC_RE:
        if regex.search(loc):
            return key, is_remote
    if is_remote:
        return config.REMOTE["key"], True
    return None, False


# ---------------------------------------------------------------------------
# Almacenamiento
# ---------------------------------------------------------------------------

def dedupe_key(job: dict) -> str:
    """Misma oferta publicada en varios portales -> misma clave."""
    title = re.sub(r"[^a-z0-9]", "", normalize(job["title"]))
    company = normalize(job.get("company", ""))
    # "EPAM Systems, Inc." y "EPAM Systems" son la misma empresa.
    # "Sage Software, Inc." y "Sage", "Bayer Corporation" y "Bayer" también.
    company = re.sub(r"[,.]?\s*\b(inc|s\.?l\.?u?|s\.?a\.?u?|ltd|llc|gmbh|ag|plc|corp|corporation|"
                     r"company|co|group|grupo|holdings?|software|spain|espana|limited|llp|n\.?v|s\.?r\.?l|"
                     r"consulting|systems|automation)\b\.?", "", company)
    company = re.sub(r"[^a-z0-9]", "", company)
    return f"{title}|{company}"


# Si una oferta aparece en varios portales se muestra la de la fuente más fiable
# (la web de la empresa primero; Glassdoor, que suele ser un agregador, al final).
SOURCE_PRIORITY = ["Web de la empresa", "InfoJobs", "Tecnoempleo", "Indeed", "Michael Page", "Glassdoor"]


def source_rank(job: dict) -> int:
    src = job.get("source", "")
    return SOURCE_PRIORITY.index(src) if src in SOURCE_PRIORITY else len(SOURCE_PRIORITY)


def dedupe_jobs(jobs: list[dict]) -> list[dict]:
    """Quita duplicados (misma clave) quedándose con la fuente preferida."""
    best: dict[str, dict] = {}
    for job in jobs:
        key = dedupe_key(job)
        if key not in best or source_rank(job) < source_rank(best[key]):
            if key in best:
                job["first_seen"] = min(job.get("first_seen", ""), best[key].get("first_seen", "")) or job.get("first_seen")
            best[key] = job
    # Misma oferta con otro nombre de empresa ("BBVA" y "Banco Bilbao Vizcaya
    # Argentaria"): mismo título y descripción casi idéntica.
    by_title: dict[str, list[dict]] = {}
    for job in sorted(best.values(), key=source_rank):
        same = by_title.setdefault(normalize(job["title"]), [])
        twin = next((k for k in same if _same_text(k, job)), None)
        if twin:
            twin["first_seen"] = min(twin["first_seen"], job["first_seen"])
            twin["last_seen"] = max(twin["last_seen"], job["last_seen"])
        else:
            same.append(job)
    return [job for same in by_title.values() for job in same]


def _same_text(a: dict, b: dict) -> bool:
    x, y = a.get("description") or "", b.get("description") or ""
    return min(len(x), len(y)) >= 200 and SequenceMatcher(None, x, y, autojunk=False).ratio() >= 0.9


def rekey_tracking(tracking: dict) -> dict:
    """Recalcula las claves del registro (si cambia dedupe_key). Si dos entradas
    coinciden, gana la cerrada: una oferta caducada no debe volver."""
    out: dict[str, dict] = {}
    for entry in tracking.values():
        key = dedupe_key(entry)
        cur = out.get(key)
        if cur is None or (cur.get("status") == ACTIVE and entry.get("status") != ACTIVE):
            out[key] = entry
    return out


def load_jobs() -> list[dict]:
    if not JOBS_FILE.exists():
        return []
    return json.loads(JOBS_FILE.read_text(encoding="utf-8"))


def save_jobs(jobs: list[dict]) -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    JOBS_FILE.write_text(json.dumps(jobs, ensure_ascii=False, indent=2), encoding="utf-8")


# ---------------------------------------------------------------------------
# Registro de seguimiento
# ---------------------------------------------------------------------------
# {clave: {title, company, url, profile, first_seen, last_seen, status, closed_on, reason}}
# status: "activa" (en el listado), "caducada" (el portal la da por cerrada) o
# "retirada" (lleva MAX_AGE_DAYS sin aparecer). Las dos últimas no vuelven.

ACTIVE = "activa"
EXPIRED = "caducada"
RETIRED = "retirada"


def load_tracking() -> dict[str, dict]:
    if not TRACKING_FILE.exists():
        return {}
    return rekey_tracking(json.loads(TRACKING_FILE.read_text(encoding="utf-8")))


def save_tracking(tracking: dict[str, dict]) -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    TRACKING_FILE.write_text(json.dumps(tracking, ensure_ascii=False, indent=2), encoding="utf-8")


def track(tracking: dict, job: dict, status: str, today: str, reason: str = "") -> None:
    entry = tracking.setdefault(dedupe_key(job), {
        "title": job["title"], "company": job.get("company", ""), "url": job["url"],
        "profile": job.get("profile", ""), "first_seen": job.get("first_seen", today),
    })
    entry["last_seen"] = job.get("last_seen", today)
    entry["status"] = status
    if status != ACTIVE:
        entry["closed_on"] = today
        entry["reason"] = reason


def close_jobs(tracking: dict, jobs: list[dict], status: str, reason: str,
               today: date | None = None) -> None:
    """Marca ofertas como caducadas o retiradas para que no vuelvan a cargarse."""
    for job in jobs:
        track(tracking, job, status, (today or date.today()).isoformat(), reason)


def is_closed(tracking: dict, job: dict, closed_urls: set[str] | None = None) -> bool:
    entry = tracking.get(dedupe_key(job))
    if entry and entry.get("status") != ACTIVE:
        return True
    return bool(closed_urls) and job.get("url") in closed_urls


def reclassify_jobs(jobs: list[dict], tracking: dict, today: date | None = None) -> tuple[list[dict], int]:
    """Vuelve a aplicar los filtros de perfil a las ofertas guardadas.

    Si se ajusta un filtro en config.py, las ofertas que ya no encajan salen del
    listado (quedan como "retirada" en el registro) y las demás se reasignan a
    su perfil actual. Devuelve (ofertas, retiradas).
    """
    kept, dropped = [], []
    for job in jobs:
        profile = classify_profile(job["title"], job.get("company", ""), job.get("description", ""))
        if profile:
            job["profile"] = profile
            kept.append(job)
        else:
            dropped.append(job)
    close_jobs(tracking, dropped, RETIRED, "ya no encaja con los filtros de perfil", today)
    return kept, len(dropped)


def merge_jobs(existing: list[dict], new: list[dict], tracking: dict,
               today: date | None = None,
               keep_alive_tracked: bool = False) -> tuple[list[dict], dict[str, int]]:
    """Une las ofertas nuevas con las guardadas.

    - Una oferta ya cargada no se duplica: se actualiza su "última vez vista".
    - Una oferta caducada o retirada (según el registro) no vuelve a entrar.
    - Las que llevan más de MAX_AGE_DAYS sin aparecer se retiran.
    - keep_alive_tracked: las ofertas "tracked" (Indeed avisa cuando se cierran)
      cuentan como vistas hoy, salvo que su publicación supere MAX_LISTING_DAYS.
    Devuelve (ofertas, contadores).
    """
    today = today or date.today()
    iso = today.isoformat()
    if keep_alive_tracked:
        listing_cutoff = (today - timedelta(days=config.MAX_LISTING_DAYS)).isoformat()
        for job in existing:
            if job.get("tracked") and (job.get("published") or job.get("first_seen", "")) >= listing_cutoff:
                job["last_seen"] = iso
    closed_urls = {e["url"] for e in tracking.values() if e.get("status") != ACTIVE}
    by_key: dict[str, dict] = {dedupe_key(j): j for j in dedupe_jobs(existing)}
    stats = {"nuevas": 0, "ya_cargadas": 0, "bloqueadas": 0, "retiradas": 0}
    for job in new:
        key = dedupe_key(job)
        if is_closed(tracking, job, closed_urls):
            stats["bloqueadas"] += 1
            continue
        old = by_key.get(key)
        if old:
            stats["ya_cargadas"] += 1
        elif key not in tracking or tracking[key].get("status") != ACTIVE:
            stats["nuevas"] += 1
        job["last_seen"] = iso
        job["first_seen"] = old["first_seen"] if old else tracking.get(key, {}).get("first_seen", iso)
        # La misma oferta en otro portal: se queda la versión de la fuente preferida.
        if old and source_rank(old) < source_rank(job):
            old["last_seen"] = iso
            continue
        by_key[key] = job
    cutoff = (today - timedelta(days=config.MAX_AGE_DAYS)).isoformat()
    kept, stale = [], []
    for job in by_key.values():
        (kept if job.get("last_seen", "") >= cutoff else stale).append(job)
    unique = dedupe_jobs(kept)
    ids = {id(j) for j in unique}
    close_jobs(tracking, [j for j in kept if id(j) not in ids], RETIRED, "duplicada de otra oferta", today)
    kept = unique
    close_jobs(tracking, stale, RETIRED, f"sin aparecer en {config.MAX_AGE_DAYS} días", today)
    for job in kept:
        track(tracking, job, ACTIVE, iso)
    stats["retiradas"] = len(stale)
    return kept, stats


def sort_jobs(jobs: list[dict]) -> list[dict]:
    """Por zona preferida, después las más recientes primero."""
    return sorted(
        jobs,
        key=lambda j: (
            LOCATION_PRIORITY.get(j.get("area"), 99),
            # Más reciente primero: invertimos la fecha comparando en negativo.
            -int((j.get("published") or j.get("first_seen") or "0").replace("-", "")[:8] or 0),
            j["title"].lower(),
        ),
    )
