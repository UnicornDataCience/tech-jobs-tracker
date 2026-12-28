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

Las ofertas se obtienen de **Indeed**, **InfoJobs**, **Tecnoempleo**, **Glassdoor** y **Michael Page** mediante actores de [Apify](https://apify.com)
(uno por portal)
y se publican en una única página estática (`index.html`) con filtros por perfil y por zona.

---

## 🚀 Uso

Requisitos: Python 3.10+ (sin dependencias externas) y un token de Apify.

```bash
cp .env.example .env      # y pega tu APIFY_TOKEN en .env

python scraper/scrape_jobs.py --plan     # ver qué búsquedas se lanzarán (no gasta créditos)
python scraper/scrape_jobs.py            # buscar ofertas en Apify
python scraper/scrape_jobs.py --only indeed_hcm_madrid,infojobs_hcm_q1_madrid   # solo algunas búsquedas
python scraper/scrape_vendors.py         # ofertas de las webs de Bizneo, Factorial, Endalia, Sage, Zoho y Lucca
python scraper/prune_expired.py          # quitar ofertas que ya no admiten candidatos
python scraper/render_pages.py           # generar index.html
```

- Solo se guardan ofertas publicadas en los últimos 14 días (`POSTED_WITHIN_DAYS`).
- Las ofertas se **acumulan** entre ejecuciones en `scraper/data/jobs.json`. Una oferta que no vuelve a aparecer en 21 días se retira.
- **Registro de seguimiento** (`scraper/data/seguimiento.json`): guarda cada oferta que ha pasado por el listado y su estado
  (`activa`, `caducada` o `retirada`). Una oferta ya cargada no se duplica (misma clave título + empresa, aunque venga de otro portal; se ignoran sufijos como "Inc.", "Group" o "Software",
  también cuentan como la misma dos ofertas con igual título y texto casi idéntico aunque cambie el nombre de la empresa, y se muestra
  la versión de la fuente preferida: web de la empresa, InfoJobs, Tecnoempleo, Indeed, Michael Page y por último Glassdoor)
  y una caducada o retirada no vuelve a entrar aunque un portal la siga devolviendo.
- `prune_expired.py` visita cada enlace: si el portal responde 404/410 o dice que la oferta está cerrada, la quita y la marca como
  `caducada`. Indeed e InfoJobs bloquean estas comprobaciones automáticas.
- **Indeed avisa de sus ofertas cerradas** (`INDEED_TRACK_CLOSED`): su actor recuerda lo que entregó, devuelve solo las ofertas nuevas
  y marca las que se han cerrado desde la pasada anterior, que se eliminan. Las demás siguen en el listado (hasta `MAX_LISTING_DAYS`).
- Las respuestas originales de Apify se guardan en `scraper/data/raw/`. Con `python scraper/scrape_jobs.py --reuse-raw` puedes reprocesarlas (por ejemplo, después de cambiar un filtro) sin volver a gastar créditos.
- `scrape_vendors.py` lee directamente las webs de empleo de los proveedores HCM (Bizneo, Factorial, Endalia, Sage, Zoho y Lucca),
  sin Apify ni coste. Aplica los mismos filtros de perfil y zona; una oferta que desaparece de la web de su empresa se marca como `caducada`.
  Con `--dry-run` muestra lo que encontraría sin guardar nada.
- Cada pasada vuelve a clasificar las ofertas guardadas: las que ya no encajan con los filtros (p. ej. tras añadir una exclusión) se retiran.
- `scraper/data/` no se sube a Git.

## ⚙️ Personalizar la búsqueda

Todo está en [`scraper/config.py`](scraper/config.py):

- `PROFILES`: búsquedas que se envían a cada portal y expresiones regulares que deciden si un título encaja
  (con exclusiones y contexto obligatorio por perfil, p. ej. "integración" debe ir con software o datos).
- `HCM_RULES`: reglas del perfil HCM (rol de implantación/consultoría + contexto de RRHH + contexto de software).
  Solo entran ofertas publicadas por los fabricantes (Bizneo, Factorial, Endalia, Sage, Zoho y Lucca), no por consultoras ni partners,
  y se descarta cualquier oferta HCM que mencione SAP (SuccessFactors, S/4HANA, Employee Central).
- `LOCATIONS` / `REMOTE`: zonas aceptadas, su orden de preferencia, cómo se busca cada una en cada portal
  (p. ej. ciudades de Glassdoor para Andalucía) y cómo se detecta el teletrabajo.
- `EXCLUDE_TITLE_REGEX`: títulos que se descartan siempre. Cada perfil puede tener además su `exclude_title_regex`
  (IA aplicada descarta puestos comerciales, de marketing, preventa, reclutamiento y etiquetado o evaluación de datos).
- `*_MAX_ITEMS`, `POSTED_WITHIN_DAYS`, `MAX_AGE_DAYS`: volumen de cada búsqueda y antigüedad de las ofertas.

| Portal | Actor de Apify | Ejecuciones por pasada |
| :--- | :--- | :--- |
| Indeed | [`nice_dev/indeed-jobs-scraper`](https://apify.com/nice_dev/indeed-jobs-scraper) | 2 (zonas + remoto, todas las búsquedas en cada una) |
| InfoJobs | [`crawloop/infojobs-jobs-scraper`](https://apify.com/crawloop/infojobs-jobs-scraper) | 2 (zonas + remoto, todas las búsquedas en cada una) |
| Tecnoempleo | [`nomad-agent/tecnoempleo-scraper`](https://apify.com/nomad-agent/tecnoempleo-scraper) | 6 (zonas + remoto, en bloques de 20 búsquedas) |
| Glassdoor | [`kaix/glassdoor-jobs-scraper`](https://apify.com/kaix/glassdoor-jobs-scraper) | 70 (una por búsqueda y ciudad o remoto) |
| Michael Page | [`shahidirfan/Michaelpage-Jobs-Scraper`](https://apify.com/shahidirfan/Michaelpage-Jobs-Scraper) | 7 (una por búsqueda, toda España) |

Las búsquedas de cada perfil están en `PROFILES`: `indeed_keyword` (Indeed, troceada en búsquedas de menos de 200 caracteres),
`infojobs_keywords` (InfoJobs, 20 ofertas como mucho por búsqueda), `keywords` (Tecnoempleo), `portal_keywords` (Glassdoor) y `michaelpage_keywords` (Michael Page: solo términos
que su web reconoce; una búsqueda sin resultados cuenta como 0 ofertas). Los actores cobran sobre todo por oferta devuelta; para gastar menos,
baja los `*_MAX_ITEMS` o desactiva portales en `SOURCES_ENABLED`. Usa `--plan` para ver el detalle. Una pasada completa cuesta unos **1 $** (InfoJobs es el más caro: hasta 0,75 $)
y tarda 20–30 minutos. El plan gratuito de Apify admite 5 ejecuciones a la vez: el script lanza 4 y, si Apify
rechaza alguna por ese límite, espera y la reintenta.

## 🗂️ Estructura

```
index.html                 # página generada (la que se publica)
scraper/
  config.py                # perfiles, zonas y límites
  core.py                  # clasificación, ubicación y almacenamiento
  scrape_jobs.py           # descarga de Apify + filtrado
  scrape_vendors.py        # webs de empleo de los proveedores HCM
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
