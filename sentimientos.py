"""Análisis de sentimiento para comentarios en español.

El motor combina tres señales:

1. Un léxico de polaridad en español (positivo / negativo).
2. Reglas de negación ("no me gusta", "sin problemas", "nunca es bueno").
3. Intensificadores y atenuadores ("muy bueno", "poco malo").

VADER (NLTK) se usa como respaldo cuando el léxico no encuentra ninguna
pista; de esta forma el sistema funciona incluso con texto en inglés o con
emojis. El resultado es transparente: se devuelven las palabras que
influyeron en la clasificación y un puntaje entre -1 y 1.
"""
from __future__ import annotations

import re
import unicodedata
from typing import Iterable, Optional

import nltk

try:  # VADER es opcional: el léxico en español funciona sin él.
    from nltk.sentiment import SentimentIntensityAnalyzer
except Exception:  # pragma: no cover - depende de la instalación
    SentimentIntensityAnalyzer = None  # type: ignore[assignment,misc]


# ---------------------------------------------------------------------------
# Léxico de polaridad (sin tildes: el texto se normaliza antes de comparar)
# ---------------------------------------------------------------------------
PALABRAS_POSITIVAS = frozenset(
    {
        "buen", "bueno", "buena", "buenos", "buenas", "buenisimo", "buenisima",
        "buenazo", "buenaza", "bien", "bienvenido", "bienvenida", "mejor",
        "mejores", "optimo", "optima", "excelente", "excelentes", "genial",
        "geniales", "fantastico", "fantastica", "fantasticos", "fantasticas",
        "maravilloso", "maravillosa", "maravillosos", "maravillosas",
        "increible", "increibles", "espectacular", "espectaculares",
        "fenomenal", "fenomenales", "perfecto", "perfecta", "perfectos",
        "perfectas", "magnifico", "magnifica", "estupendo", "estupenda",
        "inmejorable", "sobresaliente", "brillante", "brillantes", "util",
        "utiles", "sensacional", "impecable", "extraordinario",
        "extraordinaria", "superior", "superiores", "destacado",
        "destacada", "valioso", "valiosa", "provechoso", "provechosa",
        "gusta", "gustan", "gusto", "gustaria", "gustaron", "gustado",
        "encanta", "encantan", "encanto", "encantado", "encantada", "amo",
        "ame", "amamos", "adoro", "adore", "adoramos", "favorito",
        "favorita", "recomendado", "recomendada", "recomiendo",
        "recomendable", "feliz", "felices", "felicidad", "alegre", "alegres",
        "alegria", "satisfecho", "satisfecha", "satisfechos", "satisfaccion",
        "satisfactorio", "satisfactoria", "contento", "contenta",
        "contentos", "contentas", "comodo", "comoda", "comodos", "comodas",
        "agradable", "agradables", "agrado", "agrada", "agradan",
        "interesante", "interesantes", "educativo", "educativa", "didactico",
        "didactica", "enriquecedor", "enriquecedora", "claro", "clara",
        "claros", "claras", "comprensible", "entendible", "sencillo",
        "sencilla", "facil", "faciles", "rapido", "rapida", "rapidos",
        "rapidas", "completo", "completa", "eficaz", "eficaces", "eficiente",
        "eficientes", "confiable", "confiables", "seguro", "segura",
        "amable", "amables", "atento", "atenta", "atentos", "atentas",
        "profesional", "profesionales", "respetuoso", "respetuosa",
        "generoso", "generosa", "servicial", "puntual", "puntuales",
        "limpio", "limpia", "ordenado", "ordenada", "rico", "rica",
        "sabroso", "sabrosa", "delicioso", "deliciosa", "bonito", "bonita",
        "bonitos", "bonitas", "lindo", "linda", "hermoso", "hermosa",
        "precioso", "preciosa", "divertido", "divertida", "entretenido",
        "entretenida", "emocionante", "motivador", "motivadora", "inspirador",
        "inspiradora", "practico", "practica", "dinamico", "dinamica",
        "creativo", "creativa", "innovador", "innovadora", "exito", "exitosa",
        "exitoso", "exitazo", "logro", "logros", "avance", "avances",
        "progreso", "solucion", "soluciones", "soluciona", "solucionado",
        "resuelto", "resuelta", "apoyo", "apoyaron", "ayuda", "ayudaron",
        "colaboracion", "gracias", "ganador", "ganadora", "ganamos",
        "acierto", "acertado", "acertada", "correcto", "correcta", "preciso",
        "precisa", "verdadero", "verdadera", "confianza", "disfrute",
        "disfruto", "disfrutar", "placer", "conveniente", "adecuado",
        "adecuada", "apropiado", "apropiada", "chido", "chida", "chidos",
        "chidas", "padrisimo", "padrisima", "cool", "nice",
    }
)

