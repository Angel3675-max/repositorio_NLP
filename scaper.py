"""Scraper de comentarios web para el proyecto NLP.

Se puede ejecutar de forma independiente desde la carpeta ``backend``::

    py -m uvicorn scaper:app --reload --port 8001

O usar el router desde la API principal (``backend.api``). La extracción
solo lee comentarios presentes en el HTML público de la página: no inicia
sesión, no resuelve CAPTCHA ni ejecuta JavaScript.
"""
from __future__ import annotations

import csv
import ipaddress
import os
import socket
from pathlib import Path
from typing import Optional
from urllib.parse import urlparse

import requests
from bs4 import BeautifulSoup, Tag  # pyright: ignore[reportMissingImports]
from fastapi import APIRouter, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, HttpUrl

BASE_DIR = Path(__file__).resolve().parent.parent
RUTA_CSV = Path(os.environ.get("DATA_DIR", str(BASE_DIR / "datos"))) / "comentarios.csv"
CAMPOS = ["texto", "autor", "fecha", "url"]

MAX_BYTES = 5 * 1024 * 1024
MAX_COMENTARIOS = 5000
TIEMPO_CONEXION = 10
TIEMPO_LECTURA = 25

SELECTORES_CONTENEDOR = (
    "[class*='comment' i]",
    "[id*='comment' i]",
    "[class*='comentario' i]",
    "[id*='comentario' i]",
    "article.comment",
    "li.comment",
)
SELECTORES_TEXTO = (
    "[class*='comment-content' i]",
    "[class*='comment-text' i]",
    "[class*='comment-body' i]",
    "[class*='contenido' i]",
    "p",
)
SELECTORES_AUTOR = (
    "[class*='author' i]",
    "[class*='name' i]",
    "[class*='usuario' i]",
    "[rel='author']",
)
SELECTORES_FECHA = (
    "time[datetime]",
    "time",
    "[class*='date' i]",
    "[class*='fecha' i]",
)

