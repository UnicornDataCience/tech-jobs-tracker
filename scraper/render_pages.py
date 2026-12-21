"""Genera index.html a partir de scraper/data/jobs.json y scraper/template.html.

Uso:
    python scraper/render_pages.py
"""

from __future__ import annotations

import html
from datetime import datetime

import config
import core

TEMPLATE = core.SCRAPER_DIR / "template.html"
OUTPUT = core.ROOT / "index.html"

ARROW_SVG = (
    '<svg fill="none" viewBox="0 0 24 24" stroke-width="2" stroke="currentColor">'
    '<path stroke-linecap="round" stroke-linejoin="round" d="M4.5 19.5l15-15m0 0H8.25m11.25 0v11.25"/></svg>'
)
PORTAL_CLASS = {"Indeed": "portal-indeed", "InfoJobs": "portal-infojobs", "Tecnoempleo": "portal-tecno",
                "Glassdoor": "portal-glassdoor", "Michael Page": "portal-michaelpage",
                "Web de la empresa": "portal-empresa"}
AREA_LABELS = {loc["key"]: loc["label"] for loc in config.LOCATIONS}
AREA_LABELS[config.REMOTE["key"]] = config.REMOTE["label"]

e = html.escape


def button(value: str, label: str, active: bool = False) -> str:
    cls = "filter-btn active" if active else "filter-btn"
    return f'<button class="{cls}" data-value="{e(value)}">{e(label)}</button>'


def render_card(job: dict) -> str:
    profile = config.PROFILES[job["profile"]]
    area = job["area"]
    tags = [
        f'<span class="tag p-{e(job["profile"])}">{e(profile["label"])}</span>',
        f'<span class="tag area">{e(AREA_LABELS.get(area, area))}</span>',
    ]
    if job.get("remote") and area != config.REMOTE["key"]:
        tags.append('<span class="tag remote">Remoto</span>')
    tags.append(f'<span class="tag {PORTAL_CLASS.get(job["source"], "")}">{e(job["source"])}</span>')

    meta = [f'<span class="meta-item">📍 {e(job.get("location") or "España")}</span>',
            f'<span class="meta-item">🏢 {e(job.get("company") or "Empresa confidencial")}</span>']
    if job.get("published"):
        meta.append(f'<span class="meta-item">🗓️ {e(job["published"])}</span>')
    if job.get("recruiter_email"):
        meta.append(f'<span class="meta-item">✉️ {e(job["recruiter_email"])}</span>')

    salary = (f'<span class="salary-badge">{e(job["salary"])}</span>' if job.get("salary")
              else '<span class="salary-badge muted">Salario no publicado</span>')

    return f"""      <a href="{e(job['url'])}" target="_blank" rel="noopener noreferrer" class="job-card"
         data-profile="{e(job['profile'])}" data-area="{e(area)}" data-remote="{1 if job.get('remote') else 0}">
        <div class="job-main">
          <div class="job-tags">{''.join(tags)}</div>
          <div class="job-title">{e(job['title'])}</div>
          <div class="job-meta">{''.join(meta)}</div>
        </div>
        <div class="job-right">
          {salary}
          <span class="apply-link">Ver oferta {ARROW_SVG}</span>
        </div>
      </a>"""


def render(jobs: list[dict]) -> str:
    jobs = [j for j in core.sort_jobs(jobs) if j.get("profile") in config.PROFILES]

    profile_buttons = [button("all", "Todos", active=True)] + [
        button(k, p["label"]) for k, p in config.PROFILES.items()
    ]
    area_buttons = [button("all", "Todas", active=True)] + [
        button(loc["key"], loc["label"]) for loc in config.LOCATIONS
    ] + [button(config.REMOTE["key"], config.REMOTE["label"])]

    if jobs:
        cards = "\n\n".join(render_card(j) for j in jobs)
    else:
        cards = ('      <div class="empty">Todavía no hay ofertas. Ejecuta '
                 '<code>python scraper/scrape_jobs.py</code> y después '
                 '<code>python scraper/render_pages.py</code>.</div>')

    page = TEMPLATE.read_text(encoding="utf-8")
    replacements = {
        "<!--PROFILE_BUTTONS-->": "\n          ".join(profile_buttons),
        "<!--AREA_BUTTONS-->": "\n          ".join(area_buttons),
        "<!--COUNT-->": f"{len(jobs)} oferta{'' if len(jobs) == 1 else 's'}",
        "<!--JOBS-->": cards,
        "<!--UPDATED-->": datetime.now().strftime("%d/%m/%Y %H:%M"),
    }
    for marker, value in replacements.items():
        page = page.replace(marker, value)
    return page


def main() -> None:
    jobs = core.load_jobs()
    OUTPUT.write_text(render(jobs), encoding="utf-8", newline="\n")
    print(f"index.html generado con {len(jobs)} ofertas")


if __name__ == "__main__":
    main()
