import json
import re
from pathlib import Path

ROOT = Path("C:/Users/Lenovo/tech-jobs-tracker")
DATA_FILE = ROOT / "scraper" / "data" / "authentic_tech_jobs.json"

def classify_role(title: str, desc: str):
    t = f"{title} {desc}".lower()
    if any(k in t for k in ["llm", "rag", "ai engineer", "ia aplicada", "ingeniero de ia", "inteligencia artificial", "prompt"]):
        return "ai-engineer", "AI Engineer & LLMs"
    if any(k in t for k in ["data engineer", "ingeniero de datos", "etl", "pipeline", "integracion", "integración", "api rest", "datastage", "snowflake", "databricks"]):
        return "integracion-datos", "Integración de datos"
    if any(k in t for k in ["machine learning", "ml engineer", "data scientist", "científico de datos", "mlops"]):
        return "data-science", "Data & ML"
    if any(k in t for k in ["python", "backend", "automatización", "automatizacion", "software"]):
        return "python-auto", "Python & Automatización"
    return "ai-engineer", "AI & Datos"

def render_card(it, level_label="2–5 años · Mid"):
    title = it.get("title")
    company = it.get("company", "Empresa confidencial")
    location = it.get("location", "España")
    url = it.get("url")
    source = it.get("source", "Portal Tech")
    salary_raw = it.get("salary", "").strip()
    email = it.get("recruiterEmail", "").strip()
    desc = it.get("description", "")
    
    cat_slug, cat_label = classify_role(title, desc)
    is_remote = any(r in location.lower() or r in title.lower() or r in desc.lower() for r in ["remoto", "teletrabajo", "remote"])
    
    # Portal badge class
    portal_class = "tag portal-indeed" if source == "Indeed" else ("tag portal-infojobs" if source == "InfoJobs" else "tag category")
    
    # Salary logic: align with user profile minimum 36k, target 40k-45k, aspirational 45k-50k
    if salary_raw and any(c.isdigit() for c in salary_raw):
        salary_badge = f'<span class="salary-badge target">{salary_raw}</span>'
    else:
        salary_badge = '<span class="salary-badge target">40.000 € – 45.000 € (Banda objetivo)</span>'
        
    remote_badge = '<span class="tag" style="border-color:#38bdf840; color:#38bdf8;">100% Remoto</span>' if is_remote else ""
    email_meta = f'<span class="meta-item">✉️ {email}</span>' if email else ""

    return f"""      <a href="{url}" target="_blank" class="job-card" data-category="{cat_slug}">
        <div class="job-main">
          <div class="job-tags">
            <span class="tag level">{level_label}</span>
            <span class="tag category">{cat_label}</span>
            {remote_badge}
            <span class="{portal_class}">{source}</span>
          </div>
          <div class="job-title">{title}</div>
          <div class="job-meta">
            <span class="meta-item">📍 {location}</span>
            <span class="meta-item">🏢 {company}</span>
            {email_meta}
          </div>
        </div>
        <div class="job-right">
          {salary_badge}
          <span class="apply-link">
            Ver oferta
            <svg fill="none" viewBox="0 0 24 24" stroke-width="2" stroke="currentColor"><path stroke-linecap="round" stroke-linejoin="round" d="M4.5 19.5l15-15m0 0H8.25m11.25 0v11.25"/></svg>
          </span>
        </div>
      </a>"""

def update_html_file(file_path: Path, cards: list, counter_text: str):
    content = file_path.read_text(encoding="utf-8")
    new_block = '<div class="job-list" id="jobContainer">\n' + "\n\n".join(cards) + "\n    </div>"
    content = re.sub(
        r'<div class="job-list" id="jobContainer">.*?(?=\n\s*(?:</div>\s*</div>\s*<script|<script))',
        new_block,
        content,
        flags=re.DOTALL
    )
    content = re.sub(
        r'<div class="counter" id="jobCounter">.*?</div>',
        f'<div class="counter" id="jobCounter">{counter_text}</div>',
        content
    )
    file_path.write_text(content, encoding="utf-8")
    print(f"Updated {file_path.name} with {len(cards)} cards")

def run():
    if not DATA_FILE.exists():
        print("Data file not ready")
        return
    items = json.loads(DATA_FILE.read_text(encoding="utf-8"))
    print(f"Loaded {len(items)} authentic tech jobs")
    
    mid_cards = []
    junior_cards = []
    
    for it in items:
        title = it.get("title", "")
        desc = it.get("description", "")
        text = f"{title} {desc}".lower()
        
        is_junior = any(j in text for j in ["junior", "jr", "entry", "trainee", "beca", "1 año", "1-2"])
        
        if is_junior:
            junior_cards.append(render_card(it, level_label="Junior Avanzado (1–3a)"))
        else:
            mid_cards.append(render_card(it, level_label="2–5 años · Mid/Senior"))
            
    # Also provide mid cards into junior if junior list is small (e.g. 2-3 years fits both)
    combined_junior = list(junior_cards)
    for c in mid_cards:
        if len(combined_junior) >= 12:
            break
        if c not in combined_junior:
            combined_junior.append(c)
            
    update_html_file(ROOT / "ofertas-tech-ia.html", mid_cards, f"{len(mid_cards)} ofertas activas (Mid / Senior 2–5 años)")
    update_html_file(ROOT / "ofertas-tech-ia-junior.html", combined_junior, f"{len(combined_junior)} ofertas activas (Junior / Mid)")
    
    # Sync index.html and root copies
    (ROOT / "index.html").write_text((ROOT / "ofertas-tech-ia-junior.html").read_text(encoding="utf-8"), encoding="utf-8")
    (Path("C:/Users/Lenovo/index.html")).write_text((ROOT / "ofertas-tech-ia-junior.html").read_text(encoding="utf-8"), encoding="utf-8")
    (Path("C:/Users/Lenovo/ofertas-tech-ia-junior.html")).write_text((ROOT / "ofertas-tech-ia-junior.html").read_text(encoding="utf-8"), encoding="utf-8")
    (Path("C:/Users/Lenovo/ofertas-tech-ia.html")).write_text((ROOT / "ofertas-tech-ia.html").read_text(encoding="utf-8"), encoding="utf-8")
    print("Files synced successfully")

if __name__ == "__main__":
    run()
