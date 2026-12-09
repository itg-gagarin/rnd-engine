"""Compare an engine result with a manual costing (owner's request 9 Dec 2026, D-24): where did the engine go wrong?

Inputs: the engine run's final parts (bom_final.json) and MBF (MBF_costing.xlsx), and the manual costing workbook
(R&D's MBF, same 'Tgl - Ket' layout). Output compare.json:
  totals   direct material and selling price, engine vs manual, and every cost-summary line (wood, MDF, ..., packing)
  score    part / size / material agreement (ladder.score, the same pairing as the blind tests)
  parts    every manual line with the engine part paired to it, the fields that differ, and the cost of each side
  missing  manual lines the engine has no part for; extra: engine parts the manual costing does not have
  biggest  the differences that cost the most money, largest first: where to look first
Nothing here changes a rule: lessons go through the rulebook's tiers (ladder.learn) and the holdout gate."""
import json

from . import score as SC
from . import studio as STU
from .run_product import read_totals


def _cost_by_name(costing):
    """material + finishing USD per part line name (a name can repeat: the sums add up)."""
    out = {}
    for ln in (costing or {}).get('lines', []):
        if ln.get('kind') != 'part': continue
        c = (ln.get('material_usd') or 0) + (ln.get('finishing_usd') or 0)
        out[ln['name']] = round(out.get(ln['name'], 0) + c, 4)
    return out


def compare(bom_final, engine_xlsx, manual_xlsx, sheet='Tgl - Ket'):
    theirs = SC.rnd_lines(manual_xlsx, sheet)
    if not theirs:
        raise ValueError(f'no part lines found on sheet "{sheet}" of the manual costing (rows 18-142, names in column B)')
    sc = SC.score(bom_final, theirs)
    ce, cm = STU.costing(engine_xlsx), STU.costing(manual_xlsx)
    te, tm = read_totals(engine_xlsx), read_totals(manual_xlsx, sheet)
    cost_e, cost_m = _cost_by_name(ce), _cost_by_name(cm)
    fields = ('material', 'T', 'W', 'L', 'qty')
    parts, missing = [], []
    for r in sc['rows']:
        diff = [f for f, k in zip(fields, ('mat', 'T', 'W', 'L', 'q')) if r['s'][k] < 1] if r['mine'] else list(fields)
        row = dict(manual=r['rd'], manual_v=r['rd_v'], engine=r['mine'], engine_v=r['my_v'], differs=diff,
                   cost_manual=cost_m.get(r['rd']), cost_engine=cost_e.get(r['mine']) if r['mine'] else None)
        a, b = row['cost_engine'] or 0, row['cost_manual'] or 0
        row['cost_diff'] = round(a - b, 4)
        parts.append(row)
        if not r['mine']: missing.append(row)
    extra = [dict(engine=n, cost_engine=cost_e.get(n)) for n in sc['extra']]
    summ = {}
    for s in (ce or {}).get('summary', []):
        summ.setdefault(s['key'], dict(label=s['label']))['engine'] = s.get('usd')
    for s in (cm or {}).get('summary', []):
        summ.setdefault(s['key'], dict(label=s['label']))['manual'] = s.get('usd')
    for v in summ.values():
        if isinstance(v.get('engine'), (int, float)) and isinstance(v.get('manual'), (int, float)):
            v['diff'] = round(v['engine'] - v['manual'], 4)
    totals = {}
    for k, label in (('dm', 'Direct material'), ('selling', 'Selling price')):
        e, m = te.get(k), tm.get(k)
        totals[k] = dict(label=label, engine=e, manual=m,
                         diff=round(e - m, 4) if isinstance(e, (int, float)) and isinstance(m, (int, float)) else None,
                         diff_pct=round(100 * (e - m) / m, 1) if isinstance(e, (int, float)) and isinstance(m, (int, float)) and m else None)
    biggest = sorted([p for p in parts if p['differs']] + [dict(engine=x['engine'], differs=['not in the manual costing'], cost_diff=x['cost_engine'] or 0) for x in extra],
                     key=lambda p: -abs(p.get('cost_diff') or 0))[:15]
    return dict(totals=totals, summary=summ, score=sc['agg'], parts=parts, missing=missing, extra=extra, biggest=biggest, sheet=sheet)


def write(out_dir, bom_final, engine_xlsx, manual_xlsx, sheet='Tgl - Ket'):
    import os
    c = compare(bom_final, engine_xlsx, manual_xlsx, sheet)
    with open(os.path.join(out_dir, 'compare.json'), 'w', encoding='utf-8') as f: json.dump(c, f, indent=1, default=str)
    return c
