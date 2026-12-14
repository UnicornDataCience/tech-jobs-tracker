# 🛰️ Tech Jobs Tracker · España

Buscador personal de ofertas de empleo en España, centrado en **siete perfiles**:

| Perfil | Qué incluye |
| :--- | :--- |
| **Integración de datos** | Integration consultant, consultor/a de integraciones, integration engineer, iPaaS (MuleSoft, Boomi…), ETL |
| **Data Engineer** | Data engineer, ingeniero/a de datos, analytics engineer, Big Data / Databricks |
| **Implantación HCM / HRIS** | Implantación y consultoría de software de RRHH (HR Tech): Bizneo, Endalia, Sage, Zoho, Lucca, Factorial… |
| **IA aplicada** | AI engineer, GenAI / LLM engineer, ingeniero/a de datos GenAI, IA generativa |
| **Behavioral** | Behavioral economics / science / design, economía y ciencias del comportamiento |
| **UX Research** | UX researcher, user research, design researcher, investigación de usuarios, usabilidad |
| **Responsible / Human-Centered AI** | Responsible AI, AI ethics, gobernanza de la IA, AI Act, trustworthy AI, human-centered AI |

Solo se guardan ofertas en estas zonas, en este orden de preferencia:
**1. Madrid · 2. Barcelona · 3. Andalucía · 4. Remoto (España)**.

Las ofertas se obtienen de **Indeed**, **InfoJobs** y **Tecnoempleo** mediante actores de [Apify](https://apify.com)
y se publican en una única página estática (`index.html`) con filtros por perfil y por zona.

---

## 🚀 Uso

Requisitos: Python 3.10+ (sin dependencias externas) y un token de Apify.

```bash
cp .env.example .env      # y pega tu APIFY_TOKEN en .env

python scraper/scrape_jobs.py --plan     # ver qué búsquedas se lanzarán (no gasta créditos)
python scraper/scrape_jobs.py            # buscar ofertas en Apify
python scraper/scrape_jobs.py --only indeed_hcm_madrid,infojobs_hcm_q1_madrid   # solo algunas búsquedas
python scraper/prune_expired.py          # quitar ofertas que ya no admiten candidatos
python scraper/render_pages.py           # generar index.html
```

- Solo se guardan ofertas publicadas en los últimos 14 días (`POSTED_WITHIN_DAYS`).
- Las ofertas se **acumulan** entre ejecuciones en `scraper/data/jobs.json`. Una oferta que no vuelve a aparecer en 21 días se retira.
- **Registro de seguimiento** (`scraper/data/seguimiento.json`): guarda cada oferta que ha pasado por el listado y su estado
  (`activa`, `caducada` o `retirada`). Una oferta ya cargada no se duplica (misma clave título + empresa, aunque venga de otro portal)
  y una caducada o retirada no vuelve a entrar aunque un portal la siga devolviendo.
- `prune_expired.py` visita cada enlace: si el portal responde 404/410 o dice que la oferta está cerrada, la quita y la marca como
  `caducada`. Indeed e InfoJobs bloquean estas comprobaciones automáticas; sus ofertas se retiran cuando dejan de aparecer.
- Las respuestas originales de Apify se guardan en `scraper/data/raw/`. Con `python scraper/scrape_jobs.py --reuse-raw` puedes reprocesarlas (por ejemplo, después de cambiar un filtro) sin volver a gastar créditos.
- `scraper/data/` no se sube a Git.

## ⚙️ Personalizar la búsqueda

Todo está en [`scraper/config.py`](scraper/config.py):

- `PROFILES`: búsquedas que se envían a cada portal y expresiones regulares que deciden si un título encaja
  (con exclusiones y contexto obligatorio por perfil, p. ej. "integración" debe ir con software o datos).
- `HCM_RULES`: reglas del perfil HCM (rol de implantación/consultoría + contexto de RRHH + contexto de software).
- `LOCATIONS` / `REMOTE`: zonas aceptadas, su orden de preferencia, cómo se busca cada una en cada portal
  (p. ej. provincias de InfoJobs para Andalucía) y cómo se detecta el teletrabajo.
- `EXCLUDE_TITLE_REGEX`: títulos que se descartan siempre.
- `*_MAX_ITEMS`, `POSTED_WITHIN_DAYS`, `MAX_AGE_DAYS`: volumen de cada búsqueda y antigüedad de las ofertas.

Cada pasada completa lanza **72 ejecuciones de Apify**: 28 de Indeed (7 perfiles × 4 zonas), 40 de InfoJobs
(8 búsquedas × Madrid, Barcelona, Sevilla, Málaga y remoto) y 4 de Tecnoempleo (bloques de 20 búsquedas × zonas/remoto).
Los actores cobran por oferta devuelta, así que una pasada cuesta del orden de **0,40–0,60 $**. Para gastar menos, baja los `*_MAX_ITEMS`
o desactiva portales en `SOURCES_ENABLED`.

## 🗂️ Estructura

```
index.html                 # página generada (la que se publica)
scraper/
  config.py                # perfiles, zonas y límites
  core.py                  # clasificación, ubicación y almacenamiento
  scrape_jobs.py           # descarga de Apify + filtrado
  prune_expired.py         # elimina ofertas caducadas
  render_pages.py          # genera index.html
  template.html            # plantilla de la página
```

## 🌐 Despliegue en GitHub Pages

1. En GitHub, ve a **Settings** > **Pages**.
2. En **Build and deployment** > **Branch**, selecciona `main` y `/ (root)`.
3. Guarda. La página quedará en `https://<tu-usuario>.github.io/<nombre-repositorio>/`.

La web es 100 % estática: no contiene claves ni hace llamadas a Apify al visitarla.

---

Basado en [UnicornDataCience/tech-jobs-tracker](https://github.com/UnicornDataCience/tech-jobs-tracker) · MIT License
