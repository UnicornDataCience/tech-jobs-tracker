import json
import os
import re
import urllib.request
from typing import Any, Dict, List

APIFY_TOKEN = os.environ.get("APIFY_TOKEN")
if not APIFY_TOKEN:
    raise RuntimeError(
        "Missing APIFY_TOKEN environment variable. "
        "Set it in your environment or .env file before running."
    )

OUT_DIR = os.path.join(os.path.dirname(__file__), "data")
os.makedirs(OUT_DIR, exist_ok=True)


def extract_email(text: Any) -> str:
    """Extract the first email address found in a job description, if any."""
    if not text:
        return ""
    if not isinstance(text, str):
        text = json.dumps(text, ensure_ascii=False)
    match = re.search(r"[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}", text)
    return match.group(0) if match else ""


def run_actor(actor_id: str, payload: Dict[str, Any], name: str) -> List[Dict[str, Any]]:
    """Run an Apify actor via REST API v2 and return dataset items."""
    url = f"https://api.apify.com/v2/acts/{actor_id}/runs?token={APIFY_TOKEN}&waitForFinish=120"
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        url, data=data, headers={"Content-Type": "application/json"}, method="POST"
    )
    print(f"[{name}] Starting actor {actor_id}...")
    with urllib.request.urlopen(req, timeout=130) as resp:
        res = json.loads(resp.read().decode("utf-8"))
        dataset_id = res["data"]["defaultDatasetId"]
        status = res["data"]["status"]
        print(f"[{name}] Status: {status}, Dataset: {dataset_id}")

    ds_url = f"https://api.apify.com/v2/datasets/{dataset_id}/items?token={APIFY_TOKEN}&format=json"
    with urllib.request.urlopen(ds_url, timeout=60) as ds_resp:
        items = json.loads(ds_resp.read().decode("utf-8"))

    for item in items:
        desc = item.get("description") or item.get("descriptionText") or ""
        item["recruiterEmail"] = extract_email(desc)

    out_path = os.path.join(OUT_DIR, f"{name}.json")
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(items, f, ensure_ascii=False, indent=2)
    print(f"[{name}] Saved {len(items)} items to {out_path}")
    return items


def main() -> None:
    # 1. Junior AI / Data / Backend / Integracion de datos (last 24h)
    tech_keywords = (
        '("backend" OR "data engineer" OR "ingeniero de datos" OR '
        '"data scientist" OR "científico de datos" OR '
        '"data analyst" OR "analista de datos" OR '
        '"inteligencia artificial" OR "IA" OR "machine learning" OR '
        '"AI engineer" OR "ingeniero de IA" OR '
        '"AI developer" OR "desarrollador IA" OR '
        '"LLM engineer" OR "ingeniero de LLM" OR '
        '"ML engineer" OR "ingeniero ML" OR '
        '"integración de datos" OR "ETL" OR "API REST")'
    )
    indeed_tech_payload = {
        "country": "ES",
        "query": f"junior {tech_keywords}",
        "location": "España",
        "fromage": "1",
        "maxItems": 25,
    }
    run_actor("kaix~indeed-scraper", indeed_tech_payload, "indeed_tech_24h")

    # 2. TecnoEmpleo
    tecnoempleo_payload = {
        "queries": [
            "AI engineer",
            "Data engineer",
            "Data scientist",
            "Backend",
            "Machine learning",
            "LLM",
        ],
        "locations": ["Madrid", "Barcelona"],
        "maxItems": 25,
        "dedupe": True,
    }
    run_actor("nomad-agent~tecnoempleo-scraper", tecnoempleo_payload, "tecnoempleo_tech_24h")

    # 3. InfoJobs (recent)
    infojobs_payload = {
        "query": "AI engineer OR Data engineer OR Backend",
        "maxItems": 20,
    }
    run_actor("igolaizola~infojobs-scraper", infojobs_payload, "infojobs_tech")

    # 4. Vendedor Campaña Navidad Madrid (recent)
    indeed_navidad_payload = {
        "country": "ES",
        "query": "vendedor navidad",
        "location": "Madrid",
        "fromage": "3",
        "maxItems": 15,
    }
    run_actor("kaix~indeed-scraper", indeed_navidad_payload, "indeed_navidad_madrid")


if __name__ == "__main__":
    main()
