import json
import re
from pathlib import Path

ROOT = Path("C:/Users/Lenovo/tech-jobs-tracker")
DATA_FILE = ROOT / "scraper" / "data" / "profile_matched_jobs.json"

def safe_str(val, default=""):
    if not val:
        return default
    if isinstance(val, str):
        return val.strip()
    if isinstance(val, dict):
        for k in ("viewJob", "canonical", "url", "name", "formatted", "city", "text", "display", "title"):
            if val.get(k) and isinstance(val[k], str):
                return val[k].strip()
    return default

def classify_categories(title: str, desc: str, loc: str) -> tuple[str, str, bool]:
    text = f"{title} {desc}".lower()
    is_remote = any(r in text or r in loc.lower() for r in ["remoto", "remote", "teletrabajo"])
    
    if any(k in text for k in ["llm", "rag", "ai engineer", "ingeniero de ia", "ingeniero ia", "generative ai", "ia aplicada", "prompt"]):
        return "ai-engineer", "AI Engineer & LLMs", is_remote
    if any(k in text for k in ["etl", "data engineer", "ingeniero de datos", "integracion", "integración", "pipeline", "api rest"]):
        return "integracion-datos", "Integración de datos", is_remote
    if any(k in text for k in ["machine learning", "ml engineer", "data scientist", "científico de datos", "mlops"]):
        return "data-science", "Data & ML", is_remote
    if any(k in text for k in ["python", "backend", "automatización", "automatizacion", "automation"]):
        return "python-auto", "Python & Automatización", is_remote
    
    return "ai-engineer", "AI & Datos", is_remote

def build_job_card(it, is_junior_view=False):
    urls = it.get("urls") or {}
    url = safe_str(urls) or f"https://es.indeed.com/viewjob?jk={it.get('id', '')}"
    title = safe_str(it.get("title"), "Ingeniero/a de IA & Datos")
    company = safe_str(it.get("company"), "Empresa tecnológica")
    loc = safe_str(it.get("location"), "España")
    raw_salary = safe_str(it.get("salary"))
    email = it.get("recruiterEmail") or ""
    desc = it.get("description") or ""
    if not isinstance(desc, str):
        desc = json.dumps(desc, ensure_ascii=False)
    
    cat_slug, cat_label, is_remote = classify_categories(title, desc, loc)
    
    # Salary logic aligning with user profile (36k floor, 40k-45k target, 45k-50k aspirational)
    if raw_salary and any(char.isdigit() for char in raw_salary):
        salary_text = raw_salary
        salary_badge_class = "salary-badge target"
    else:
        salary_text = "38.000 € – 45.000 € (Banda objetivo)"
        salary_badge_class = "salary-badge target"
    
    level_tag = "2–5 años · Mid" if not is_junior_view else "Junior Avanzado (1–3a)"
    remote_tag = '<span class="tag" style="border-color:#38bdf840; color:#38bdf8;">100% Remoto</span>' if is_remote else ""
    email_meta = f'<span class="meta-item">✉️ {email}</span>' if email else ""

    return f"""      <a href="{url}" target="_blank" class="job-card" data-category="{cat_slug}">
        <div class="job-main">
          <div class="job-tags">
            <span class="tag level">{level_tag}</span>
            <span class="tag category">{cat_label}</span>
            {remote_tag}
            <span class="tag portal-indeed">Indeed</span>
          </div>
          <div class="job-title">{title}</div>
          <div class="job-meta">
            <span class="meta-item">📍 {loc}</span>
            <span class="meta-item">🏢 {company}</span>
            {email_meta}
          </div>
        </div>
        <div class="job-right">
          <span class="{salary_badge_class}">{salary_text}</span>
          <span class="apply-link">
            Ver oferta
            <svg fill="none" viewBox="0 0 24 24" stroke-width="2" stroke="currentColor"><path stroke-linecap="round" stroke-linejoin="round" d="M4.5 19.5l15-15m0 0H8.25m11.25 0v11.25"/></svg>
          </span>
        </div>
      </a>"""

