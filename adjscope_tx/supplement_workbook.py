"""Render the CSV section frames with CMPB workbook presentation text."""
from collections import defaultdict
import json
import math
from pathlib import Path
from textwrap import wrap as wrap_text

import numpy as np
import pandas as pd


FILENAME = 'Supplementary_Tables.xlsx'
CATALOGUE_WIDTHS = (11, 12, 12, 11, 11, 78)
HEADER_FILL = 'FFE8F1F7'
HEADER_INK = 'FF244259'
TITLES = (
    'Resources and eligibility', 'Human discovery-associated coefficients', 'Human threshold transitions',
    'Paired coefficient changes', 'Age and quality diagnostics', 'Quality-model variants',
    'Human design diagnostics', 'Astrocyte candidate estimates', 'Supplementary resource focal estimates',
    'Cognition associations', 'Cell-class and mixture checks', 'Mouse model summaries',
    'Mouse consistency and examples', 'Mouse precision decomposition', 'Cage variance and precision',
    'Design-based prediction of precision costs', 'Five-model grouped-data simulation', 'Supplementary simulations',
    'Cage allocation geometry', 'Paired-test and count-pipeline calibration', 'Design-geometry benchmark',
    'Complete count calibration of paired differences', 'Weight and response controls and variance geometry',
)
NOTES = {
    'S11.1': ('Ast\u2013Oli and Ast\u2013Opc each used 19 matched donors (9 AD, 10 controls).',
              'Ast\u2013Oli and Ast\u2013Opc each include 9 AD and 10 control donors (19 matched donors per comparison).'),
    'S13.1': ('Counts use a single joint BH family: six specifications \u00d7 two models (baseline and cage fixed '
              'effects) \u00d7 237 planned genes = 2,844.',
              'joint BH family = six specifications \u00d7 two models \u00d7 237 planned genes (2,844 tests).'),
    'S14.4': ('significant_method_family: 1,422 tests per model across six specifications; significant_spec_family: '
              '237 tests per model and specification.',
              'BH correction covers 1,422 planned tests per model or 237 per model and specification.'),
}

CATALOGUE_GUIDE = ('Primary human panel results: S2\u2013S4. Example genes (selected after inspection; descriptive): '
                   'S8, S9.4 and S13.4. '
                   'See Scope for each testing family.')
EXAMPLE_SCOPES = {
    'S8.1': 'Post hoc examples: GFAP, GSDMD and IGFBP5 across the designated supplementary astrocyte and comparator fits. BH columns retain their stated families.',
    'S8.2': 'SEA-AD: three post hoc example genes by three contrasts and two fits (18 rows). Joint q values use 17,064 planned positions, not these 18 rows. Fig. S2.',
    'S8.3': 'Three selected genes in the supplementary all-donor astrocyte comparison. The three-gene and panel-wide adjustments have different denominators.',
    'S9.3': 'Definitions of the raw p values and BH families used for the supplementary gene examples in S9.4.',
    'S9.4': 'Post hoc examples: three genes across twelve designated comparisons (36 planned positions, four unavailable). Read each q value with the family defined in S9.3.',
    'S13.2': 'Additional EMP3 example across human and mouse fits. Read each row with its species, contrast and correction family.',
    'S13.3': 'All 138 ortholog-mapped panel genes testable across the 18 mouse specifications; the gene-wise counts are not restricted to the illustrative genes. Fig. S3a.',
    'S13.4': 'Mouse estimates for post hoc examples selected after the model-consistency analysis. Selection did not define the panel-wide testing family.',
    'S20.5': 'General fixed-design grid, including six degenerate designs. Fig. S9 uses all 30 estimable matched-Gaussian designs for the paired and covariance-omitted comparison.',
    'S21.7': 'All 32 held-out design-scenario pairs. The empirical FDR, two-sided Monte Carlo interval and one-sided screening upper bound are distinct quantities. Fig. S20.',
}

# These sections display the original source's logical labels as Excel text.
_TEXT_FLAGS = frozenset(('S2.1','S3.2','S8.1','S8.3','S9.4','S11.1','S11.6',
                         'S13.2','S18.2','S19.1','S19.2','S19.4','S19.5'))
_UPPER_FLAGS = frozenset(('S6.5','S12.3','S12.9'))
_MIXED_NUMBERS = {'S17.7':'value','S20.2':'value','S20.3':'value','S20.7':'value','S19.6':'sample'}


def workbook_value(key, column, value):
    value = value.item() if isinstance(value, np.generic) else value
    if isinstance(value, bool):
        if key in _UPPER_FLAGS:
            return str(value).upper()
        if key in _TEXT_FLAGS:
            return str(value)
    if isinstance(value, str) and column == _MIXED_NUMBERS.get(key) and value and value[0] in '-0123456789':
        try:
            number = json.loads(value)
        except ValueError:
            return value
        # Preserve compound labels, padded identifiers and integers Excel cannot store exactly.
        if type(number) is int and abs(number) < 10**15:
            return number
        if type(number) is float and math.isfinite(number):
            return number
    return value


def section_scope(entry, frame):
    key, scope = entry['id'], entry['scope']
    if key in NOTES:
        return scope + ' ' + NOTES[key][0]
    if key == 'S22.1' and len(frame) == 96 and frame.scenario.nunique() == 24 and frame.datasets.eq(1000).all():
        return 'All 24 count-grid scenarios, two weight policies and two tests; 1,000 datasets per scenario.'
    if key == 'S23.1' and len(frame) == 72 and frame.scenario.nunique() == 6 and frame.datasets.eq(500).all():
        return 'All six targeted scenarios, six arms and two tests; 500 datasets per scenario.'
    if key == 'S23.2' and len(frame) and np.allclose(frame.cutoff, .05/3000, rtol=1e-12, atol=0):
        return 'All arm-test marginal tail summaries at 0.05/3000; rates use available tests.'
    return scope


