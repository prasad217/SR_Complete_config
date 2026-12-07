"""Question workbook reports and safe, literal-cell spreadsheet exports."""
import csv
import io
import json
import zipfile
from xml.sax.saxutils import escape, quoteattr

from catalog import Problem
from question_capabilities import registry
from question_import import cell_address

CSV_REPORTS = {
    'complete': None,
    'successful': {'CREATED_FULLY_VERIFIED', 'CREATED_TEXT_VERIFIED'},
    'failed': {'VALIDATION_FAILED', 'API_REJECTED', 'FAILED_PRE_SAVE'},
    'review-required': {'VALIDATION_FAILED'},
    'existing': {'EXISTING_FULL_MATCH', 'EXISTING_TEXT_MATCH'},
    'duplicate-conflicts': {'CONFLICT'},
    'unconfirmed': {'SAVE_UNCONFIRMED','SKIPPED_UNCONFIRMED'},
}

def csv_field(value):
    if isinstance(value, (dict,list)):
        value = json.dumps(value, ensure_ascii=False)
    text = str(value) if value is not None else ''
    if text.lstrip().startswith(('=', '+', '-', '@')) or text.startswith(('\r', '\t', '\n')):
        return "'" + text
    return text

def literal_xlsx(sheets):
    """Write inline strings, including formula-like text, with no executable cells."""
    sheet_ns = 'http://schemas.openxmlformats.org/spreadsheetml/2006/main'
    relation_ns = 'http://schemas.openxmlformats.org/officeDocument/2006/relationships'
    package_ns = 'http://schemas.openxmlformats.org/package/2006/relationships'
    type_ns = 'http://schemas.openxmlformats.org/package/2006/content-types'
    result = io.BytesIO()
    with zipfile.ZipFile(result, 'w', zipfile.ZIP_DEFLATED) as book:
        overrides = ''.join(f'<Override PartName="/xl/worksheets/sheet{i}.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
                            for i in range(1, len(sheets)+1))
        book.writestr('[Content_Types].xml', f'<Types xmlns="{type_ns}"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>{overrides}</Types>')
        book.writestr('_rels/.rels', f'<Relationships xmlns="{package_ns}"><Relationship Id="rId1" Type="{relation_ns}/officeDocument" Target="xl/workbook.xml"/></Relationships>')
        relations = []
        sheet_nodes = []
        for i, (name, rows) in enumerate(sheets, 1):
            relations.append(f'<Relationship Id="rId{i}" Type="{relation_ns}/worksheet" Target="worksheets/sheet{i}.xml"/>')
            sheet_nodes.append(f'<sheet name={quoteattr(name)} sheetId="{i}" r:id="rId{i}"/>')
            body = []
            for number, row in enumerate(rows, 1):
                cells = []
                for column, value in enumerate(row):
                    raw = str(value if value is not None else '')
                    raw = ''.join(c for c in raw if c in '\r\n\t' or 32 <= ord(c) <= 0xd7ff or
                                  0xe000 <= ord(c) <= 0xfffd or ord(c) >= 0x10000)
                    value = escape(raw)
                    cells.append(f'<c r="{cell_address(column, number)}" t="inlineStr"><is><t xml:space="preserve">{value}</t></is></c>')
                body.append(f'<row r="{number}">{"".join(cells)}</row>')
            book.writestr(f'xl/worksheets/sheet{i}.xml', f'<worksheet xmlns="{sheet_ns}"><sheetData>{"".join(body)}</sheetData></worksheet>')
        book.writestr('xl/_rels/workbook.xml.rels', f'<Relationships xmlns="{package_ns}">{"".join(relations)}</Relationships>')
        book.writestr('xl/workbook.xml', f'<workbook xmlns="{sheet_ns}" xmlns:r="{relation_ns}"><sheets>{"".join(sheet_nodes)}</sheets></workbook>')
    return result.getvalue()

def corrected_workbook(review):
    header = ['Question Name', 'Question Text', 'Question Type', 'Input Size', 'Selection Type',
              'Values', 'Diversity Question?', 'Currency', 'Question Category', 'Scope',
              'Decision', 'Required', 'Question Set', 'Original Worksheet', 'Original Row',
              'Original Source Index', 'Review Status']
    sheets = {'library': [header], 'job_specific': [header]}
    for row in review['rows']:
        q = row['question']
        source = {**row['sourceValues'], **row['corrections']}
        review_required = row['status'] == 'NEEDS_REVIEW'
        sheets[q['scope']].append([
            q['title'], q['question'], q['type'] or source.get('type',''), q['inputSize'], q['selectionType'],
            source.get('answers', '') if review_required else json.dumps(q['answers'],ensure_ascii=False) if q['answers'] else '',
            source.get('diversity','') if review_required else 'Yes' if q['diversity'] else 'No',
            q['currency'], q['category'], q['scope'], row['decision'], 'Yes' if q['required'] else 'No',
            q['questionSet'], row['sheet'], row['row'], row['sourceIndex'], row['status'],
        ])
    return literal_xlsx([('Screening Questions', sheets['library']), ('Job Specific Questions', sheets['job_specific'])])

def export(snapshot, kind):
    review = snapshot.get('review')
    if kind == 'api-evidence':
        return 'question-api-evidence.json', 'application/json', registry()
    if kind == 'unsupported':
        return 'question-unsupported-capabilities.json', 'application/json', [
            op for op in registry()['operations'] if op['availability'] in ('BLOCKED','UNVERIFIED_FOR_INTEGRATION')]
    if kind == 'summary':
        return 'question-batch-summary.json', 'application/json', {
            k: v for k,v in snapshot.items() if k not in ('review','results')}
    if kind == 'corrected':
        return 'question-corrected-workbook.xlsx', 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet', corrected_workbook(review)
    if kind not in CSV_REPORTS and kind != 'answer-resolution':
        raise Problem('Unknown report.', 404)
    output = io.StringIO(newline='')
    writer = csv.writer(output)
    writer.writerow(['Environment','Sheet','Excel row','Source index','Scope','Title','Normalized question','Status',
                     'Diagnostics','Raw configuration','Answer provenance','Record ID','API status','Attempts','Verification evidence'])
    results = {row['index']:row for row in snapshot.get('results', [])}
    for row in review['rows']:
        result = results.get(row['index'],{})
        status = result.get('status') or row['status']
        selected = CSV_REPORTS.get(kind)
        if selected and status not in selected and not (kind in ('review-required','failed') and status == 'NEEDS_REVIEW'):
            continue
        writer.writerow([csv_field(value) for value in (
            snapshot.get('environment','PREVIEW'), row['sheet'], row['row'], row['sourceIndex'], row['scope'],
            row['question']['title'], row['question'], status, result.get('diagnosis') or row['diagnostics'],
            row['sourceValues'], row['answerProvenance'], result.get('recordId'), result.get('apiStatus'),
            result.get('attempts'), result.get('evidence'))])
    return f'question-{kind}.csv', 'text/csv', output.getvalue()
