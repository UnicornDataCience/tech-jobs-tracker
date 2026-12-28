"""Configuración de la búsqueda: perfiles, ubicaciones y límites de Apify.

Todo lo que define *qué* buscamos vive aquí. Para ajustar la búsqueda
(añadir una palabra clave, cambiar la prioridad de una ciudad, gastar más o
menos créditos de Apify) basta con tocar este archivo.

Las expresiones regulares se aplican sobre texto en minúsculas y SIN tildes
(ver ``core.normalize``), así que escríbelas sin acentos: "implantacion",
no "implantación".
"""

# ---------------------------------------------------------------------------
# Perfiles objetivo
# ---------------------------------------------------------------------------
# El orden de CLASSIFY_ORDER importa: una oferta se asigna al PRIMER perfil
# cuyo filtro encaje. Va de lo más específico a lo más genérico, de modo que
# un "Data Engineer GenAI" cae en IA aplicada y no en Data Engineer.

PROFILES = {
    "integracion": {
        "label": "Integración de datos",
        "description": "Integration consultant, integraciones de datos, iPaaS, ETL",
        # Sintaxis de búsqueda avanzada de Indeed: title:(...) busca solo en el título.
        "indeed_keyword": (
            'title:("integration consultant" or "consultor de integracion" or '
            '"consultor de integraciones" or "consultora de integraciones" or '
            '"integration engineer" or "integration specialist" or "integration developer" or '
            '"integracion de datos" or "integración de datos" or "data integration" or '
            '"integraciones" or mulesoft or boomi)'
        ),
        # Tecnoempleo: la oferta encaja si su título o descripción
        # contiene todas las palabras de alguna de estas búsquedas.
        "keywords": ["integration consultant", "integration engineer", "integraciones", "integración de datos", "data integration", "mulesoft", "boomi"],
        # InfoJobs: hasta 20 ofertas por búsqueda, ordenadas por relevancia.
        "infojobs_keywords": ["integración de datos", "ingeniero integraciones", "desarrollador ETL"],
        # Glassdoor: una ejecución por búsqueda y zona.
        "portal_keywords": ["consultor integraciones", "integration consultant"],
        # Michael Page: solo búsquedas que su web reconoce (una sin resultados da error).
        "michaelpage_keywords": ["integraciones", "integration"],
        # Título que identifica el perfil.
        "title_regex": (
            r"integra(cion|ciones|tion|tions|dor|dora)\b|\betl\b|\bipaas\b|"
            r"mulesoft|boomi|tibco|middleware|\bsap (pi|po|cpi)\b|\besb\b"
        ),
        # "Integración" también aparece en puestos que no nos interesan
        # (integración social, integración de hardware...).
        "exclude_title_regex": (
            r"social|laboral|educa|sanitari|vuelo|\brf\b|radiofrecuencia|electr|hardware|"
            r"prototipo|mecanic|avionic|satelit|ensayos|\batm\b|antena|radar|vehicul|"
            r"automocion|montaje|obra"
        ),
        # Y exigimos contexto de software o datos en el título o la descripción.
        "context_regex": (
            r"\b(datos|data|apis?|rest|software|aplicaciones|applications|edi|salesforce|sap|"
            r"erp|crm|cloud|saas|ipaas|mulesoft|boomi|middleware|etl|sql|python|java|azure|aws|"
            r"sistemas de informacion|consultor|consultant)\b"
        ),
    },
    "data-engineer": {
        "label": "Data Engineer",
        "description": "Data engineer, ingeniero/a de datos, analytics engineer",
        "indeed_keyword": (
            'title:("data engineer" or "ingeniero de datos" or "ingeniera de datos" or '
            '"ingeniero/a de datos" or "analytics engineer" or "big data engineer")'
        ),
        # Tecnoempleo: la oferta encaja si su título o descripción
        # contiene todas las palabras de alguna de estas búsquedas.
        "keywords": ["data engineer", "ingeniero de datos", "ingeniera de datos", "analytics engineer"],
        # InfoJobs: hasta 20 ofertas por búsqueda, ordenadas por relevancia.
        "infojobs_keywords": ["data engineer", "ingeniero de datos"],
        # Glassdoor: una ejecución por búsqueda y zona.
        "portal_keywords": ["data engineer", "ingeniero de datos"],
        # Michael Page: solo búsquedas que su web reconoce (una sin resultados da error).
        "michaelpage_keywords": ["data engineer"],
        "title_regex": (
            r"data engineer|ingenier[oa]s? de datos|analytics engineer|"
            r"big data (engineer|developer|architect)|ingenier[oa]s? big data|"
            r"desarrollador[a]? big data|databricks|data platform|data architect|arquitect[oa] de datos|"
            r"desarrollador[a]? de datos|data developer"
        ),
    },
    "hcm": {
        "label": "Implantación HCM / HRIS",
        "description": "Implantación HCM/HRIS, HR Tech (Bizneo, Endalia, Sage, Zoho, Lucca, Factorial)",
        "indeed_keyword": (
            'title:(HCM or HRIS or HRMS or "HR Tech" or "implementation consultant" or '
            '"consultor de implantacion" or "consultor de implantación" or '
            '"consultor/a de implantación" or "consultor implantación" or '
            '"consultor funcional RRHH" or "HR systems" or "nóminas" or payroll)'
        ),
        # Tecnoempleo: la oferta encaja si su título o descripción
        # contiene todas las palabras de alguna de estas búsquedas.
        "keywords": ["HCM", "HRIS", "Bizneo", "Endalia", "Factorial", "Lucca", "Zoho People", "Sage nóminas", "implantación nóminas"],
        # InfoJobs: hasta 20 ofertas por búsqueda, ordenadas por relevancia.
        "infojobs_keywords": ["Bizneo", "Endalia", "Sage nóminas"],
        # Glassdoor: una ejecución por búsqueda y zona.
        "portal_keywords": ["consultor implantación RRHH", "HRIS"],
        # Michael Page: solo búsquedas que su web reconoce (una sin resultados da error).
        "michaelpage_keywords": ["nominas", "payroll"],
        # Para HCM no basta con el título: ver HCM_RULES más abajo.
        "title_regex": None,
    },
    "ia-aplicada": {
        "label": "IA aplicada",
        "description": "AI Engineer, GenAI / LLM engineer, ingeniero/a de datos GenAI",
        "indeed_keyword": (
            'title:("AI engineer" or "ingeniero de IA" or "ingeniera de IA" or "ingeniero/a de IA" or '
            '"GenAI" or "generative AI" or "IA generativa" or "LLM" or "applied AI" or '
            '"IA aplicada" or "AI developer" or "machine learning engineer" or "ML engineer")'
        ),
        # Tecnoempleo: la oferta encaja si su título o descripción
        # contiene todas las palabras de alguna de estas búsquedas.
        "keywords": ["AI engineer", "GenAI", "LLM", "IA generativa", "machine learning engineer", "ingeniero IA"],
        # InfoJobs: hasta 20 ofertas por búsqueda, ordenadas por relevancia.
        "infojobs_keywords": ["ingeniero IA", "AI engineer", "LLM", "machine learning engineer"],
        # Glassdoor: una ejecución por búsqueda y zona.
        "portal_keywords": ["AI engineer", "GenAI"],
        # Michael Page: solo búsquedas que su web reconoce (una sin resultados da error).
        "michaelpage_keywords": ["ai engineer", "inteligencia artificial"],
        "title_regex": (
            r"\b(ai|ia|genai|gen ai|llms?|nlp|rag|agentic|mlops)\b|"
            r"inteligencia artificial|artificial intelligence|"
            r"generative|generativa|machine learning|\bml engineer"
        ),
        # Puestos comerciales, de marketing o de etiquetado de datos que solo
        # mencionan la IA (p. ej. "Business Development Representative – GenAI Ads").
        "exclude_title_regex": (
            r"\b(sales|ventas?|comercial|business develop\w*|bdr|sdr|"
            r"account (executive|manager|director)|key account|representative|marketing|growth|"
            r"seo|sem|ads|advertising|publicidad|copywriter|content|community manager|social media|"
            r"customer success|preventas?|pre-?sales|partner(ship)? (manager|development)|channel|"
            r"desarrollo de negocio|captacion|telemarketing|recruit\w*|annotat\w*|labell?ing|"
            r"evaluator|rater|ai trainer|data trainer)\b"
        ),
    },
    "behavioral": {
        "label": "Behavioral",
        "description": "Behavioral economics / science / design, economía del comportamiento",
        "indeed_keyword": (
            'title:(behavioral or behavioural or "economía del comportamiento" or '
            '"economia del comportamiento" or "ciencias del comportamiento" or '
            '"behavioral economics" or "behavioral science" or "behavioral design" or '
            '"behavioural insights" or "nudge" or conductual or "consultor de comportamiento" or '
            '"consultora de comportamiento" or "consultor/a de comportamiento")'
        ),
        # Tecnoempleo: la oferta encaja si su título o descripción
        # contiene todas las palabras de alguna de estas búsquedas.
        "keywords": ["behavioral", "behavioural", "economía del comportamiento", "ciencias del comportamiento",
                     "conductual", "consultor comportamiento"],
        # InfoJobs: hasta 20 ofertas por búsqueda, ordenadas por relevancia.
        "infojobs_keywords": ["behavioral", "conductual", "ciencias del comportamiento", "consultor comportamiento"],
        # Glassdoor: una ejecución por búsqueda y zona.
        "portal_keywords": ["behavioral", "conductual"],
        # Michael Page: solo búsquedas que su web reconoce (una sin resultados da error).
        "michaelpage_keywords": [],
        "title_regex": (
            r"behaviou?r(al)?|economia (del )?comportamiento|ciencias? (del )?comportamiento|"
            r"comportamental|nudge|"
            # Behavioral Consultant / Designer / Analyst, científico/a o economista
            # conductual, consultor/a de comportamiento.
            r"\bconductual(es)?\b|consultor[a]? (de(l)? )?comportamiento"
        ),
        # Evita terapia conductual (ABA), salud mental y seguridad informática.
        "exclude_title_regex": (
            r"\baba\b|therap|terapeut|health|salud|clinic|autis|bcba|rbt|tecnic[oa] de conducta|"
            r"psicolog[oa] clinic|threat|malware|fraud|antifraude|"
            r"analisis conductual aplicado|educador|integrador social|monitor"
        ),
    },
    "ux-research": {
        "label": "UX Research / UX Design",
        "description": "UX researcher, user research, investigación de usuarios, UX designer",
        "indeed_keyword": (
            'title:("UX research" or "UX researcher" or "user research" or "user researcher" or '
            '"investigador UX" or "investigadora UX" or "investigación de usuarios" or '
            '"design researcher" or "research ops" or "usabilidad" or "usability" or '
            '"UX designer" or "UX/UI designer" or "UI/UX designer" or "UX UI designer" or '
            '"diseñador UX" or "diseñadora UX" or "diseñador/a UX" or "UX design")'
        ),
        # Tecnoempleo: la oferta encaja si su título o descripción
        # contiene todas las palabras de alguna de estas búsquedas.
        "keywords": ["UX researcher", "UX research", "user research", "investigador UX",
                     "UX designer", "UX/UI designer", "diseñador UX"],
        # InfoJobs: hasta 20 ofertas por búsqueda, ordenadas por relevancia.
        "infojobs_keywords": ["UX researcher", "UX designer"],
        # Glassdoor: una ejecución por búsqueda y zona.
        "portal_keywords": ["UX researcher", "UX designer"],
        # Michael Page: solo búsquedas que su web reconoce (una sin resultados da error).
        "michaelpage_keywords": [],
        "title_regex": (
            r"ux research|ux researcher|user research|investigador[a]? (de )?(ux|usuarios?)|"
            r"investigacion (de )?usuarios?|design research|research ops|researchops|"
            r"usabilidad|usability|\bux\b.*\bresearch|research.*\bux\b|"
            # UX Design: el título debe nombrar UX (no basta "UI" o "diseñador gráfico").
            r"\bux\b.*\b(design|designer|disenador[a]?|diseno)\b|"
            r"\b(design|designer|disenador[a]?|diseno)\b.*\bux\b|user experience design"
        ),
    },
    "responsible-ai": {
        "label": "Responsible / Human-Centered AI",
        "description": "Human-centered AI, responsible AI, AI ethics, gobernanza de la IA",
        "indeed_keyword": (
            'title:("responsible AI" or "IA responsable" or "AI ethics" or "ética de la IA" or '
            '"ética IA" or "ethical AI" or "human-centered AI" or "human centered AI" or '
            '"human-centred AI" or "AI governance" or "gobernanza IA" or "gobernanza de la IA" or '
            '"trustworthy AI" or "AI safety" or "AI policy" or "AI Act" or "AI risk")'
        ),
        # Tecnoempleo: la oferta encaja si su título o descripción
        # contiene todas las palabras de alguna de estas búsquedas.
        "keywords": ["AI governance", "AI ethics", "responsible AI", "gobernanza IA", "AI Act"],
        # InfoJobs: hasta 20 ofertas por búsqueda, ordenadas por relevancia.
        "infojobs_keywords": ["AI governance", "gobernanza IA"],
        # Glassdoor: una ejecución por búsqueda y zona.
        "portal_keywords": ["AI governance", "responsible AI"],
        # Michael Page: solo búsquedas que su web reconoce (una sin resultados da error).
        "michaelpage_keywords": ["inteligencia artificial"],
        "title_regex": (
            r"responsible (ai|ia)|(ia|ai) responsable|(ai|ia) ethic|ethic(s|al)? (ai|ia)|"
            r"etica (de la |en )?(ia|ai|inteligencia artificial)|"
            r"human[- ]?cent(er|r)ed (ai|ia)|"
            r"(ai|ia) (governance|gobernanza)|gobernanza (de la |de )?(ia|ai|inteligencia artificial)|"
            r"trustworthy (ai|ia)|ia (confiable|fiable)|(ai|ia) (safety|policy|risk|act|compliance|assurance|audit)|"
            r"algorithmic (fairness|audit|accountability)|auditoria algoritmica|fairness"
        ),
    },
}