PALABRAS_NEGATIVAS = frozenset(
    {
        "malo", "mala", "malos", "malas", "mal", "peor", "peores",
        "malisimo", "malisima",
        "malisimos", "malisimas", "pesimo", "pesima", "pesimos", "pesimas",
        "terrible", "terribles", "horrible", "horribles", "horroroso",
        "horrorosa", "desastroso", "desastrosa", "catastrofico",
        "catastrofica", "decepcionado", "decepcionada", "decepcionados",
        "decepcionadas", "decepcion", "decepciones", "decepcionante",
        "decepcionantes", "decepciona", "decepcionan", "decepciono",
        "desilusionado", "desilusionada", "desilusion", "desilusionante",
        "triste", "tristes", "tristeza", "enfadado", "enfadada", "enojado",
        "enojada", "molesto", "molesta", "molestos", "molestas", "molestia",
        "molestias", "frustrado", "frustrada", "frustracion", "frustrante",
        "irritante", "irritado", "irritada", "harto", "harta", "cansado",
        "cansada", "aburrido", "aburrida", "aburrimiento", "pesado",
        "pesada", "insoportable", "inaguantable", "problema", "problemas",
        "error", "errores", "fallo", "fallos", "falla", "fallas", "defecto",
        "defectos", "dificil", "dificiles", "complicado", "complicada",
        "confuso", "confusa", "confusion", "lioso", "liosa", "lento",
        "lenta", "lentos", "lentas", "tardio", "tardia", "demora", "demoras",
        "retraso", "retrasos", "retrasado", "retrasada", "caro", "cara",
        "caros", "caras", "costoso", "costosa", "excesivo", "excesiva",
        "inutil", "inutiles", "inservible", "inaceptable", "intolerable",
        "incomodo", "incomoda", "desagradable", "desagradables", "desagrado",
        "desagrada", "feo", "fea", "sucio", "sucia", "desordenado",
        "desordenada", "ruidoso", "ruidosa", "debil", "debiles", "pobre",
        "pobres", "escaso", "escasa", "insuficiente", "insuficientes",
        "limitado", "limitada", "equivocado", "equivocada", "incorrecto",
        "incorrecta", "inexacto", "inexacta", "impreciso", "imprecisa",
        "peligroso", "peligrosa", "riesgoso", "riesgosa", "inseguro",
        "insegura", "grosero", "grosera", "maleducado", "maleducada",
        "irrespetuoso", "irrespetuosa", "estafa", "estafado", "estafada",
        "fraude", "timo", "mentira", "mentiras", "mentiroso", "mentirosa",
        "engano", "enganado", "enganada", "odio", "odiar", "detesto",
        "detestar", "asco", "repugnante", "desprecio", "despreciable",
        "perdida", "perdidas", "perder", "perdido", "fracaso", "fracasado",
        "fracasada", "derrota", "queja", "quejas", "reclamo", "reclamos",
        "protesta", "protestas", "deficiente", "deficientes", "mediocre",
        "mediocres", "penoso", "penosa", "lamentable", "verguenza",
        "vergonzoso", "vergonzosa", "apestoso", "apestosa", "dano", "danos",
        "danado", "danada", "perjudicial", "perjudica", "perjuicio",
        "cancelado", "cancelada", "cancelacion", "rechazado", "rechazada",
        "rechazo", "descontento", "descontenta", "insatisfecho",
        "insatisfecha", "insatisfaccion", "deficiencia", "deficiencias",
        "carencia", "carencias", "crisis", "imposible", "imposibles",
        "inviable", "desastre", "desastres", "caos", "basura", "porqueria",
        "chatarra", "estupido", "estupida", "tonto", "tonta", "ridiculo",
        "ridicula", "absurdo", "absurda", "injusto", "injusta", "injusticia",
        "discriminacion", "racista", "machista", "abuso", "acoso", "corrupto",
        "corrupta", "corrupcion", "saturado", "saturada", "colapsado",
        "colapsada", "fallido", "fallida", "roto", "rota", "incompleto",
        "incompleta", "desactualizado", "desactualizada", "obsoleto",
        "obsoleta", "engorroso", "engorrosa", "tedioso", "tediosa",
        "monotono", "monotona", "repetitivo", "repetitiva", "desmotivado",
        "desmotivada", "desmotivador", "desmotivadora",
    }
)

