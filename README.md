# 🛰️ Tech Jobs Tracker · España

Un agregador y monitor minimalista de ofertas de empleo tecnológico en España (con foco en **Inteligencia Artificial, Machine Learning, Ciencia de Datos y Desarrollo Python**), extraídas mediante pipelines automatizados de scraping con **Apify** sobre portales como **Indeed**, **Tecnoempleo** e **InfoJobs**.

Diseñado bajo una estética oscura pura (*pure black*), ultra minimalista, responsiva y con tipografías **Geist** y **Geist Mono** de Vercel.

---

## ⚡ Portales y Vistas Disponibles

| Vista | Descripción | Archivo |
| :--- | :--- | :--- |
| **Tech & IA Junior** | Ofertas para perfiles Junior (0–3 años de experiencia) en IA, Data Science y Automatización. | [`index.html`](index.html) / [`ofertas-tech-ia-junior.html`](ofertas-tech-ia-junior.html) |
| **Tech & IA Mid/Senior** | Roles especializados en LLMs, RAG, agentes autónomos y arquitecturas de datos en la nube (36k–78k €). | [`ofertas-tech-ia.html`](ofertas-tech-ia.html) |
| **Campañas Retail / Vendedor** | Selección de ofertas temporales para Black Friday, Navidad y refuerzo de fin de semana en Madrid. | [`ofertas-vendedor.html`](ofertas-vendedor.html) |

---

## 🛠️ Stack Tecnológico

- **Frontend:** HTML5 semántico, CSS3 Vanilla (Custom Properties, Grid & Flexbox) y JavaScript nativo para filtrado dinámico en cliente.
- **Tipografía:** [Geist](https://vercel.com/font) (Sans) y [Geist Mono](https://vercel.com/font) vía Google Fonts.
- **Extracción de datos:** Actores de Apify (`kaix/indeed-scraper`, `nomad-agent/tecnoempleo-scraper` e `igolaizola/infojobs-scraper`).
- **Seguridad:** 100% estático. No contiene claves de API, tokens ni credenciales embebidas; no genera consumo de API al ser visitado.

---

## 🚀 Despliegue en GitHub Pages

Este repositorio está preparado para ser servido como sitio web estático gratuito mediante **GitHub Pages**:

1. Ve a **Settings** > **Pages** en tu repositorio de GitHub.
2. En **Build and deployment** > **Branch**, selecciona `main` y `/ (root)`.
3. Haz clic en **Save**. Tu sitio estará disponible en:
   ```
   https://<tu-usuario>.github.io/<nombre-repositorio>/
   ```

---

## 📄 Licencia

MIT License © 2026 UnicornDataCience