router = APIRouter(tags=["Scraper"])
app = FastAPI(title="Scraper de comentarios NLP", version="2.0.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


class SolicitudScraping(BaseModel):
    url: HttpUrl
    selector: Optional[str] = None
    texto_selector: Optional[str] = None


def validar_url(url: str) -> str:
    partes = urlparse(url)
    if partes.scheme not in ("http", "https") or not partes.hostname:
        raise ValueError("La URL debe comenzar con http:// o https://")
    if partes.username or partes.password:
        raise ValueError("La URL no debe incluir credenciales.")
    return url


def _es_direccion_privada(host: str) -> bool:
    """Evita que el scraper acceda a la red local (SSRF)."""
    try:
        direcciones = socket.getaddrinfo(host, None)
    except socket.gaierror as error:
        raise ValueError("No se pudo resolver el dominio de la URL.") from error

    for _, _, _, _, direccion in direcciones:
        ip = ipaddress.ip_address(direccion[0])
        if isinstance(ip, ipaddress.IPv6Address) and ip.ipv4_mapped:
            ip = ip.ipv4_mapped
        if (
            ip.is_private
            or ip.is_loopback
            or ip.is_link_local
            or ip.is_reserved
            or ip.is_multicast
            or ip.is_unspecified
        ):
            return True
    return False


def _validar_destino(url: str) -> None:
    host = urlparse(url).hostname
    if not host:
        raise ValueError("La URL no tiene un dominio válido.")
    if _es_direccion_privada(host):
        raise ValueError(
            "Por seguridad no se permiten direcciones privadas o locales."
        )


def _decodificar(contenido: bytes, respuesta: requests.Response) -> str:
    codificacion = requests.utils.get_encoding_from_headers(respuesta.headers)
    if codificacion:
        return contenido.decode(codificacion, errors="replace")
    for candidata in ("utf-8", "cp1252", "latin-1"):
        try:
            return contenido.decode(candidata)
        except UnicodeDecodeError:
            continue
    return contenido.decode("utf-8", errors="replace")


def descargar_html(url: str) -> str:
    url = validar_url(url)
    _validar_destino(url)

    try:
        with requests.get(
            url,
            headers={
                "User-Agent": "Mozilla/5.0 (compatible; NLPCommentScraper/2.0)",
                "Accept": "text/html,application/xhtml+xml",
                "Accept-Language": "es-ES,es;q=0.9,en;q=0.7",
            },
            timeout=(TIEMPO_CONEXION, TIEMPO_LECTURA),
            stream=True,
            allow_redirects=True,
        ) as respuesta:
            respuesta.raise_for_status()
            _validar_destino(respuesta.url)

            tipo = respuesta.headers.get("Content-Type", "").lower()
            if tipo and not any(
                fragmento in tipo for fragmento in ("html", "xml", "text/plain")
            ):
                raise ValueError("La URL no devuelve una página HTML.")

            trozos = []
            total = 0
            for trozo in respuesta.iter_content(chunk_size=65536):
                if not trozo:
                    continue
                total += len(trozo)
                if total > MAX_BYTES:
                    raise ValueError(
                        "La página supera el tamaño máximo permitido (5 MB)."
                    )
                trozos.append(trozo)
            contenido = b"".join(trozos)
            return _decodificar(contenido, respuesta)
    except requests.RequestException as error:
        raise ValueError(f"No se pudo descargar la página: {error}") from error


def texto_de(nodo: Optional[Tag]) -> str:
    return " ".join(nodo.stripped_strings).strip() if nodo else ""


def _seleccionar(contenedor, selector: str) -> list[Tag]:
    try:
        return contenedor.select(selector)
    except Exception as error:
        raise ValueError(f"Selector CSS inválido: {selector}") from error


def _primer_nodo(contenedor: Tag, selectores: tuple[str, ...]) -> Optional[Tag]:
    for selector in selectores:
        try:
            nodo = contenedor.select_one(selector)
        except Exception as error:
            raise ValueError(f"Selector CSS inválido: {selector}") from error
        if nodo:
            return nodo
    return None


def extraer_comentarios(
    html: str,
    url: str,
    selector: Optional[str] = None,
    texto_selector: Optional[str] = None,
) -> list[dict[str, str]]:
    soup = BeautifulSoup(html, "html.parser")

    if selector:
        contenedores = _seleccionar(soup, selector)
    else:
        contenedores = []
        for candidato in SELECTORES_CONTENEDOR:
            encontrados = _seleccionar(soup, candidato)
            if encontrados:
                contenedores = encontrados
                break

    if texto_selector:
        _seleccionar(soup, texto_selector)

    salida: list[dict[str, str]] = []
    vistos: set[str] = set()

    for contenedor in contenedores[:MAX_COMENTARIOS]:
        nodo_texto = (
            _primer_nodo(contenedor, (texto_selector,))
            if texto_selector
            else _primer_nodo(contenedor, SELECTORES_TEXTO)
        )
        comentario = texto_de(nodo_texto) if nodo_texto else texto_de(contenedor)
        clave = " ".join(comentario.casefold().split())
        if len(comentario) < 2 or clave in vistos:
            continue
        vistos.add(clave)

        autor_nodo = _primer_nodo(contenedor, SELECTORES_AUTOR)
        fecha_nodo = _primer_nodo(contenedor, SELECTORES_FECHA)
        fecha = ""
        if fecha_nodo:
            fecha = str(fecha_nodo.get("datetime", "") or texto_de(fecha_nodo)).strip()

        salida.append(
            {
                "texto": comentario,
                "autor": texto_de(autor_nodo),
                "fecha": fecha,
                "url": url,
            }
        )

    return salida


def _normalizar_fila(fila: dict) -> Optional[dict[str, str]]:
    texto = (fila.get("texto") or fila.get("comentario") or "").strip()
    if not texto:
        return None
    return {
        "texto": texto,
        "autor": (fila.get("autor") or "").strip(),
        "fecha": (fila.get("fecha") or "").strip(),
        "url": (fila.get("url") or "").strip(),
    }


def _clave(fila: dict[str, str]) -> tuple[str, str]:
    texto = " ".join(fila["texto"].casefold().split())
    return texto, fila["url"].strip()


def _leer_filas() -> list[dict[str, str]]:
    if not RUTA_CSV.exists() or RUTA_CSV.stat().st_size == 0:
        return []
    with RUTA_CSV.open("r", newline="", encoding="utf-8-sig") as archivo:
        filas = []
        for fila in csv.DictReader(archivo):
            normalizada = _normalizar_fila(fila)
            if normalizada:
                filas.append(normalizada)
        return filas


def guardar_csv(comentarios: list[dict[str, str]]) -> int:
    """Añade comentarios nuevos y reescribe el CSV con un esquema único."""
    existentes = _leer_filas()
    claves = {_clave(fila) for fila in existentes}
    nuevos: list[dict[str, str]] = []

    for comentario in comentarios:
        fila = _normalizar_fila(comentario)
        if not fila:
            continue
        clave = _clave(fila)
        if clave not in claves:
            claves.add(clave)
            nuevos.append(fila)

    RUTA_CSV.parent.mkdir(parents=True, exist_ok=True)
    with RUTA_CSV.open("w", newline="", encoding="utf-8-sig") as archivo:
        escritor = csv.DictWriter(archivo, fieldnames=CAMPOS)
        escritor.writeheader()
        escritor.writerows(existentes + nuevos)

    return len(nuevos)


@router.post("/scrape")
def scrapear(solicitud: SolicitudScraping):
    url = str(solicitud.url)
    try:
        html = descargar_html(url)
        comentarios = extraer_comentarios(
            html, url, solicitud.selector, solicitud.texto_selector
        )
        nuevos = guardar_csv(comentarios)
        return {
            "mensaje": "Extracción finalizada",
            "encontrados": len(comentarios),
            "guardados": nuevos,
            "comentarios": comentarios,
            "archivo": "datos/comentarios.csv",
        }
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error


@router.get("/comentarios")
def listar_comentarios():
    filas = _leer_filas()
    return {"total": len(filas), "comentarios": filas}


app.include_router(router)


@app.get("/")
def inicio():
    return {"mensaje": "API del scraper NLP activa", "documentacion": "/docs"}