NEGACIONES = frozenset(
    {
        "no", "nunca", "jamas", "tampoco", "ni", "sin", "nada", "ningun",
        "ninguna", "ninguno", "ningunos", "ningunas", "nadie",
    }
)

INTENSIFICADORES = {
    "muy": 1.6,
    "super": 1.8,
    "demasiado": 1.5,
    "bastante": 1.3,
    "extremadamente": 1.9,
    "totalmente": 1.7,
    "realmente": 1.4,
    "tan": 1.4,
    "mucho": 1.3,
    "muchisimo": 1.8,
    "increiblemente": 1.8,
    "terriblemente": 1.8,
    "sumamente": 1.7,
    "completamente": 1.6,
    "absolutamente": 1.7,
    "definitivamente": 1.5,
}

ATENUADORES = {
    "poco": 0.6,
    "algo": 0.7,
    "ligeramente": 0.6,
    "apenas": 0.5,
    "regular": 0.6,
}

EMOJIS_POSITIVOS = frozenset(
    "😀😁😂🤣😃😄😅😊😍🥰😘😎👍👏🙌💪🎉✅❤💜💖✨🌟⭐🔥🥳😻"
)
EMOJIS_NEGATIVOS = frozenset(
    "😞😔😟😕🙁☹😣😖😫😩😢😭😤😠😡🤬👎❌⚠💔😨😰😱🤮😒"
)

TOKEN_RE = re.compile(r"[^\W\d_]+", re.UNICODE)
# Los signos de puntuación y los conectores delimitan el alcance de la negación.
CLAUSULA_RE = re.compile(
    r"[.!?;:,]+|\b(?:pero|aunque|sino|no obstante|sin embargo)\b",
    re.IGNORECASE,
)

UMBRAL_POSITIVO = 0.12
UMBRAL_NEGATIVO = -0.12
VENTANA_NEGACION = 3
VENTANA_MODIFICADOR = 2

_ANALIZADOR = None


def quitar_acentos(texto: str) -> str:
    """Devuelve el texto en minúsculas y sin tildes (la ñ se convierte en n)."""
    descompuesto = unicodedata.normalize("NFD", texto.casefold())
    return "".join(
        caracter
        for caracter in descompuesto
        if unicodedata.category(caracter) != "Mn"
    )


def normalizar(texto: str) -> str:
    return " ".join(quitar_acentos(texto).split())


def _clausulas(texto: str) -> Iterable[list[str]]:
    for parte in CLAUSULA_RE.split(texto):
        tokens = TOKEN_RE.findall(parte)
        if tokens:
            yield tokens


def _es_negacion(tokens: list[str], indice: int) -> bool:
    """Indica si la palabra en ``indice`` niega la siguiente.

    ``sin duda`` y ``sin embargo`` son expresiones que no niegan el
    sentimiento (por ejemplo: "sin duda es bueno").
    """
    palabra = tokens[indice]
    if palabra not in NEGACIONES:
        return False
    siguiente = tokens[indice + 1] if indice + 1 < len(tokens) else ""
    if palabra == "sin" and siguiente in {"duda", "embargo"}:
        return False
    return True


def _negada(tokens: list[str], indice: int) -> bool:
    inicio = max(0, indice - VENTANA_NEGACION)
    return any(_es_negacion(tokens, posicion) for posicion in range(inicio, indice))


def _modificador(tokens: list[str], indice: int) -> float:
    """Factor de intensidad aportado por la palabra anterior."""
    inicio = max(0, indice - VENTANA_MODIFICADOR)
    for posicion in range(indice - 1, inicio - 1, -1):
        palabra = tokens[posicion]
        if palabra in INTENSIFICADORES:
            return INTENSIFICADORES[palabra]
        if palabra in ATENUADORES:
            return ATENUADORES[palabra]
    return 1.0


def _analizar_lexico(texto: str) -> tuple[float, list[str], list[str]]:
    """Calcula el puntaje bruto del léxico y las pistas encontradas."""
    bruto = 0.0
    positivas: list[str] = []
    negativas: list[str] = []

    for tokens in _clausulas(texto):
        claves = [quitar_acentos(token) for token in tokens]

        for indice, clave in enumerate(claves):
            if clave in PALABRAS_POSITIVAS:
                polaridad = 1.0
                lista = positivas
            elif clave in PALABRAS_NEGATIVAS:
                polaridad = -1.0
                lista = negativas
            else:
                continue

            peso = polaridad * _modificador(claves, indice)
            if _negada(claves, indice):
                peso *= -1.0
                lista = negativas if polaridad > 0 else positivas

            bruto += peso
            lista.append(tokens[indice])

    return bruto, positivas, negativas


