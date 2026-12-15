from io import BytesIO

from docx import Document

from backend.reporte import crear_reporte


def _resultados():
    return {
        "total": 3,
        "Positivo": ["Me encanta."],
        "Negativo": ["No me gustó."],
        "Neutro": ["La clase empieza a las diez."],
        "resumen": {
            "Positivo": {"total": 1, "porcentaje": 33.3},
            "Negativo": {"total": 1, "porcentaje": 33.3},
            "Neutro": {"total": 1, "porcentaje": 33.3},
        },
        "detalles": [
            {
                "texto": "Me encanta.",
                "sentimiento": "Positivo",
                "puntaje": 0.333,
                "confianza": 0.73,
                "autor": "Ana",
                "fecha": "2026-01-01",
                "url": "https://ejemplo.com/a",
            },
            {
                "texto": "No me gustó.",
                "sentimiento": "Negativo",
                "puntaje": -0.333,
                "confianza": 0.73,
            },
            {
                "texto": "La clase empieza a las diez.",
                "sentimiento": "Neutro",
                "puntaje": 0.0,
                "confianza": 0.2,
            },
        ],
    }


def test_genera_un_documento_word_valido():
    documento = crear_reporte(_resultados())
    salida = BytesIO()
    documento.save(salida)

    contenido = salida.getvalue()
    assert contenido.startswith(b"PK")
    assert len(contenido) > 10_000


def test_incluye_resumen_y_metadatos():
    documento = crear_reporte(_resultados())
    salida = BytesIO()
    documento.save(salida)

    leido = Document(BytesIO(salida.getvalue()))
    texto = "\n".join(parrafo.text for parrafo in leido.paragraphs)

    assert "Análisis de sentimiento" in texto
    assert "Comentarios analizados: 3" in texto
    assert "Me encanta." in texto
    assert "Autor: Ana" in texto
    assert "Metodología" in texto


def test_reporte_sin_comentarios():
    documento = crear_reporte(
        {
            "total": 0,
            "Positivo": [],
            "Negativo": [],
            "Neutro": [],
            "resumen": {},
            "detalles": [],
        }
    )
    salida = BytesIO()
    documento.save(salida)
    assert salida.getvalue().startswith(b"PK")