# Primero los perfiles más específicos: "AI Ethics" debe caer en
# Responsible AI y no en IA aplicada; "UX Research for AI" en UX Research.
CLASSIFY_ORDER = ["hcm", "responsible-ai", "ux-research", "behavioral",
                  "ia-aplicada", "integracion", "data-engineer"]

# Reglas del perfil HCM. Una oferta es HCM si:
#   1. el título describe un rol de implantación/consultoría, y
#   2. hay contexto de RRHH: en el título (HCM, nóminas, un software de RRHH...)
#      o, si solo se menciona un proveedor, en la descripción; y
#   3. hay contexto de SOFTWARE (implantación, ERP, plataforma, un proveedor...).
#      Así se descartan asesorías laborales o de nómina sin componente de
#      software, y "Consultor Sage 200" de contabilidad sin RRHH.
HCM_RULES = {
    "role_regex": (
        r"implant|implement|consultor|consultant|onboarding|customer success|"
        r"funcional|functional|solution|deployment|despliegue|"
        r"project manager|jefe de proyecto|product specialist"
    ),
    "hr_regex": (
        r"\b(hcm|hris|hrms|hr tech|hrtech|hr systems?|rrhh|recursos humanos|"
        r"human resources|nominas?|payroll|people (tech|systems|analytics)|hr)\b"
    ),
    # Los proveedores que te interesan.
    "vendor_regex": r"\b(bizneo|endalia|sage|zoho|lucca|factorial)\b",
    # Solo ofertas de los propios fabricantes: la empresa que publica debe ser
    # uno de ellos (no consultoras ni partners que los implantan).
    "company_regex": r"\b(bizneo|endalia|sage|zoho|lucca|factorial)\b",
    # Fabricantes que solo hacen software de RRHH: una oferta suya ya tiene
    # contexto de RRHH aunque la descripción no lo diga (Sage y Zoho no).
    "hr_only_company_regex": r"\b(bizneo|endalia|lucca|factorial)\b",
    # SAP no interesa: una oferta HCM que lo menciona se descarta del todo.
    "exclude_regex": r"\bsap\b|successfactors|s/?4 ?hana|employee central",
    # Otros software de RRHH habituales: cuentan como contexto de RRHH y de software.
    "hr_software_regex": (
        r"successfactors|workday|peoplenet|meta4|a3nom|a3innuva|a3equipo|\bekon\b|personio|"
        r"kenjo|sesame hr|cezanne|talentia|oracle hcm|sap hcm|employee central|\bukg\b|\badp\b|cegid"
    ),
    "software_regex": (
        r"implant|implement|software|saas|\berp\b|hcm|hris|hrms|plataforma|platform|"
        r"herramienta|aplicacion|cloud"
    ),
}