def fit_wrapped_rows(sheet, text_cells, widths):
    for cell in text_cells:
        capacity = widths[cell.column] - 2
        value = cell.value
        if len(value) <= capacity and '\n' not in value:
            continue
        lines = sum(max(1, len(wrap_text(line, capacity, break_on_hyphens=False)))
                    for line in value.split('\n'))
        if lines > 1:
            row = sheet.row_dimensions[cell.row]
            row.height = max(row.height or 18, min(409, 4 + 13 * lines))


def write_workbook(path, sections, entries, *, recorded_evidence=False):
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.utils import get_column_letter

    text = json.loads(Path(__file__).with_name('cmpb_workbook_text.json').read_text(encoding='utf-8'))
    # Submission scope notes can refer to counts observed in the recorded fits.
    scopes = text['recorded_scopes'] if recorded_evidence else {}
    wb = Workbook()
    cat = wb.active
    cat.title = 'Catalogue'
    body = Font(name='Arial', size=10)
    bold = Font(name='Arial', size=10, bold=True)
    heading = Font(name='Arial', size=14, bold=True)
    column_font = Font(name='Arial', size=10, bold=True, color=HEADER_INK)
    column_fill = PatternFill(fill_type='solid', fgColor=HEADER_FILL)
    wrap = Alignment(vertical='center', wrap_text=True)
    align = Alignment(vertical='center')
    text_cells = defaultdict(list)
    widths = {cat.title: dict(enumerate(CATALOGUE_WIDTHS, 1))}
    cat.sheet_format.defaultRowHeight = 18
    cat.sheet_view.showGridLines = False
    cat['A1'] = 'Supplementary Tables S1\u2013S23'
    cat['A1'].font = heading
    cat.row_dimensions[1].height = 26
    cat.append([])
    cat['A2'] = CATALOGUE_GUIDE
    cat['A2'].font = body
    cat.append(('Section', 'Worksheet', 'Header row', 'Records', 'Columns', 'Scope'))
    for c in cat[3]:
        c.font, c.fill, c.alignment = column_font, column_fill, align
    cat.row_dimensions[3].height = 23
    cat.freeze_panes = 'A4'
    next_row = {}
    for n, title in enumerate(TITLES, 1):
        sheet = wb.create_sheet(f'S{n:02d}')
        widths[sheet.title] = {}
        sheet.sheet_format.defaultRowHeight = 18
        sheet.sheet_view.showGridLines = False
        sheet['A1'] = f'Table S{n} {title}'
        sheet['A1'].font = heading
        sheet.row_dimensions[1].height = 26
        sheet['A2'] = ('Blank numeric cells represent unavailable values.' if n < 22 else
                       'Rates are proportions; all paired differences are null. Planned and retained families are separate.')
        sheet['A2'].font = body
        sheet.freeze_panes = 'C6'
        next_row[sheet.title] = 4
    for entry in sorted(entries, key=lambda e: tuple(map(int, e['id'][1:].split('.')))):
        key = entry['id']
        f = sections[key]
        # The planned gene count is needed by the plots, but is not a column of manuscript Table S22.1.
        if key == 'S22.1':
            f = f.drop(columns='genes')
        sh = wb[f"S{int(key[1:].split('.')[0]):02d}"]
        sheet_widths = widths[sh.title]
        start = next_row[sh.title]
        sh.cell(start, 1, key).font = bold
        if key in NOTES:
            sh['A3'] = key + ': ' + NOTES[key][1]
            sh['A3'].font = body
        labels = text['cell_labels'].get(key, {})
        for j, col in enumerate(f.columns, 1):
            c = sh.cell(start+1, j, col)
            c.font, c.fill, c.alignment = column_font, column_fill, wrap
            text_cells[sh.title].append(c)
            sheet_widths[j] = max(sheet_widths.get(j, 13), min(23, len(col) + 3))
        sh.row_dimensions[start+1].height = 23
        for i, row in enumerate(f.itertuples(index=False, name=None), start+2):
            for j, v in enumerate(row, 1):
                if pd.isna(v):
                    continue
                column = f.columns[j-1]
                displayed = workbook_value(key, column, v)
                if isinstance(displayed, str) and column in labels:
                    displayed = labels[column].get(displayed, displayed)
                c = sh.cell(i, j, displayed)
                c.font = body
                if isinstance(displayed, str):
                    c.data_type = 's'
                    c.alignment = wrap
                    text_cells[sh.title].append(c)
                    sheet_widths[j] = max(sheet_widths[j], min(42, len(displayed) + 3))
                else:
                    c.alignment = align
                if key == 'S11.7' and j == 5:
                    c.number_format = '0.00%'
        scope = scopes[key] if key in scopes else EXAMPLE_SCOPES.get(key, section_scope(entry, f))
        cat.append((key, sh.title, start+1, len(f), len(f.columns), scope))
        for c in cat[cat.max_row]:
            c.font, c.alignment = body, align
        c = cat.cell(cat.max_row, 6)
        c.alignment = wrap
        text_cells[cat.title].append(c)
        next_row[sh.title] = start + len(f) + 4
    cat.auto_filter.ref = f'A3:F{cat.max_row}'
    for sheet in wb:
        sheet_widths = widths[sheet.title]
        for j, width in sheet_widths.items():
            sheet.column_dimensions[get_column_letter(j)].width = width
        fit_wrapped_rows(sheet, text_cells[sheet.title], sheet_widths)
    wb.save(path)
    wb.close()
