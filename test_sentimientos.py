import pytest

from backend.sentimientos import analizar, analizar_detallado


@pytest.mark.parametrize(
    ("texto", "esperado"),
    [
        ("Me encanta usar Python para aprender IA.", "Positivo"),
        ("No me gustó el ejercicio.", "Negativo"),
        ("La clase empieza a las diez.", "Neutro"),
        ("La explicación fue excelente.", "Positivo"),
        ("El servicio fue pésimo.", "Negativo"),
        ("No es nada bueno.", "Negativo"),
        ("No es malo.", "Positivo"),
        ("Muy bueno.", "Positivo"),
        ("Muy malo.", "Negativo"),
        ("No estoy decepcionado.", "Positivo"),
        ("Sin duda es bueno.", "Positivo"),
        ("Sin problemas.", "Positivo"),
        ("No me gusta nada.", "Negativo"),
        ("Es un desastre total.", "Negativo"),
        ("Recomiendo totalmente esta página.", "Positivo"),
        ("No lo recomiendo.", "Negativo"),
        ("Nunca es bueno.", "Negativo"),
        ("Buenísimo.", "Positivo"),
        ("Me encanta 😍", "Positivo"),
        ("Odio esto 😡", "Negativo"),
        ("El peor servicio que he probado.", "Negativo"),
    ],
)
def test_clasificacion_basica(texto, esperado):
    assert analizar(texto) == esperado


def test_puntaje_y_confianza_en_rango():
    resultado = analizar_detallado("La explicación fue excelente.")
    assert -1.0 <= resultado["puntaje"] <= 1.0
    assert 0.0 <= resultado["confianza"] <= 1.0
    assert resultado["sentimiento"] == "Positivo"
    assert "excelente" in resultado["positivas"]


def test_negacion_se_registra_como_pista_negativa():
    resultado = analizar_detallado("No me gustó el ejercicio.")
    assert resultado["sentimiento"] == "Negativo"
    assert "gustó" in resultado["negativas"]


def test_texto_vacio_es_neutro():
    resultado = analizar_detallado("   ")
    assert resultado["sentimiento"] == "Neutro"
    assert resultado["puntaje"] == 0.0