# Títulos que nunca nos interesan, aunque encajen con algún perfil.
EXCLUDE_TITLE_REGEX = (
    r"\b(dependient[ae]|camarer[oa]|mozo|almacen|reponedor[a]?|cajer[oa]|"
    r"limpieza|repartidor[a]?|conductor[a]?|teleoperador[a]?|vendedor[a]?|"
    r"comercial de calle|electricista|fontaner[oa]|mecanic[oa]|soldador[a]?|"
    r"enfermer[oa]|auxiliar administrativ[oa]|"
    r"recruiter|reclutador[a]?|tecnic[oa] de seleccion|talent acquisition|headhunter|"
    r"docente|profesor[a]?|formador[a]?|teacher|trainer|instructor[a]?|tutor[a]?)\b"
)

# ---------------------------------------------------------------------------
# Ubicaciones (en orden de preferencia)
# ---------------------------------------------------------------------------
# Solo se conservan ofertas en estas zonas o en remoto desde España. El orden
# de la lista es el orden en que aparecen en la web.

LOCATIONS = [
    {
        "key": "madrid",
        "label": "Madrid",
        "indeed_location": "Madrid",
        "inventory_locations": ["Madrid"],            # InfoJobs y Tecnoempleo (provincias)
        "glassdoor_locations": ["Madrid, Spain"],
        "regex": (
            r"madrid|alcobendas|las rozas|pozuelo|tres cantos|getafe|leganes|"
            r"alcala de henares|boadilla|majadahonda|san sebastian de los reyes|"
            r"mostoles|fuenlabrada|torrejon|rivas|alcorcon|coslada|san fernando de henares"
        ),
    },
    {
        "key": "barcelona",
        "label": "Barcelona",
        "indeed_location": "Barcelona",
        "inventory_locations": ["Barcelona"],
        "glassdoor_locations": ["Barcelona, Spain"],
        "regex": (
            r"barcelona|hospitalet|sant cugat|badalona|terrassa|sabadell|cornella|"
            r"el prat|castelldefels|mataro|granollers|esplugues|sant joan despi|viladecans"
        ),
    },
    {
        "key": "andalucia",
        "label": "Andalucía",
        "indeed_location": "Andalucía",
        "inventory_locations": ["Andalucía", "Sevilla", "Málaga", "Granada", "Córdoba",
                                "Cádiz", "Almería", "Huelva", "Jaén"],
        # Glassdoor no busca por comunidad: una ejecución por ciudad.
        "glassdoor_locations": ["Sevilla, Spain", "Málaga, Spain"],
        "regex": (
            r"andalucia|sevilla|malaga|granada|cordoba|cadiz|almeria|huelva|jaen|"
            r"jerez|marbella|algeciras|dos hermanas|estepona|benalmadena|fuengirola|"
            r"torremolinos|motril|linares|puerto de santa maria|campanillas|mairena"
        ),
    },
]

