"""
Generadores de archivos: convierten un `Reporte` en PDF (reportlab) o Excel (openpyxl).

Todos tienen la misma "forma" (método generar y atributos de tipo de archivo),
así las vistas pueden usar cualquiera sin saber cuál es (principio de
sustitución de Liskov). Para agregar un formato nuevo basta con crear otra
clase y registrarla en GENERADORES.
"""
import re
from abc import ABC, abstractmethod
from io import BytesIO
from xml.sax.saxutils import escape

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from reportlab.lib import colors
from reportlab.lib.pagesizes import landscape, letter
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

COLOR_PRIMARIO = '1F4E79'


def _texto(valor):
    if isinstance(valor, float):
        return f'{valor:,.2f}'
    return str(valor)


class GeneradorReporte(ABC):
    extension = ''
    content_type = ''

    @abstractmethod
    def generar(self, reporte) -> bytes:
        """Devuelve el contenido del archivo."""


class GeneradorPDF(GeneradorReporte):
    extension = 'pdf'
    content_type = 'application/pdf'

    def generar(self, reporte):
        buffer = BytesIO()
        documento = SimpleDocTemplate(
            buffer, pagesize=landscape(letter), title=reporte.titulo, author='Sistema de Biblioteca',
            leftMargin=1.5 * cm, rightMargin=1.5 * cm, topMargin=1.5 * cm, bottomMargin=1.5 * cm,
        )
        estilos = getSampleStyleSheet()
        celda = estilos['BodyText'].clone('celda', fontSize=8.5, leading=10.5)
        encabezado = celda.clone('encabezado', textColor=colors.white, fontName='Helvetica-Bold')
        negrita = celda.clone('negrita', fontName='Helvetica-Bold')
        elementos = [
            Paragraph(escape(reporte.titulo), estilos['Title']),
            Paragraph(escape(reporte.descripcion), estilos['Normal']),
            Paragraph(f'Generado el {reporte.generado:%d/%m/%Y %H:%M}', estilos['Italic']),
            Spacer(1, 0.4 * cm),
        ]
        for seccion in reporte.secciones:
            elementos.append(Paragraph(escape(seccion.titulo), estilos['Heading2']))
            if not seccion.filas:
                elementos.append(Paragraph('Sin registros.', estilos['Normal']))
                continue
            # Paragraph dentro de cada celda permite que el texto largo haga salto de línea.
            # escape() evita que un "&" o "<" en un título rompa el formato.
            datos = [[Paragraph(escape(e), encabezado) for e in seccion.encabezados]]
            datos += [[Paragraph(escape(_texto(v)), celda) for v in fila] for fila in seccion.filas]
            if seccion.pie:
                datos.append([Paragraph(escape(_texto(v)), negrita) for v in seccion.pie])
            tabla = Table(datos, repeatRows=1, hAlign='LEFT')
            tabla.setStyle(TableStyle([
                ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor(f'#{COLOR_PRIMARIO}')),
                ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
                ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.HexColor('#EEF2F6')]),
                ('GRID', (0, 0), (-1, -1), 0.25, colors.HexColor('#C9D1DB')),
                ('VALIGN', (0, 0), (-1, -1), 'TOP'),
            ]))
            elementos.append(tabla)
            elementos.append(Spacer(1, 0.5 * cm))
        documento.build(elementos)
        return buffer.getvalue()


class GeneradorExcel(GeneradorReporte):
    extension = 'xlsx'
    content_type = 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'

    @staticmethod
    def _nombre_hoja(titulo, usados):
        # Excel: máximo 31 caracteres y sin \ / ? * [ ] :
        nombre = re.sub(r'[\\/?*\[\]:]', '', titulo)[:31] or 'Hoja'
        base, n = nombre, 2
        while nombre in usados:
            nombre = f'{base[:28]} {n}'
            n += 1
        usados.add(nombre)
        return nombre

    def generar(self, reporte):
        libro = Workbook()
        libro.remove(libro.active)
        usados = set()
        negrita = Font(bold=True, color='FFFFFF')
        relleno = PatternFill('solid', fgColor=COLOR_PRIMARIO)
        for seccion in reporte.secciones:
            hoja = libro.create_sheet(self._nombre_hoja(seccion.titulo, usados))
            hoja.append([reporte.titulo])
            hoja['A1'].font = Font(bold=True, size=14)
            hoja.append([reporte.descripcion])
            hoja.append([f'Generado el {reporte.generado:%d/%m/%Y %H:%M}'])
            hoja.append([])
            hoja.append(seccion.encabezados)
            fila_encabezado = hoja.max_row
            for celda in hoja[fila_encabezado]:
                celda.font = negrita
                celda.fill = relleno
                celda.alignment = Alignment(vertical='center')
            for fila in seccion.filas:
                hoja.append(fila)
            if not seccion.filas:
                hoja.append(['Sin registros.'])
            if seccion.pie:
                hoja.append(seccion.pie)
                for celda in hoja[hoja.max_row]:
                    celda.font = Font(bold=True)
            hoja.freeze_panes = hoja.cell(row=fila_encabezado + 1, column=1)
            # Ancho de columnas según el texto más largo (sin contar el título).
            for indice, _ in enumerate(seccion.encabezados, start=1):
                letra = get_column_letter(indice)
                largo = max((len(_texto(c.value)) for c in hoja[letra][fila_encabezado - 1:]
                             if c.value is not None), default=8)
                hoja.column_dimensions[letra].width = min(max(largo + 2, 10), 50)
        buffer = BytesIO()
        libro.save(buffer)
        return buffer.getvalue()


GENERADORES = {
    'pdf': GeneradorPDF(),
    'excel': GeneradorExcel(),
}
