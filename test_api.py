import pytest

pytest.importorskip("httpx")
pytest.importorskip("multipart")

from fastapi.testclient import TestClient

from backend.api import app

cliente = TestClient(app)


def _csv_valido() -> bytes:
    return (
        "texto\n"
        "Me encanta este curso.\n"
        "No me gustó el ejercicio.\n"
        "La clase empieza a las diez.\n"
    ).encode("utf-8")


def test_inicio_sirve_la_interfaz():
    respuesta = cliente.get("/")
    assert respuesta.status_code == 200
    assert "Analizador" in respuesta.text


def test_extractor_sirve_la_pagina():
    respuesta = cliente.get("/extractor")
    assert respuesta.status_code == 200
    assert "Extractor de comentarios" in respuesta.text


def test_salud():
    respuesta = cliente.get("/salud")
    assert respuesta.status_code == 200
    datos = respuesta.json()
    assert datos["estado"] == "ok"


def test_alias_health():
    respuesta = cliente.get("/health")
    assert respuesta.status_code == 200
    assert respuesta.json()["estado"] == "ok"


def test_analizar_csv():
    respuesta = cliente.post(
        "/analizar-csv",
        files={"archivo": ("comentarios.csv", _csv_valido(), "text/csv")},
    )

    assert respuesta.status_code == 200
    datos = respuesta.json()
    assert datos["total"] == 3
    assert datos["Positivo"] == ["Me encanta este curso."]
    assert datos["Negativo"] == ["No me gustó el ejercicio."]
    assert datos["Neutro"] == ["La clase empieza a las diez."]
    assert datos["resumen"]["Positivo"]["total"] == 1
    assert len(datos["detalles"]) == 3


def test_analizar_csv_invalido():
    respuesta = cliente.post(
        "/analizar-csv",
        files={"archivo": ("comentarios.csv", b"autor\nAna\n", "text/csv")},
    )
    assert respuesta.status_code == 400
    assert "columna de texto" in respuesta.json()["detail"]


def test_descargar_word():
    respuesta = cliente.post(
        "/descargar-word",
        files={"archivo": ("comentarios.csv", _csv_valido(), "text/csv")},
    )
    assert respuesta.status_code == 200
    assert respuesta.content.startswith(b"PK")
    assert "wordprocessingml.document" in respuesta.headers["content-type"]


def test_analizar_guardados():
    respuesta = cliente.post("/analizar-guardados")
    assert respuesta.status_code == 200
    datos = respuesta.json()
    assert datos["total"] >= 4
    assert "Positivo" in datos


def test_descargar_word_guardados():
    respuesta = cliente.post("/descargar-word-guardados")
    assert respuesta.status_code == 200
    assert respuesta.content.startswith(b"PK")
