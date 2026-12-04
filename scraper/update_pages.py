import re
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

EXPIRED_MARKERS = [
    "oferta caducada",
    "este empleo ha caducado",
    "este empleo a caducado",
    "esta oferta ha caducado",
    "oferta cerrada",
    "no longer available",
    "job has expired",
    "this job is no longer",
    "la oferta ya no está disponible",
    "puesto cerrado",
    "la vacante ha sido cerrada",
    "plazo de inscripción cerrado",
]


def is_url_expired(url: str) -> bool:
    """Return True if the job URL returns 404/410 or contains an expired-offer message."""
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
            )
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            body = resp.read(50000).decode("utf-8", errors="ignore").lower()
            return any(marker in body for marker in EXPIRED_MARKERS)
    except urllib.error.HTTPError as e:
        return e.code in (404, 410)
    except Exception:
        return False


def remove_expired_jobs(filename: str) -> None:
    """Remove expired job cards from an HTML file and update its counter."""
    p = ROOT / filename
    if not p.exists():
        return
    html = p.read_text(encoding="utf-8")
    urls = re.findall(r'<a href="(https?://[^"]+)"[^>]*class="job-card"', html)
    if not urls:
        return

    with ThreadPoolExecutor(max_workers=8) as ex:
        results = list(ex.map(is_url_expired, urls))

    expired_urls = [u for u, expired in zip(urls, results) if expired]
    for url in expired_urls:
        pattern = rf'\s*<a href="{re.escape(url)}"[^>]*class="job-card"[^>]*>.*?</a>'
        html = re.sub(pattern, "", html, flags=re.DOTALL)

    count = len(re.findall(r'class="job-card"', html))
    html = re.sub(
        r'<div class="counter" id="jobCounter">.*?</div>',
        f'<div class="counter" id="jobCounter">{count} ofertas encontradas</div>',
        html,
    )
    p.write_text(html, encoding="utf-8")
    print(f"[{filename}] Removed {len(expired_urls)} expired, {count} active remaining")


def update_vendedor() -> None:
    """Remove Black Friday references and cards from ofertas-vendedor.html."""
    p = ROOT / "ofertas-vendedor.html"
    if not p.exists():
        return
    html = p.read_text(encoding="utf-8")
    html = html.replace("Black Friday, Navidad y Fines de Semana", "Campaña de Navidad y Fines de Semana")
    html = html.replace(
        '        <button class="filter-btn" onclick="filterJobs(\'black-friday\', this)">Black Friday</button>\n',
        "",
    )
    html = html.replace(
        '<button class="filter-btn" onclick="filterJobs(\'black-friday\', this)">Black Friday</button>',
        "",
    )
    html = re.sub(r"\s*<!-- BLACK FRIDAY \(MADRID\) -->", "", html)
    html = re.sub(r'\s*<a [^>]*data-category="black-friday"[^>]*>.*?</a>', "", html, flags=re.DOTALL)

    count = len(re.findall(r'class="job-card"', html))
    html = re.sub(
        r'<div class="counter" id="jobCounter">.*?</div>',
        f'<div class="counter" id="jobCounter">{count} ofertas encontradas</div>',
        html,
    )
    p.write_text(html, encoding="utf-8")
    print(f"Updated {p.name}: {count} cards")


if __name__ == "__main__":
    update_vendedor()
    for fname in ("ofertas-tech-ia-junior.html", "ofertas-tech-ia.html", "ofertas-vendedor.html"):
        remove_expired_jobs(fname)
