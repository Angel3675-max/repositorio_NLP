from io import StringIO

import pytest

from backend.procesar_csv import clasificar_csv


def test_detecta_columna_texto():
    contenido = StringIO(
        "texto\n"
        "Me encanta este curso.\n"
        "No me gustó el ejercicio.\n"
        "La clase empieza a las diez.\n"
    )

    resultado = clasificar_csv(contenido)

    assert resultado["total"] == 3
    assert resultado["Positivo"] == ["Me encanta este curso."]
    assert resultado["Negativo"] == ["No me gustó el ejercicio."]
    assert resultado["Neutro"] == ["La clase empieza a las diez."]
    assert resultado["resumen"]["Positivo"] == {"total": 1, "porcentaje": 33.3}


def test_acepta_esquema_del_scraper_y_metadatos():
    contenido = StringIO(
        "texto,autor,fecha,url\n"
        "Buenísimo,Ana,2026-01-01,https://ejemplo.com/a\n"
        "Pésimo,Luis,2026-01-02,https://ejemplo.com/a\n"
    )

    resultado = clasificar_csv(contenido)

    assert resultado["total"] == 2
    assert resultado["columnas"]["autor"] == "autor"
    assert resultado["detalles"][0]["autor"] == "Ana"
    assert resultado["detalles"][0]["url"] == "https://ejemplo.com/a"
    assert resultado["Positivo"] == ["Buenísimo"]


def test_detecta_punto_y_coma():
    contenido = StringIO(
        "comentario;autor\n"
        "Excelente servicio;Ana\n"
        "Muy malo;Luis\n"
    )

    resultado = clasificar_csv(contenido)

    assert resultado["delimitador"] == ";"
    assert resultado["total"] == 2
    assert resultado["Positivo"] == ["Excelente servicio"]
    assert resultado["Negativo"] == ["Muy malo"]


def test_conserva_comas_dentro_del_texto():
    contenido = StringIO(
        'texto\n'
        '"Hola, mundo"\n'
        '"Adiós, mundo"\n'
    )

    resultado = clasificar_csv(contenido)

    assert resultado["delimitador"] == ","
    assert resultado["Neutro"] == ["Hola, mundo", "Adiós, mundo"]


def test_ignora_filas_vacias():
    contenido = StringIO("texto\n\n   \nBuen trabajo.\n")

    resultado = clasificar_csv(contenido)

    assert resultado["total"] == 1
    assert resultado["Positivo"] == ["Buen trabajo."]


def test_error_si_falta_columna_de_texto():
    with pytest.raises(ValueError, match="columna de texto"):
        clasificar_csv(StringIO("autor,fecha\nAna,2026-01-01\n"))


def test_error_si_el_archivo_esta_vacio():
    with pytest.raises(ValueError, match="vacío"):
        clasificar_csv(StringIO("   \n"))