def _contar_emojis(texto: str) -> tuple[int, int]:
    positivos = sum(1 for caracter in texto if caracter in EMOJIS_POSITIVOS)
    negativos = sum(1 for caracter in texto if caracter in EMOJIS_NEGATIVOS)
    return positivos, negativos


def _puntaje_vader(texto: str, analizador) -> float:
    if analizador is None:
        return 0.0
    try:
        return float(analizador.polarity_scores(texto)["compound"])
    except Exception:  # pragma: no cover - protección ante datos raros
        return 0.0


def _saturar(valor: float) -> float:
    """Comprime el puntaje bruto al intervalo (-1, 1)."""
    return valor / (abs(valor) + 2.0)


def _clasificar(puntaje: float) -> str:
    if puntaje >= UMBRAL_POSITIVO:
        return "Positivo"
    if puntaje <= UMBRAL_NEGATIVO:
        return "Negativo"
    return "Neutro"


def _confianza(puntaje: float, pistas: int) -> float:
    if puntaje == 0:
        return 0.2
    base = 0.45 + abs(puntaje) * 0.85
    extra = min(0.25, 0.05 * max(0, pistas - 1))
    return round(min(1.0, base + extra), 2)


def analizar_detallado(
    texto: str, analizador: Optional["SentimentIntensityAnalyzer"] = None
) -> dict:
    """Analiza un comentario y devuelve etiqueta, puntaje, confianza y pistas.

    El puntaje va de -1 (muy negativo) a 1 (muy positivo). Si no se pasa un
    analizador VADER el análisis se basa solo en el léxico en español.
    """
    texto = (texto or "").strip()
    if not texto:
        return {
            "sentimiento": "Neutro",
            "puntaje": 0.0,
            "confianza": 0.0,
            "positivas": [],
            "negativas": [],
            "metodo": "vacio",
        }

    bruto, positivas, negativas = _analizar_lexico(texto)
    pistas = len(positivas) + len(negativas)
    emojis_positivos, emojis_negativos = _contar_emojis(texto)

    if pistas:
        puntaje = _saturar(bruto)
        metodo = "lexico"
    else:
        puntaje = _puntaje_vader(texto, analizador)
        metodo = "vader" if puntaje else "sin_senales"

    # Los emojis refuerzan la señal de forma aditiva.
    puntaje += 0.15 * emojis_positivos - 0.15 * emojis_negativos
    puntaje = max(-1.0, min(1.0, puntaje))

    sentimiento = _clasificar(puntaje)

    return {
        "sentimiento": sentimiento,
        "puntaje": round(puntaje, 3),
        "confianza": _confianza(puntaje, pistas or emojis_positivos + emojis_negativos),
        "positivas": positivas,
        "negativas": negativas,
        "metodo": metodo,
    }


def analizar(
    texto: str, analizador: Optional["SentimentIntensityAnalyzer"] = None
) -> str:
    """Devuelve únicamente la etiqueta: Positivo, Negativo o Neutro."""
    return analizar_detallado(texto, analizador)["sentimiento"]


def cargar_analizador():
    """Carga VADER y descarga su léxico la primera vez si hace falta."""
    global _ANALIZADOR

    if _ANALIZADOR is not None:
        return _ANALIZADOR
    if SentimentIntensityAnalyzer is None:
        return None

    try:
        _ANALIZADOR = SentimentIntensityAnalyzer()
    except LookupError:
        try:
            nltk.download("vader_lexicon", quiet=True)
            _ANALIZADOR = SentimentIntensityAnalyzer()
        except Exception:
            _ANALIZADOR = None
    except Exception:
        _ANALIZADOR = None
    return _ANALIZADOR


if __name__ == "__main__":
    analizador = cargar_analizador()
    ejemplos = [
        "Me encanta usar Python para aprender IA.",
        "No me gustó el ejercicio.",
        "La clase empieza a las diez.",
        "La explicación fue excelente.",
        "No es nada bueno.",
        "No es malo.",
    ]

    for comentario in ejemplos:
        resultado = analizar_detallado(comentario, analizador)
        print(
            f"{comentario} → {resultado['sentimiento']} "
            f"(puntaje {resultado['puntaje']:+.2f})"
        )