# Búsqueda adicional de ofertas en remoto (cualquier punto de España).
REMOTE = {
    "key": "remoto",
    "label": "Remoto",
    # Se busca en la ubicación y el título de la oferta.
    "regex": r"remot[oa]|remote|teletrabajo|desde casa|work from home|wfh",
    # En la descripción solo cuenta si es claramente 100 % remoto
    # (evita que "2 días de teletrabajo" marque la oferta como remota).
    "description_regex": (
        r"100\s?% (en )?remot|full[ -]?remote|fully remote|totalmente remot|"
        r"teletrabajo (al )?100|trabajo en remoto|puesto en remoto|remote first|remote-first"
    ),
    # Si el título o la ubicación indican teletrabajo parcial, NO es remoto
    # (salvo que también digan 100 % remoto).
    "hybrid_regex": (
        r"hibrid|hybrid|teletrabajo (parcial|\d{1,2}\s?%)|\d{1,2}\s?% (de )?teletrabajo|"
        r"\d dias? (de )?(teletrabajo|remoto)"
    ),
}

# ---------------------------------------------------------------------------
# Apify
# ---------------------------------------------------------------------------
# Un actor por portal. Por cada pasada:
#   - Indeed: 2 ejecuciones (zonas preferidas + remoto); cada una lanza todas
#     las búsquedas de indeed_keyword en cada zona.
#   - InfoJobs: 2 ejecuciones (zonas + remoto) con todas las búsquedas de
#     infojobs_keywords; 20 ofertas como mucho por búsqueda.
#   - Tecnoempleo: 2 ejecuciones (zonas + remoto) por cada bloque de 20 búsquedas.
#   - Glassdoor: una ejecución por búsqueda de portal_keywords y zona.
#   - Michael Page: una ejecución por búsqueda de michaelpage_keywords (toda
#     España; la zona se filtra después).
# Todos cobran por oferta devuelta (≈0,00003–0,001 $) más un arranque
# (0,01 $ en Indeed e InfoJobs, casi nada en el resto). InfoJobs es el más caro:
# 0,0025 $ por oferta. Usa --plan para ver el detalle.