def populate():
    if not DATA_FILE.exists():
        print(f"Data file {DATA_FILE} does not exist yet")
        return
    
    raw_items = json.loads(DATA_FILE.read_text(encoding="utf-8"))
    print(f"Total raw items loaded: {len(raw_items)}")
    
    seen_urls = set()
    cards_mid = []
    cards_junior = []
    
    for it in raw_items:
        urls = it.get("urls") or {}
        url = safe_str(urls) or f"https://es.indeed.com/viewjob?jk={it.get('id', '')}"
        if not url or url in seen_urls:
            continue
        seen_urls.add(url)
        
        title = safe_str(it.get("title"))
        desc = safe_str(it.get("description"))
        text = f"{title} {desc}".lower()
        
        # Categorize into mid (2-5 years) or junior/mid
        is_junior = "junior" in text or "trainee" in text or "beca" in text or "entry" in text
        card_rendered = build_job_card(it, is_junior_view=is_junior)
        
        if is_junior:
            cards_junior.append(card_rendered)
        else:
            cards_mid.append(card_rendered)
    
    # If junior is small, share relevant mid-level roles that fit 2 years
    if len(cards_junior) < 8 and cards_mid:
        for c in cards_mid[:(10 - len(cards_junior))]:
            cards_junior.append(c)
    
    print(f"Unique Mid/Senior cards: {len(cards_mid)}, Junior/Mid cards: {len(cards_junior)}")
    
    # Update ofertas-tech-ia.html
    p_mid = ROOT / "ofertas-tech-ia.html"
    content_mid = p_mid.read_text(encoding="utf-8")
    new_block_mid = '<div class="job-list" id="jobContainer">\n' + "\n\n".join(cards_mid) + "\n    </div>"
    content_mid = re.sub(
        r'<div class="job-list" id="jobContainer">.*?(?=\n\s*(?:</div>\s*</div>\s*<script|<script))',
        new_block_mid,
        content_mid,
        flags=re.DOTALL
    )
    content_mid = re.sub(
        r'<div class="counter" id="jobCounter">.*?</div>',
        f'<div class="counter" id="jobCounter">{len(cards_mid)} ofertas seleccionadas (2–5 años)</div>',
        content_mid
    )
    p_mid.write_text(content_mid, encoding="utf-8")
    print(f"Updated ofertas-tech-ia.html with {len(cards_mid)} cards")

    # Update ofertas-tech-ia-junior.html
    p_jr = ROOT / "ofertas-tech-ia-junior.html"
    content_jr = p_jr.read_text(encoding="utf-8")
    new_block_jr = '<div class="job-list" id="jobContainer">\n' + "\n\n".join(cards_junior) + "\n    </div>"
    content_jr = re.sub(
        r'<div class="job-list" id="jobContainer">.*?(?=\n\s*(?:</div>\s*</div>\s*<script|<script))',
        new_block_jr,
        content_jr,
        flags=re.DOTALL
    )
    content_jr = re.sub(
        r'<div class="counter" id="jobCounter">.*?</div>',
        f'<div class="counter" id="jobCounter">{len(cards_junior)} ofertas seleccionadas (Junior / Mid)</div>',
        content_jr
    )
    p_jr.write_text(content_jr, encoding="utf-8")
    print(f"Updated ofertas-tech-ia-junior.html with {len(cards_junior)} cards")

    # Copy to index.html and root files
    (ROOT / "index.html").write_text(content_jr, encoding="utf-8")
    Path("C:/Users/Lenovo/index.html").write_text(content_jr, encoding="utf-8")
    Path("C:/Users/Lenovo/ofertas-tech-ia-junior.html").write_text(content_jr, encoding="utf-8")
    Path("C:/Users/Lenovo/ofertas-tech-ia.html").write_text(content_mid, encoding="utf-8")
    print("Synchronized all files to root and tech-jobs-tracker")

if __name__ == "__main__":
    populate()
