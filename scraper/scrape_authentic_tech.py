import json
import os
import re
import urllib.request
import urllib.error

TOKEN = os.environ.get("APIFY_TOKEN")
if not TOKEN:
    raise RuntimeError("Missing APIFY_TOKEN environment variable.")
OUT_DIR = r"C:\Users\Lenovo\tech-jobs-tracker\scraper\data"
os.makedirs(OUT_DIR, exist_ok=True)

TECH_TITLE_REQUIRED_REGEX = re.compile(
    r"\b(ai|ia|engineer|ingeniero|ingeniera|data|datos|scientist|cient[ií]fico|developer|desarrollador|python|backend|machine learning|ml|llm|rag|etl|analytics|analyst|analista|consultor|cloud|architect|arquitecto|software|automatizaci[oó]n|platform)\b",
    re.IGNORECASE
)

STRICT_FORBIDDEN_REGEX = re.compile(
    r"\b(auxiliar|reposici[oó]n|caja|cajas|vendedor|vendedora|camarero|camarera|mozo|almac[eé]n|azafata|azafato|pasaje|rampa|dependiente|dependienta|panader[ií]a|supermercado|pe[oó]n|limpieza|teleoperador|teleoperadora|taller|tienda|comercial|ventas|sales advisor|bienestar|recepcionista|enfermer[oó]a)\b",
    re.IGNORECASE
)

def extract_email(text):
    if not text:
        return ""
    if not isinstance(text, str):
        text = json.dumps(text, ensure_ascii=False)
    m = re.search(r"[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}", text)
    return m.group(0) if m else ""

def safe_str(val, default=""):
    if not val:
        return default
    if isinstance(val, str):
        return val.strip()
    if isinstance(val, dict):
        for k in ("title", "name", "formatted", "viewJob", "canonical", "url", "text", "city"):
            if val.get(k) and isinstance(val[k], str):
                return val[k].strip()
    return default

def is_valid_tech_title(title):
    t = safe_str(title)
    if not t:
        return False
    if STRICT_FORBIDDEN_REGEX.search(t):
        return False
    if not TECH_TITLE_REQUIRED_REGEX.search(t):
        return False
    return True

collected_jobs = []
seen_titles = set()

def add_job(source, title, company, location, url, salary="", desc=""):
    title = safe_str(title)
    if not is_valid_tech_title(title):
        return
    norm_title = re.sub(r"[^a-zA-Z0-9]", "", title.lower())
    if norm_title in seen_titles:
        return
    seen_titles.add(norm_title)
    
    email = extract_email(desc)
    collected_jobs.append({
        "source": source,
        "title": title,
        "company": safe_str(company, "Empresa confidencial"),
        "location": safe_str(location, "España"),
        "url": safe_str(url),
        "salary": safe_str(salary),
        "recruiterEmail": email,
        "description": safe_str(desc)[:500]
    })
    print(f"  [+] ({source}) {title} - {company} ({location})")

# 1. InfoJobs
print("\n--- Scraping InfoJobs ---")
for kw in ["AI Engineer", "Data Engineer", "Machine Learning", "Data Scientist"]:
    url = f"https://api.apify.com/v2/acts/igolaizola~infojobs-scraper/runs?token={TOKEN}&waitForFinish=60"
    payload = {"query": kw, "maxItems": 10}
    try:
        req = urllib.request.Request(url, data=json.dumps(payload).encode(), headers={"Content-Type": "application/json"}, method="POST")
        with urllib.request.urlopen(req, timeout=70) as r:
            res = json.loads(r.read().decode())
            ds_id = res["data"]["defaultDatasetId"]
            ds_url = f"https://api.apify.com/v2/datasets/{ds_id}/items?token={TOKEN}&format=json"
            with urllib.request.urlopen(ds_url, timeout=30) as r2:
                items = json.loads(r2.read().decode())
                print(f"InfoJobs '{kw}': {len(items)} items")
                for it in items:
                    add_job(
                        "InfoJobs",
                        it.get("title"),
                        it.get("company"),
                        it.get("location") or it.get("city") or "España",
                        it.get("link") or it.get("url"),
                        it.get("salaryDescription") or it.get("salary"),
                        it.get("description")
                    )
    except Exception as e:
        print(f"InfoJobs '{kw}' error: {e}")

# 2. TecnoEmpleo
print("\n--- Scraping TecnoEmpleo ---")
try:
    url = f"https://api.apify.com/v2/acts/nomad-agent~tecnoempleo-scraper/runs?token={TOKEN}&waitForFinish=60"
    payload = {
        "queries": ["AI Engineer", "Data Engineer", "Machine Learning", "Data Scientist", "Python IA"],
        "maxItems": 25
    }
    req = urllib.request.Request(url, data=json.dumps(payload).encode(), headers={"Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(req, timeout=70) as r:
        res = json.loads(r.read().decode())
        ds_id = res["data"]["defaultDatasetId"]
        ds_url = f"https://api.apify.com/v2/datasets/{ds_id}/items?token={TOKEN}&format=json"
        with urllib.request.urlopen(ds_url, timeout=30) as r2:
            items = json.loads(r2.read().decode())
            print(f"TecnoEmpleo: {len(items)} items")
            for it in items:
                add_job(
                    "TecnoEmpleo",
                    it.get("title") or it.get("jobTitle"),
                    it.get("company") or it.get("companyName"),
                    it.get("location") or it.get("province") or "España",
                    it.get("url") or it.get("link"),
                    it.get("salary") or it.get("salaryRange"),
                    it.get("description") or it.get("requirements")
                )
except Exception as e:
    print(f"TecnoEmpleo error: {e}")

# 3. Indeed with exact queries
print("\n--- Scraping Indeed ---")
for kw in ["AI Engineer", "Data Engineer"]:
    url = f"https://api.apify.com/v2/acts/kaix~indeed-scraper/runs?token={TOKEN}&waitForFinish=60"
    payload = {"country": "ES", "query": kw, "location": "Madrid", "fromage": "7", "maxItems": 10}
    try:
        req = urllib.request.Request(url, data=json.dumps(payload).encode(), headers={"Content-Type": "application/json"}, method="POST")
        with urllib.request.urlopen(req, timeout=70) as r:
            res = json.loads(r.read().decode())
            ds_id = res["data"]["defaultDatasetId"]
            ds_url = f"https://api.apify.com/v2/datasets/{ds_id}/items?token={TOKEN}&format=json"
            with urllib.request.urlopen(ds_url, timeout=30) as r2:
                items = json.loads(r2.read().decode())
                print(f"Indeed '{kw}': {len(items)} items")
                for it in items:
                    urls = it.get("urls") or {}
                    link = safe_str(urls) or f"https://es.indeed.com/viewjob?jk={it.get('id', '')}"
                    add_job(
                        "Indeed",
                        it.get("title"),
                        it.get("company"),
                        it.get("location"),
                        link,
                        it.get("salary"),
                        it.get("description")
                    )
    except Exception as e:
        print(f"Indeed '{kw}' error: {e}")

out_path = os.path.join(OUT_DIR, "authentic_tech_jobs.json")
with open(out_path, "w", encoding="utf-8") as f:
    json.dump(collected_jobs, f, ensure_ascii=False, indent=2)

print(f"\nSUCCESS: Saved {len(collected_jobs)} authentic tech jobs to {out_path}")