APIFY_ACTORS = {
    "indeed": "nice_dev~indeed-jobs-scraper",
    "infojobs": "crawloop~infojobs-jobs-scraper",
    "tecnoempleo": "nomad-agent~tecnoempleo-scraper",
    "glassdoor": "kaix~glassdoor-jobs-scraper",
    "michaelpage": "shahidirfan~Michaelpage-Jobs-Scraper",
}

SOURCES_ENABLED = {
    "indeed": True,
    "infojobs": True,
    "tecnoempleo": True,
    "glassdoor": True,
    "michaelpage": True,
}

INDEED_MAX_ITEMS_PER_SEARCH = 15   # por búsqueda y zona
INFOJOBS_MAX_ITEMS = 150           # por ejecución (0,0025 $ por oferta)
# El límite se consume búsqueda a búsqueda: primero los perfiles con pocas
# ofertas, para que los más comunes no agoten el cupo.
INFOJOBS_PROFILE_ORDER = ["behavioral", "hcm", "responsible-ai", "ux-research",
                          "integracion", "ia-aplicada", "data-engineer"]
TECNOEMPLEO_MAX_ITEMS = 50         # por ejecución
GLASSDOOR_MAX_ITEMS = 15           # por búsqueda y zona
MICHAELPAGE_MAX_ITEMS = 20         # por búsqueda

