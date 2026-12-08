"""Price book: put a supplier/purchasing price list into the MBF template as a new price month.

Follows the template's own monthly procedure (Master Harga rows 4-8):
  1. new month date in the next empty column of row 10,
  2. copy the previous month's prices,
  3. change only what the price book lists (changed cells: yellow fill + comment with the source cell),
  4. costing date Tgl - Ket!V2 = price book date, so MATCH picks the new month.
Also:
  - finishing rates (Database!E5:J12 has no month dimension) are overwritten and the old rates kept in a comment,
  - FX for the month goes to Master Harga row 12,
  - template fix: Matrix Price panel rows convert IDR boards with $D$5 (the FIRST month's FX) for every month column;
    the copy used for costing is corrected to <own column>$5. With one FX for all months it made no difference;
    with April FX 15,000 vs 17,500 it would understate boards by 14%.
Returns a list of findings (applied / carried / flags) for the report.
"""
import json, datetime, copy
import openpyxl
from openpyxl.comments import Comment
from openpyxl.styles import PatternFill
from openpyxl.worksheet.formula import ArrayFormula
from openpyxl.utils import get_column_letter

YEL = PatternFill('solid', fgColor='FFFF00')


def _norm(s):
    return ' '.join(str(s or '').upper().replace('  ', ' ').split())


def apply(xlsx, book_path):
    book = json.load(open(book_path))
    wb = openpyxl.load_workbook(xlsx)
    mh, mp, db, tk = wb['Master Harga'], wb['Matrix Price'], wb['Database'], wb['Tgl - Ket']
    month = datetime.datetime.fromisoformat(book['month'])
    # 1. next empty month column
    col = 7
    while mh.cell(10, col).value not in (None, ''):
        col += 1
    prev = col - 1
    mh.cell(10, col).value = month
    mh.cell(10, col).number_format = mh.cell(10, prev).number_format
    mh.cell(10, col).comment = Comment(f"Price book: {book['name']}", 'engine')
    # 2. copy previous month
    for r in range(11, mh.max_row + 1):
        v = mh.cell(r, prev).value
        if v not in (None, ''):
            mh.cell(r, col).value = v
            mh.cell(r, col).number_format = mh.cell(r, prev).number_format
    mh.cell(12, col).value = book['fx']
    # 3. overrides
    idx = {_norm(mh.cell(r, 3).value): r for r in range(13, mh.max_row + 1) if mh.cell(r, 3).value}
    applied, missing = [], []
    for name, it in book['items'].items():
        r = idx.get(_norm(name))
        if not r:
            missing.append(name); continue
        old = mh.cell(r, prev).value
        mh.cell(r, col).value = it['value']
        mh.cell(r, col).fill = YEL
        mh.cell(r, col).comment = Comment(f"{it['src']}; previous month {old}", 'engine')
        applied.append(dict(row=r, item=name, old=old, new=it['value'], unit=it['unit'], src=it['src']))
    # 4. finishing rates
    fin_changed = []
    for r in range(5, 13):
        sys_name = db.cell(r, 5).value
        if sys_name in book.get('finishing', {}):
            new = book['finishing'][sys_name]
            old = [db.cell(r, c).value for c in range(6, 11)]
            for i, c in enumerate(range(6, 11)):
                db.cell(r, c).value = new[i]
            db.cell(r, 6).comment = Comment(f"Price book {book['month']}: was {old}", 'engine')
            fin_changed.append(dict(system=sys_name, old=old, new=new))
    # template fix: board FX reference
    fixed = 0
    for r in range(7, 141):
        for c in range(4, 30):
            cell = mp.cell(r, c)
            v = cell.value
            txt = v.text if isinstance(v, ArrayFormula) else v
            if isinstance(txt, str) and '$D$5' in txt:
                L = get_column_letter(c)
                new = txt.replace('$D$5', f'{L}$5')
                if new != txt:
                    cell.value = ArrayFormula(v.ref, new) if isinstance(v, ArrayFormula) else new
                    fixed += 1
    # costing date
    tk['V2'].value = datetime.datetime.fromisoformat(book['costing_date'])
    wb.save(xlsx)
    return dict(column=get_column_letter(col), month=book['month'], fx=book['fx'], applied=applied, missing=missing,
                finishing=fin_changed, fx_fix_cells=fixed, not_in_book=book.get('not_in_book', []), warnings=book.get('warnings', []))
