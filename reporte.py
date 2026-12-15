"""Generación del reporte Word del análisis de sentimiento."""
from __future__ import annotations

from datetime import datetime
from pathlib import Path

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

CATEGORIAS = (
    ("Positivo", "Comentarios positivos", "1E8449", "E9F7EF"),
    ("Negativo", "Comentarios negativos", "C0392B", "FDEDEC"),
    ("Neutro", "Comentarios neutros", "5D6D7E", "F2F4F5"),
)

COLOR_TITULO = RGBColor(0x3B, 0x2E, 0x8C)
COLOR_GRIS = RGBColor(0x6B, 0x72, 0x80)


def _sombrear_celda(celda, color: str) -> None:
    propiedades = celda._tc.get_or_add_tcPr()
    sombreado = OxmlElement("w:shd")
    sombreado.set(qn("w:val"), "clear")
    sombreado.set(qn("w:color"), "auto")
    sombreado.set(qn("w:fill"), color)
    propiedades.append(sombreado)


def _color_hexadecimal(color: str) -> RGBColor:
    return RGBColor.from_string(color)


def _texto_meta(detalle: dict) -> str:
    partes = []
    if detalle.get("autor"):
        partes.append(f"Autor: {detalle['autor']}")
    if detalle.get("fecha"):
        partes.append(f"Fecha: {detalle['fecha']}")
    if detalle.get("url"):
        partes.append(f"Fuente: {detalle['url']}")
    return " · ".join(partes)


def _agrupar_detalles(resultados: dict) -> dict[str, list[dict]]:
    agrupados: dict[str, list[dict]] = {clave: [] for clave, *_ in CATEGORIAS}
    detalles = resultados.get("detalles") or []

    if detalles:
        for detalle in detalles:
            sentimiento = detalle.get("sentimiento")
            if sentimiento in agrupados:
                agrupados[sentimiento].append(detalle)
        return agrupados

    for sentimiento, *_ in CATEGORIAS:
        for texto in resultados.get(sentimiento, []):
            agrupados[sentimiento].append({"texto": texto})
    return agrupados


def _estadisticas(resultados: dict, agrupados: dict[str, list[dict]]) -> dict[str, dict]:
    total = resultados.get("total")
    if total is None:
        total = sum(len(comentarios) for comentarios in agrupados.values())

    resumen = resultados.get("resumen") or {}
    estadisticas = {}
    for sentimiento, *_ in CATEGORIAS:
        cantidad = len(agrupados[sentimiento])
        datos = resumen.get(sentimiento) or {}
        porcentaje = datos.get("porcentaje")
        if porcentaje is None:
            porcentaje = round((cantidad / total * 100) if total else 0, 1)
        estadisticas[sentimiento] = {
            "total": cantidad,
            "porcentaje": float(porcentaje),
        }
    return {"total": total, "categorias": estadisticas}


def _barra(porcentaje: float, cantidad: int) -> str:
    if cantidad <= 0:
        return "—"
    bloques = max(1, round(porcentaje / 2))
    return "█" * min(50, bloques)


def _configurar_estilos(documento) -> None:
    estilo_normal = documento.styles["Normal"]
    estilo_normal.font.name = "Calibri"
    estilo_normal.font.size = Pt(10.5)
    estilo_normal.element.rPr.rFonts.set(qn("w:eastAsia"), "Calibri")

    for nombre in ("Title", "Heading 1", "Heading 2"):
        estilo = documento.styles[nombre]
        estilo.font.color.rgb = COLOR_TITULO
        estilo.font.name = "Calibri"

    documento.styles["Title"].font.size = Pt(24)
    documento.styles["Heading 1"].font.size = Pt(15)
    documento.styles["Heading 2"].font.size = Pt(12)


def _agregar_resumen(documento, estadisticas: dict) -> None:
    documento.add_heading("Resumen general", level=1)

    total = estadisticas["total"]
    categorias = estadisticas["categorias"]
    predominante = max(categorias, key=lambda clave: categorias[clave]["total"])

    parrafo = documento.add_paragraph()
    parrafo.add_run("Comentarios analizados: ").bold = True
    parrafo.add_run(str(total))
    if total:
        parrafo.add_run(
            f" · Predominante: {predominante.lower()} "
            f"({categorias[predominante]['porcentaje']}%)"
        )

    tabla = documento.add_table(rows=1, cols=4)
    tabla.alignment = WD_TABLE_ALIGNMENT.CENTER
    tabla.style = "Table Grid"

    encabezados = ("Sentimiento", "Comentarios", "Porcentaje", "Distribución")
    for indice, titulo in enumerate(encabezados):
        celda = tabla.rows[0].cells[indice]
        celda.text = ""
        run = celda.paragraphs[0].add_run(titulo)
        run.bold = True
        run.font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)
        _sombrear_celda(celda, "3B2E8C")

    for sentimiento, _, color, fondo in CATEGORIAS:
        datos = categorias[sentimiento]
        fila = tabla.add_row().cells

        fila[0].text = sentimiento
        _sombrear_celda(fila[0], fondo)

        fila[1].text = str(datos["total"])
        fila[1].paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.CENTER

        fila[2].text = f"{datos['porcentaje']:.1f}%"
        fila[2].paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.CENTER

        barra = fila[3].paragraphs[0]
        run = barra.add_run(_barra(datos["porcentaje"], datos["total"]))
        run.font.name = "Consolas"
        run.font.color.rgb = _color_hexadecimal(color)

    for fila in tabla.rows:
        fila.cells[0].width = Cm(4.0)
        fila.cells[1].width = Cm(3.0)
        fila.cells[2].width = Cm(2.8)
        fila.cells[3].width = Cm(6.0)

    nota = documento.add_paragraph(
        "Los porcentajes se calculan sobre el total de comentarios con texto."
    )
    nota.runs[0].font.size = Pt(9)
    nota.runs[0].font.color.rgb = COLOR_GRIS


