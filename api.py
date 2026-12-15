"""API principal del analizador NLP.

Ejecutar desde la carpeta ``NLP``::

    python run.py
    # o bien
    python -m uvicorn backend.api:app --reload --port 8000
"""
from __future__ import annotations

import csv
import os
from io import BytesIO, StringIO
from pathlib import Path

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, Response

from backend.procesar_csv import clasificar_csv
from backend.reporte import crear_reporte
from backend.sentimientos import cargar_analizador

PROYECTO = Path(__file__).resolve().parent.parent
DATOS_BUNDLE = PROYECTO / "datos"
DATOS = Path(os.environ.get("DATA_DIR", str(DATOS_BUNDLE)))
RUTA_GUARDADOS = DATOS / "comentarios.csv"
RUTA_GUARDADOS_BUNDLE = DATOS_BUNDLE / "comentarios.csv"
MAX_BYTES = 5 * 1024 * 1024

app = FastAPI(
    title="Analizador NLP",
    description="Análisis de sentimiento de comentarios en español",
    version="2.0.0",
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

try:
    from backend import scaper
except ImportError as error:  # pragma: no cover - depende de la instalación
    scaper = None
    ERROR_SCRAPER = str(error)
else:
    ERROR_SCRAPER = ""
    app.include_router(scaper.router)


def _decodificar(contenido: bytes) -> str:
    for codificacion in ("utf-8-sig", "utf-8", "cp1252", "latin-1"):
        try:
            return contenido.decode(codificacion)
        except UnicodeDecodeError:
            continue
    raise HTTPException(400, "No se pudo leer el archivo. Guárdalo en UTF-8.")


async def leer_subida(archivo: UploadFile) -> str:
    trozos = []
    total = 0
    while True:
        trozo = await archivo.read(1024 * 1024)
        if not trozo:
            break
        total += len(trozo)
        if total > MAX_BYTES:
            raise HTTPException(
                413, "El archivo supera el tamaño máximo permitido (5 MB)."
            )
        trozos.append(trozo)

    contenido = b"".join(trozos)
    if not contenido:
        raise HTTPException(400, "El archivo está vacío.")
    return _decodificar(contenido)


def _clasificar(contenido: str) -> dict:
    try:
        return clasificar_csv(StringIO(contenido, newline=""), cargar_analizador())
    except ValueError as error:
        raise HTTPException(400, str(error)) from error


def _ruta_guardados_lectura() -> Path:
    """Usa el CSV persistente (DATA_DIR) si existe; si no, el incluido en el proyecto."""
    if RUTA_GUARDADOS.exists() and RUTA_GUARDADOS.stat().st_size > 0:
        return RUTA_GUARDADOS
    if RUTA_GUARDADOS_BUNDLE.exists() and RUTA_GUARDADOS_BUNDLE.stat().st_size > 0:
        return RUTA_GUARDADOS_BUNDLE
    raise HTTPException(
        404,
        "No hay comentarios guardados. Extrae comentarios con el "
        "scraper o sube un CSV.",
    )


def _leer_guardados() -> str:
    return _decodificar(_ruta_guardados_lectura().read_bytes())


def _respuesta_word(resultados: dict) -> Response:
    salida = BytesIO()
    crear_reporte(resultados).save(salida)
    return Response(
        content=salida.getvalue(),
        media_type=(
            "application/vnd.openxmlformats-officedocument"
            ".wordprocessingml.document"
        ),
        headers={
            "Content-Disposition": 'attachment; filename="Reporte_Comentarios.docx"'
        },
    )


@app.get("/")
def inicio():
    return FileResponse(PROYECTO / "frontend" / "index.html")


@app.get("/extractor")
def extractor():
    pagina = DATOS_BUNDLE / "pagina_comentarios.html"
    if not pagina.exists():
        raise HTTPException(404, "La página del extractor no está disponible.")
    return FileResponse(pagina)


@app.get("/salud")
def salud():
    try:
        total = sum(1 for _ in csv.DictReader(StringIO(_leer_guardados())))
    except HTTPException:
        total = 0
    return {
        "estado": "ok",
        "version": app.version,
        "scraper": scaper is not None,
        "error_scraper": ERROR_SCRAPER,
        "comentarios_guardados": total,
    }


@app.get("/health", include_in_schema=False)
def health():
    return salud()


@app.post("/analizar-csv")
async def analizar_csv(archivo: UploadFile = File(...)):
    return _clasificar(await leer_subida(archivo))


@app.post("/descargar-word")
async def descargar_word(archivo: UploadFile = File(...)):
    resultados = _clasificar(await leer_subida(archivo))
    return _respuesta_word(resultados)


@app.post("/analizar-guardados")
def analizar_guardados():
    return _clasificar(_leer_guardados())


@app.post("/descargar-word-guardados")
def descargar_word_guardados():
    resultados = _clasificar(_leer_guardados())
    return _respuesta_word(resultados)
