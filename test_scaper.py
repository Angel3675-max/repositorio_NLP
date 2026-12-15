import pytest

from backend import scaper


HTML = """
<html><body>
  <article class="comment">
    <span class="author">Ana</span>
    <time datetime="2026-01-01">1 de enero</time>
    <div class="comment-content">Me encanta este artículo.</div>
  </article>
  <article class="comment">
    <span class="author">Luis</span>
    <div class="comment-content">No me gustó.</div>
  </article>
</body></html>
"""


def test_extrae_comentarios_con_metadatos():
    comentarios = scaper.extraer_comentarios(HTML, "https://ejemplo.com/nota")

    assert len(comentarios) == 2
    assert comentarios[0] == {
        "texto": "Me encanta este artículo.",
        "autor": "Ana",
        "fecha": "2026-01-01",
        "url": "https://ejemplo.com/nota",
    }
    assert comentarios[1]["texto"] == "No me gustó."
    assert comentarios[1]["autor"] == "Luis"


def test_extrae_con_selector_personalizado():
    comentarios = scaper.extraer_comentarios(
        HTML,
        "https://ejemplo.com",
        selector="article.comment",
        texto_selector=".comment-content",
    )
    assert len(comentarios) == 2
    assert comentarios[0]["texto"] == "Me encanta este artículo."


def test_selector_invalido():
    with pytest.raises(ValueError, match="Selector CSS inválido"):
        scaper.extraer_comentarios(
            HTML, "https://ejemplo.com", selector="[[["
        )


def test_valida_urls_y_bloquea_privadas():
    with pytest.raises(ValueError):
        scaper.validar_url("javascript:alert(1)")

    with pytest.raises(ValueError, match="privadas"):
        scaper._validar_destino("http://127.0.0.1")


def test_guardar_csv_deduplica_y_unifica_esquema(tmp_path, monkeypatch):
    ruta = tmp_path / "comentarios.csv"
    monkeypatch.setattr(scaper, "RUTA_CSV", ruta)

    comentarios = [
        {
            "texto": "Buenísimo",
            "autor": "Ana",
            "fecha": "2026-01-01",
            "url": "https://ejemplo.com",
        },
        {
            "texto": "Buenísimo",
            "autor": "Ana",
            "fecha": "2026-01-01",
            "url": "https://ejemplo.com",
        },
        {"texto": "Malo", "autor": "", "fecha": "", "url": ""},
    ]

    assert scaper.guardar_csv(comentarios) == 2
    assert scaper.guardar_csv(comentarios) == 0

    filas = scaper._leer_filas()
    assert len(filas) == 2
    assert ruta.read_text(encoding="utf-8-sig").startswith(
        "texto,autor,fecha,url"
    )


def test_migra_csv_con_columna_comentario(tmp_path, monkeypatch):
    ruta = tmp_path / "comentarios.csv"
    ruta.write_text("comentario,autor\nViejo,Ana\n", encoding="utf-8-sig")
    monkeypatch.setattr(scaper, "RUTA_CSV", ruta)

    assert scaper.guardar_csv(
        [{"texto": "Nuevo", "autor": "Luis", "fecha": "", "url": ""}]
    ) == 1

    filas = scaper._leer_filas()
    assert [fila["texto"] for fila in filas] == ["Viejo", "Nuevo"]
    assert ruta.read_text(encoding="utf-8-sig").startswith(
        "texto,autor,fecha,url"
    )
