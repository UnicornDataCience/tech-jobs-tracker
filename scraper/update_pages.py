import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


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
