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

TECH_EXCLUDE = [
    "mozo", "almacén", "almacen", "dependiente", "cajero", "reponedor", "limpieza",
    "panadería", "panaderia", "supermercado", "operario", "peón", "peon", "recepcionista",
    "sales advisor", "tienda", "cocinero", "conductor", "repartidor", "camarero", "camarera",
    "azafata", "azafato", "camionero", "vigilante", "auxiliar de enfermería", "enfermero"
]

TECH_REQUIRED = [
    "ai", "ia", "artificial", "learning", "data", "datos", "scientist", "engineer", "ingeniero",
    "python", "backend", "llm", "rag", "etl", "machine", "cloud", "aws", "azure", "analytics",
    "desarrollador", "developer", "maching", "ml", "nlp", "visión", "vision", "algoritmos"
]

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
        for k in ("viewJob", "canonical", "url", "name", "formatted", "city", "text", "display", "title"):
            if val.get(k) and isinstance(val[k], str):
                return val[k].strip()
    return default

def is_valid_tech_job(title, desc):
    t = title.lower()
    if any(bad in t for bad in TECH_EXCLUDE):
        return False
    full = f"{title} {desc}".lower()
    return any(req in full for req in TECH_REQUIRED)

def run_indeed(query, location, name, fromage="3", max_items=20):
    url = f"https://api.apify.com/v2/acts/kaix~indeed-scraper/runs?token={TOKEN}&waitForFinish=120"
    payload = {
        "country": "ES",
        "query": query,
        "location": location,
        "fromage": fromage,
        "maxItems": max_items
    }
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST"
    )
    print(f"[{name}] Starting query '{query}' in '{location}'...")
    try:
        with urllib.request.urlopen(req, timeout=130) as resp:
            data = json.loads(resp.read().decode("utf-8"))["data"]
            ds_id = data["defaultDatasetId"]
            print(f"[{name}] Done. Dataset: {ds_id}")
        
        ds_url = f"https://api.apify.com/v2/datasets/{ds_id}/items?token={TOKEN}&format=json"
        with urllib.request.urlopen(ds_url, timeout=60) as ds_resp:
            items = json.loads(ds_resp.read().decode("utf-8"))
            print(f"[{name}] Retrieved {len(items)} items")
            return items
    except Exception as e:
        print(f"[{name}] Error: {e}")
        return []

all_jobs = []

# Queries targeting user's priority profiles
q1 = run_indeed('"AI Engineer" OR "Machine Learning" OR "Data Scientist"', "Madrid", "ai_madrid", fromage="3", max_items=15)
q2 = run_indeed('"Data Engineer" OR "Python Developer" OR "Consultor IA"', "Madrid", "data_madrid", fromage="3", max_items=15)
q3 = run_indeed('"AI Engineer" OR "Data Engineer" OR "Machine Learning"', "Barcelona", "tech_bcn", fromage="7", max_items=15)
q4 = run_indeed('"AI Engineer" OR "Data Engineer" OR "Data Scientist" OR "Python"', "Málaga", "tech_malaga", fromage="14", max_items=10)
q5 = run_indeed('"AI Engineer" OR "LLM" OR "Data Engineer" OR "Machine Learning"', "Remoto", "tech_remoto", fromage="7", max_items=15)

for q in [q1, q2, q3, q4, q5]:
    for item in q:
        title = safe_str(item.get("title"))
        desc = safe_str(item.get("description"))
        if is_valid_tech_job(title, desc):
            item["recruiterEmail"] = extract_email(desc)
            all_jobs.append(item)

out_file = os.path.join(OUT_DIR, "profile_matched_jobs.json")
with open(out_file, "w", encoding="utf-8") as f:
    json.dump(all_jobs, f, ensure_ascii=False, indent=2)

print(f"Total valid profile tech jobs collected: {len(all_jobs)}")
