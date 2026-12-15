# Analizador NLP de comentarios

Sistema para extraer, clasificar y reportar comentarios según su sentimiento.
Incluye un analizador en español, un scraper de comentarios públicos y dos
interfaces web servidas por la misma API.

## Funcionalidades

- **Análisis de sentimiento en español** con léxico de polaridad, reglas de
  negación e intensificadores. VADER (NLTK) se usa como respaldo.
- **CSV flexible**: detecta coma, punto y coma, tabulación o barra vertical.
  Acepta columnas `texto`, `comentario`, `comment`, `mensaje`, etc.
- **Integración con el scraper**: los comentarios extraídos se guardan en
  `datos/comentarios.csv` y se pueden analizar sin descargar ni volver a subir.
- **Reporte Word** con resumen, porcentajes, barras de distribución, puntajes
  y metadatos de cada comentario.
- **Interfaz renovada**: arrastrar y soltar, búsqueda, conteos, porcentajes,
  listas de positivos, neutros y negativos, y descarga directa del Word.
- **Scraper seguro**: solo páginas públicas, sin JavaScript, con límite de
  tamaño y bloqueo de direcciones privadas (SSRF).

## Estructura

```text
NLP/
├── backend/
│   ├── api.py              # API principal (FastAPI)
│   ├── sentimientos.py     # Motor de análisis de sentimiento
│   ├── procesar_csv.py     # Lectura y clasificación de CSV
│   ├── reporte.py          # Generación del reporte Word
│   └── scaper.py           # Scraper de comentarios web
├── datos/
│   ├── comentarios.csv     # Comentarios guardados / de ejemplo
│   └── pagina_comentarios.html
├── frontend/
│   └── index.html          # Interfaz del analizador
├── tests/
├── run.py
├── requirements.txt
└── requirements-dev.txt
```

## Instalación

Se recomienda usar un entorno virtual:

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

La primera vez que se usa VADER, NLTK descarga automáticamente su léxico. Si
no hay conexión, el analizador sigue funcionando con el léxico en español.

## Ejecución

```powershell
python run.py
```

También puedes iniciar el servidor directamente:

```powershell
python -m uvicorn backend.api:app --reload --port 8000
```

Direcciones:

| Página | URL |
| --- | --- |
| Analizador | http://127.0.0.1:8000/ |
| Extractor web | http://127.0.0.1:8000/extractor |
| Documentación de la API | http://127.0.0.1:8000/docs |
| Estado del servicio | http://127.0.0.1:8000/salud |

## Formato del CSV

El único requisito es una columna de texto. Los metadatos son opcionales:

```csv
texto,autor,fecha,url
"Me encanta la explicación",Ana,2026-03-01,https://ejemplo.com/articulo
"No me gustó el ejercicio",Luis,2026-03-02,https://ejemplo.com/articulo
"La clase empieza a las diez",,,
```

También se aceptan encabezados como `comentario`, `comment`, `mensaje`,
`opinion` o `resena`. Las columnas de autor, fecha y URL se detectan de forma
automática.

## API

| Método | Ruta | Descripción |
| --- | --- | --- |
| `POST` | `/analizar-csv` | Analiza un CSV subido con el campo `archivo`. |
| `POST` | `/descargar-word` | Genera el Word del CSV subido. |
| `POST` | `/analizar-guardados` | Analiza `datos/comentarios.csv`. |
| `POST` | `/descargar-word-guardados` | Genera el Word de los comentarios guardados. |
| `POST` | `/scrape` | Extrae comentarios de una URL pública. |
| `GET` | `/comentarios` | Lista los comentarios guardados. |
| `GET` | `/salud` | Estado del servicio y del scraper. |

La respuesta de análisis incluye `total`, listas `Positivo`, `Neutro` y
`Negativo`, un arreglo `detalles` con puntaje/confianza/pistas y un objeto
`resumen` con totales y porcentajes.

## Pruebas

```powershell
python -m pip install -r requirements-dev.txt
python -m pytest
```

Las pruebas cubren el motor de sentimiento, la lectura de CSV (incluido el
esquema del scraper), el reporte Word y los endpoints principales.

## Cómo funciona el análisis

1. El texto se normaliza (minúsculas y sin tildes) para compararlo con el
   léxico.
2. Se buscan palabras positivas y negativas. Las negaciones cercanas
   (`no`, `nunca`, `sin`, `nada`, etc.) invierten la polaridad; los
   intensificadores (`muy`, `demasiado`, `totalmente`, etc.) la aumentan y los
   atenuadores (`poco`, `apenas`, etc.) la reducen.
3. Los signos de puntuación y conectores como `pero` o `sin embargo` limitan
   el alcance de las reglas.
4. Si no hay pistas en el léxico se consulta VADER.
5. El puntaje final va de -1 a 1. Los umbrales de clasificación son
   `±0.12` y la confianza refleja la cantidad y fuerza de las señales.

Es una herramienta de apoyo: la ironía, el sarcasmo y el contexto largo pueden
requerir revisión humana.

## Scraper

El scraper solo lee comentarios que ya están en el HTML público. No inicia
sesión, no ejecuta JavaScript y no intenta resolver CAPTCHA. Por seguridad
bloquea direcciones privadas, locales y redirecciones hacia ellas.

Para ejecutarlo de forma independiente desde `backend`:

```powershell
python -m uvicorn scaper:app --reload --port 8001
```
