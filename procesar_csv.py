"""Lectura y clasificación de archivos CSV de comentarios.

El lector es tolerante con archivos exportados desde Excel, Google Sheets o
el scraper del proyecto:

* Detecta el separador (coma, punto y coma, tabulación o barra vertical).
* Acepta la columna de texto con nombres como ``texto``, ``comentario`` o
  ``comment``.
* Aprovecha columnas opcionales de autor, fecha y URL.
* Devuelve un resumen con totales y porcentajes listo para la interfaz.
"""
from __future__ import annotations

import csv
import io
import re
import unicodedata
from pathlib import Path
from typing import Any, Iterable, Optional

from backend.sentimientos import analizar_detallado

COLUMNAS_TEXTO = (
    "texto", "comentario", "comentarios", "comment", "comments", "mensaje",
    "mensajes", "resena", "resenas", "opinion", "opiniones", "review",
    "reviews", "contenido",
)
COLUMNAS_AUTOR = (
    "autor", "author", "usuario", "user", "nombre", "name", "nickname",
)
COLUMNAS_FECHA = (
    "fecha", "date", "created_at", "fecha_publicacion", "publicado",
)
COLUMNAS_URL = (
    "url", "enlace", "link", "source", "fuente", "origen",
)

SENTIMIENTOS = ("Positivo", "Neutro", "Negativo")
MAX_FILAS = 50_000
MAX_CARACTERES_TEXTO = 10_000


def normalizar_cabecera(cabecera: Any) -> str:
    """Convierte ``"Comentario (texto)"`` en ``"comentario_texto"``."""
    texto = unicodedata.normalize("NFD", str(cabecera or "").strip().casefold())
    texto = "".join(
        caracter for caracter in texto if unicodedata.category(caracter) != "Mn"
    )
    return re.sub(r"[^a-z0-9]+", "_", texto).strip("_")


def _elegir_columna(
    mapa: dict[str, str], candidatas: Iterable[str]
) -> Optional[str]:
    for candidata in candidatas:
        if candidata in mapa:
            return mapa[candidata]
    return None


def detectar_delimitador(muestra: str) -> str:
    """Detecta el separador del CSV a partir de la cabecera.

    Mirar primero la cabecera evita confundir las comas que aparecen dentro
    de los comentarios con el separador real del archivo.
    """
    if not muestra.strip():
        return ","

    primera_linea = muestra.splitlines()[0]
    candidatos = {
        separador: primera_linea.count(separador) for separador in ",;\t|"
    }
    presentes = [separador for separador, veces in candidatos.items() if veces]
    if presentes:
        return max(presentes, key=lambda separador: candidatos[separador])

    try:
        return csv.Sniffer().sniff(muestra, delimiters=",;\t|").delimiter
    except csv.Error:
        return ","


def _leer_contenido(archivo: Any) -> str:
    if hasattr(archivo, "read"):
        contenido = archivo.read()
        if isinstance(contenido, bytes):
            for codificacion in ("utf-8-sig", "utf-8", "cp1252", "latin-1"):
                try:
                    return contenido.decode(codificacion)
                except UnicodeDecodeError:
                    continue
            return contenido.decode("utf-8", errors="replace")
        return str(contenido)
    return Path(archivo).read_text(encoding="utf-8-sig")


def _texto_fila(fila: dict[str, Any], columna: Optional[str]) -> str:
    return (fila.get(columna) or "").strip() if columna else ""


def clasificar_csv(archivo: Any, analizador=None) -> dict:
    """Clasifica todos los comentarios del CSV y devuelve un resumen.

    ``archivo`` puede ser un objeto con ``read()`` (por ejemplo ``StringIO``)
    o una ruta. El resultado conserva las claves ``Positivo``, ``Negativo`` y
    ``Neutro`` con listas de textos para mantener la compatibilidad con la
    versión anterior de la API.
    """
    contenido = _leer_contenido(archivo)
    if not contenido.strip():
        raise ValueError("El archivo CSV está vacío.")

    muestra = contenido[:8192]
    delimitador = detectar_delimitador(muestra)
    lector = csv.DictReader(io.StringIO(contenido, newline=""), delimiter=delimitador)
    cabeceras = lector.fieldnames or []

    if not cabeceras:
        raise ValueError("El CSV no tiene una fila de encabezados.")

    mapa = {normalizar_cabecera(cabecera): cabecera for cabecera in cabeceras}
    columna_texto = _elegir_columna(mapa, COLUMNAS_TEXTO)
    if not columna_texto:
        raise ValueError(
            "El CSV debe tener una columna de texto: "
            "texto, comentario, comment, mensaje u opinión."
        )

    columna_autor = _elegir_columna(mapa, COLUMNAS_AUTOR)
    columna_fecha = _elegir_columna(mapa, COLUMNAS_FECHA)
    columna_url = _elegir_columna(mapa, COLUMNAS_URL)

    resultados: dict[str, list[str]] = {sentimiento: [] for sentimiento in SENTIMIENTOS}
    detalles: list[dict] = []

    for numero, fila in enumerate(lector, start=2):
        if numero - 1 > MAX_FILAS:
            raise ValueError(f"El CSV supera el máximo de {MAX_FILAS} filas.")

        texto = _texto_fila(fila, columna_texto)
        if not texto:
            continue

        analisis = analizar_detallado(texto[:MAX_CARACTERES_TEXTO], analizador)
        sentimiento = analisis["sentimiento"]
        resultados[sentimiento].append(texto)

        detalles.append(
            {
                "fila": numero,
                "texto": texto,
                "sentimiento": sentimiento,
                "puntaje": analisis["puntaje"],
                "confianza": analisis["confianza"],
                "positivas": analisis["positivas"],
                "negativas": analisis["negativas"],
                "metodo": analisis["metodo"],
                "autor": _texto_fila(fila, columna_autor),
                "fecha": _texto_fila(fila, columna_fecha),
                "url": _texto_fila(fila, columna_url),
            }
        )

    total = len(detalles)
    resumen = {}
    for sentimiento in SENTIMIENTOS:
        cantidad = len(resultados[sentimiento])
        resumen[sentimiento] = {
            "total": cantidad,
            "porcentaje": round((cantidad / total * 100) if total else 0, 1),
        }

    return {
        "total": total,
        "Positivo": resultados["Positivo"],
        "Negativo": resultados["Negativo"],
        "Neutro": resultados["Neutro"],
        "detalles": detalles,
        "resumen": resumen,
        "delimitador": delimitador,
        "columnas": {
            "texto": columna_texto,
            "autor": columna_autor,
            "fecha": columna_fecha,
            "url": columna_url,
        },
    }


if __name__ == "__main__":
    from backend.sentimientos import cargar_analizador

    ruta = Path(__file__).resolve().parent.parent / "datos" / "comentarios.csv"
    with ruta.open(encoding="utf-8-sig", newline="") as archivo:
        resultados = clasificar_csv(archivo, cargar_analizador())

    print(f"Comentarios analizados: {resultados['total']}")
    for sentimiento in SENTIMIENTOS:
        datos = resultados["resumen"][sentimiento]
        print(f"{sentimiento}: {datos['total']} ({datos['porcentaje']}%)")