def _agregar_comentarios(documento, agrupados: dict[str, list[dict]]) -> None:
    for sentimiento, titulo, color, fondo in CATEGORIAS:
        documento.add_heading(titulo, level=1)
        comentarios = agrupados[sentimiento]

        if not comentarios:
            parrafo = documento.add_paragraph("Sin comentarios en esta categoría.")
            parrafo.runs[0].font.color.rgb = COLOR_GRIS
            parrafo.runs[0].font.italic = True
            continue

        for numero, detalle in enumerate(comentarios, start=1):
            parrafo = documento.add_paragraph()
            parrafo.paragraph_format.space_after = Pt(2)
            run = parrafo.add_run(f"{numero}. {detalle.get('texto', '')}")
            run.font.size = Pt(10.5)

            etiquetas = []
            if detalle.get("puntaje") is not None:
                etiquetas.append(f"Puntaje: {float(detalle['puntaje']):+.2f}")
            if detalle.get("confianza") is not None:
                etiquetas.append(f"Confianza: {float(detalle['confianza']) * 100:.0f}%")
            if etiquetas:
                detalle_meta = documento.add_paragraph(" · ".join(etiquetas))
                detalle_meta.paragraph_format.space_after = Pt(1)
                run_meta = detalle_meta.runs[0]
                run_meta.font.size = Pt(8.5)
                run_meta.font.color.rgb = _color_hexadecimal(color)

            metadata = _texto_meta(detalle)
            if metadata:
                meta = documento.add_paragraph(metadata)
                meta.paragraph_format.space_after = Pt(6)
                run_meta = meta.runs[0]
                run_meta.font.size = Pt(8.5)
                run_meta.font.color.rgb = COLOR_GRIS


def _agregar_metodologia(documento) -> None:
    documento.add_heading("Metodología", level=1)
    parrafo = documento.add_paragraph(
        "El análisis combina un léxico de polaridad en español con reglas de "
        "negación e intensificación. Cuando el léxico no encuentra pistas se "
        "usa VADER (NLTK) como respaldo. El puntaje va de -1 (muy negativo) "
        "a 1 (muy positivo) y la confianza indica la fuerza de las señales "
        "encontradas. Es una herramienta de apoyo: conviene revisar los "
        "comentarios ambiguos o irónicos."
    )
    parrafo.runs[0].font.size = Pt(9.5)
    parrafo.runs[0].font.color.rgb = COLOR_GRIS


def crear_reporte(resultados: dict) -> Document:
    """Construye y devuelve un documento Word a partir de los resultados."""
    documento = Document()
    _configurar_estilos(documento)

    agrupados = _agrupar_detalles(resultados)
    estadisticas = _estadisticas(resultados, agrupados)

    titulo = documento.add_heading("Análisis de sentimiento de comentarios", level=0)
    titulo.alignment = WD_ALIGN_PARAGRAPH.CENTER

    fecha = documento.add_paragraph(
        f"Generado el {datetime.now().strftime('%d/%m/%Y a las %H:%M')}"
    )
    fecha.alignment = WD_ALIGN_PARAGRAPH.CENTER
    fecha.runs[0].font.size = Pt(9)
    fecha.runs[0].font.color.rgb = COLOR_GRIS

    _agregar_resumen(documento, estadisticas)
    _agregar_comentarios(documento, agrupados)
    _agregar_metodologia(documento)

    pie = documento.sections[0].footer.paragraphs[0]
    pie.text = "Analizador NLP · Reporte generado automáticamente"
    pie.alignment = WD_ALIGN_PARAGRAPH.CENTER
    if pie.runs:
        pie.runs[0].font.size = Pt(8)
        pie.runs[0].font.color.rgb = COLOR_GRIS

    return documento


if __name__ == "__main__":
    from backend.procesar_csv import clasificar_csv
    from backend.sentimientos import cargar_analizador

    proyecto = Path(__file__).resolve().parent.parent
    ruta_csv = proyecto / "datos" / "comentarios.csv"
    ruta_word = proyecto / "Reporte_Comentarios.docx"

    with ruta_csv.open(encoding="utf-8-sig", newline="") as archivo:
        resultados = clasificar_csv(archivo, cargar_analizador())

    crear_reporte(resultados).save(ruta_word)
    print(f"Word generado en: {ruta_word}")