# Indeed recuerda qué ofertas entregó en pasadas anteriores: solo devuelve las
# nuevas y avisa de las que se han cerrado desde entonces (que se eliminan del
# listado). Las que siguen abiertas se mantienen sin volver a cobrarlas.
INDEED_TRACK_CLOSED = True

# Antigüedad máxima de las ofertas al buscarlas. Las ofertas con fecha más
# antigua se descartan.
POSTED_WITHIN_DAYS = 14

MAX_PARALLEL_RUNS = 4        # ejecuciones simultáneas (el plan gratuito de Apify admite 5)
RUN_TIMEOUT_SECONDS = 900    # tiempo máximo de espera por ejecución

# ---------------------------------------------------------------------------
# Datos guardados
# ---------------------------------------------------------------------------
# Las ofertas se acumulan entre ejecuciones en scraper/data/jobs.json.
# Una oferta que no vuelve a aparecer en MAX_AGE_DAYS días se descarta.
MAX_AGE_DAYS = 21
# Ofertas que Indeed sigue dando por abiertas: se retiran igualmente al cumplir
# estos días desde su publicación.
MAX_LISTING_DAYS = 60

# Registro de seguimiento (scraper/data/seguimiento.json): guarda cada oferta
# que ha pasado por el listado y su estado. Una oferta caducada o retirada no
# vuelve a entrar aunque un portal la siga devolviendo.
TRACKING_FILE_NAME = "seguimiento.json"
