"""Local category totals for a bounded, single-sheet XLSX table. Never run input formulas."""
from collections import defaultdict
from decimal import Decimal
from io import BytesIO
import re
from xml.etree import ElementTree as ET
from zipfile import ZipFile, ZIP_DEFLATED

NS = 'http://schemas.openxmlformats.org/spreadsheetml/2006/main'
REL = 'http://schemas.openxmlformats.org/officeDocument/2006/relationships'
PACKAGE = 'http://schemas.openxmlformats.org/package/2006/relationships'
TYPES = 'http://schemas.openxmlformats.org/package/2006/content-types'
MIME = 'application/vnd.openxmlformats-officedocument.spreadsheetml.'
S = '{' + NS + '}'


def source(raw):
    with ZipFile(BytesIO(raw)) as z:
        entries = z.infolist()
        if (len(entries) > 200 or len(set(z.namelist())) != len(entries)
                or sum(i.file_size for i in entries) > 8_000_000):
            raise ValueError('Use a smaller workbook with unique entries.')

        def xml(name):
            data = z.read(name)
            if b'\x00' in data or b'<!DOCTYPE' in data:
                raise ValueError('Use plain UTF-8 worksheet XML.')
            return ET.fromstring(data.decode('utf-8-sig'))

        sheet, = xml('xl/workbook.xml').findall(f'{S}sheets/{S}sheet')
        link, = [r for r in xml('xl/_rels/workbook.xml.rels')
                 if r.get('Id') == sheet.get('{' + REL + '}id')]
        if (link.get('Target') not in ('/xl/worksheets/sheet1.xml', 'worksheets/sheet1.xml')
                or link.get('TargetMode', 'Internal') != 'Internal'):
            raise ValueError('Use one local worksheet.')
        shared = []
        if 'xl/sharedStrings.xml' in z.namelist():
            shared = [''.join(t.text or '' for t in item.iter(S+'t'))
                      for item in xml('xl/sharedStrings.xml').findall(S+'si')]
        table = xml('xl/worksheets/sheet1.xml').find(S+'sheetData')
        if table is None or not 2 <= len(table) <= 10001:
            raise ValueError('Use a header and 1 to 10,000 rows.')

        def value(cell):
            if cell.find(S+'f') is not None:
                raise ValueError('Supply values instead of formulas.')
            kind = cell.get('t', 'n')
            data = cell.findtext(S+'v', '')
            if kind == 's' and data.isdecimal() and int(data) < len(shared):
                return shared[int(data)]
            if kind == 'inlineStr':
                return ''.join(t.text or '' for t in cell.iter(S+'t'))
            if kind == 'n' and re.fullmatch(r'-?\d{1,12}(?:\.\d{1,6})?', data):
                return Decimal(data)
            raise ValueError('Use plain text labels and numeric amounts.')

        groups = defaultdict(list)
        unit = None
        for n, row in enumerate(table, 1):
            cells = row.findall(S+'c')
            if [c.get('r') for c in cells] != [f'{letter}{n}' for letter in 'ABC']:
                raise ValueError('Use three complete columns: Category, Amount, Unit.')
            category, amount, label = map(value, cells)
            if n == 1:
                if [category, amount, label] != ['Category', 'Amount', 'Unit']:
                    raise ValueError('Expected columns Category, Amount, Unit.')
                continue
            if not isinstance(label, str) or not label.strip() or (unit and label != unit):
                raise ValueError('Which single unit should be used? Supply converted amounts first.')
            if not isinstance(category, str) or not category.strip() or not isinstance(amount, Decimal):
                raise ValueError('Each row needs a category and an amount.')
            if cells[1].get('s', '0') != '0':
                raise ValueError('Use unformatted amounts to rule out dates and percentages.')
            unit = label
            groups[category].append(amount)
        return groups, unit


def workbook(raw):
    groups, unit = source(raw)
    out = BytesIO()
    with ZipFile(out, 'w', ZIP_DEFLATED) as z:
        def put(name, element):
            z.writestr(name, ET.tostring(element, encoding='utf-8', xml_declaration=True))

        types = ET.Element('Types', xmlns=TYPES)
        ET.SubElement(types, 'Default', Extension='rels',
                      ContentType='application/vnd.openxmlformats-package.relationships+xml')
        ET.SubElement(types, 'Override', PartName='/xl/workbook.xml', ContentType=MIME+'sheet.main+xml')
        root = ET.Element('Relationships', xmlns=PACKAGE)
        ET.SubElement(root, 'Relationship', Id='rId1', Type=REL+'/officeDocument', Target='xl/workbook.xml')
        put('_rels/.rels', root)
        links = ET.Element('Relationships', xmlns=PACKAGE)
        book = ET.Element('workbook', {'xmlns': NS, 'xmlns:r': REL})
        sheets = ET.SubElement(book, 'sheets')
        summary = [('Category', 'Total', 'Unit')]
        detail = [('Category', 'Amount', 'Unit')]
        formulas = {}
        for category, amounts in sorted(groups.items()):
            start = len(detail)+1
            detail.extend((category, a, unit) for a in amounts)
            summary.append((category, sum(amounts), unit))
            formulas[len(summary)] = f'SUM(Source!B{start}:B{len(detail)})'
        for i, (name, rows) in enumerate([('Totals', summary), ('Source', detail)], 1):
            path = f'worksheets/sheet{i}.xml'
            ET.SubElement(types, 'Override', PartName='/xl/'+path, ContentType=MIME+'worksheet+xml')
            ET.SubElement(links, 'Relationship', Id=f'rId{i}', Type=REL+'/worksheet', Target=path)
            ET.SubElement(sheets, 'sheet', {'name': name, 'sheetId': str(i), 'r:id': f'rId{i}'})
            sheet = ET.Element('worksheet', xmlns=NS)
            table = ET.SubElement(sheet, 'sheetData')
            for n, values in enumerate(rows, 1):
                row = ET.SubElement(table, 'row', r=str(n))
                for col, v in zip('ABC', values):
                    cell = ET.SubElement(row, 'c', r=f'{col}{n}')
                    if isinstance(v, str):
                        cell.set('t', 'inlineStr')
                        ET.SubElement(ET.SubElement(cell, 'is'), 't').text = v
                    else:
                        if i == 1:
                            ET.SubElement(cell, 'f').text = formulas[n]
                        ET.SubElement(cell, 'v').text = format(v, 'f')
            put('xl/'+path, sheet)
        put('xl/workbook.xml', book)
        put('xl/_rels/workbook.xml.rels', links)
        put('[Content_Types].xml', types)
    return out.getvalue()
