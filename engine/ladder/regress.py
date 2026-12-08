"""Regression check: what does a settings or rule change do to the products we already ran?

  python -m ladder.regress                     run every products/*/product.json into a temp folder and compare with its baseline/
  python -m ladder.regress --settings trial.json   the same, with a trial settings file (nothing is overwritten)
  python -m ladder.regress --only dr1_06261
  python -m ladder.regress --save              make the current results the new baselines (do this only after the change is approved)

Compared per product: blocked or not, stage-4 counts, each part's T / W / L / qty / material and offcut flag, DM and selling price,
and the score against R&D when the product has one. A difference is not wrong by itself: it is what the change does. Write the
decision in docs/DECISIONS.md before saving new baselines. Products marked in_sample are still compared (it is a behaviour check, not a test).
When a product's DWG is not on this computer the run is PARTIAL (no notes, redraw or reconcile) and is compared with baseline_partial/."""
import argparse, glob, json, os, shutil, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
PRODUCTS = os.path.join(HERE, '..', 'products')
KEYS = ('T', 'W', 'L', 'qty', 'mat', 'offcut')


def _parts(bom):
    return {p['id']: (p['name'], {k: p.get(k) for k in KEYS}) for p in bom.get('parts', [])}


def compare(base, cur):
    """base / cur = dict(summary=..., bom=..., score=...). Returns a list of plain-language differences."""
    d = []
    bs, cs = base.get('summary') or {}, cur.get('summary') or {}
    if bool(bs.get('blocked')) != bool(cs.get('blocked')):
        d.append(f"blocked: {bool(bs.get('blocked'))} -> {bool(cs.get('blocked'))} ({(cs.get('blocked') or '')[:160]})")
    s4b, s4c = bs.get('stages', {}).get('4 reconcile', {}), cs.get('stages', {}).get('4 reconcile', {})
    for k in ('clusters', 'unresolved', 'sections_uncovered', 'bolts_drawn'):
        if s4b.get(k) != s4c.get(k): d.append(f'stage 4 {k}: {s4b.get(k)} -> {s4c.get(k)}')
    tb, tc = bs.get('stages', {}).get('5 cost', {}).get('totals', {}), cs.get('stages', {}).get('5 cost', {}).get('totals', {})
    for k in ('dm', 'selling'):
        a, b = tb.get(k), tc.get(k)
        if isinstance(a, (int, float)) and isinstance(b, (int, float)) and abs(a - b) > 0.005:
            d.append(f'{k}: {a:.2f} -> {b:.2f} ({100 * (b - a) / a:+.1f}%)' if a else f'{k}: {a} -> {b}')
    pb, pc = _parts(base.get('bom') or {}), _parts(cur.get('bom') or {})
    for pid in sorted(set(pb) | set(pc)):
        if pid not in pc: d.append(f'part {pid} {pb[pid][0]}: removed'); continue
        if pid not in pb: d.append(f'part {pid} {pc[pid][0]}: added {pc[pid][1]}'); continue
        ch = {k: (pb[pid][1][k], pc[pid][1][k]) for k in KEYS if pb[pid][1][k] != pc[pid][1][k]}
        if ch: d.append(f"part {pid} {pc[pid][0]}: " + ', '.join(f'{k} {a} -> {b}' for k, (a, b) in ch.items()))
    sa, sb = (bs.get('score') or {}).get('agg'), (cs.get('score') or {}).get('agg')
    if sa and sb:
        for k in ('identified', 'mat', 'size', 'part'):
            if abs(sa[k] - sb[k]) > 0.0005: d.append(f'score {k}: {sa[k]:.1%} -> {sb[k]:.1%}')
    return d


def _result(out):
    j = lambda f: json.load(open(os.path.join(out, f))) if os.path.exists(os.path.join(out, f)) else None
    return dict(summary=j('run_summary.json'), bom=j('bom_final.json'), score=j('score.json'))


def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument('--settings'); ap.add_argument('--only'); ap.add_argument('--save', action='store_true')
    a = ap.parse_args(argv)
    from . import run_product as RP
    jobs = sorted(glob.glob(os.path.join(PRODUCTS, '*', 'product.json')))
    if a.only: jobs = [j for j in jobs if os.path.basename(os.path.dirname(j)) == a.only]
    if not jobs: print('No products/*/product.json found.'); return 1
    total = 0
    for jp in jobs:
        name = os.path.basename(os.path.dirname(jp))
        tmp = tempfile.mkdtemp(prefix=f'regress_{name}_')
        job = json.load(open(jp)); job['out'] = tmp
        for k in ('bom', 'views', 'resolutions', 'conv_resolutions', 'dwg', 'settings'):
            if job.get(k) and not os.path.isabs(job[k]): job[k] = os.path.join(os.path.dirname(jp), job[k])
        if job.get('rnd') and not os.path.isabs(job['rnd']['file']): job['rnd'] = dict(job['rnd'], file=os.path.join(os.path.dirname(jp), job['rnd']['file']))
        partial = bool(job.get('dwg')) and not os.path.exists(job['dwg'])
        if partial: job.pop('dwg')          # no DWG here: rules, habits and cost only (stages 0, 3, 4 skipped), compared with a partial baseline
        bdir = os.path.join(os.path.dirname(jp), 'baseline_partial' if partial else 'baseline')
        tj = os.path.join(tmp, 'product.json'); json.dump(job, open(tj, 'w'), indent=1)
        print(f'\n== {name}' + ('  (PARTIAL: DWG not on this computer - rules, habits and cost only)' if partial else ''))
        try:
            RP.run(tj, settings=a.settings, allow_no_dwg=True)
        except Exception as e:
            print(f'   ERROR - {type(e).__name__}: {str(e)[:300]}'); total += 1; continue
        cur = _result(tmp)
        if a.save:
            if os.path.isdir(bdir): shutil.rmtree(bdir)
            os.makedirs(bdir)
            for f in ('run_summary.json', 'run_summary.md', 'bom_final.json', 'score.json', 'changes.json'):
                if os.path.exists(os.path.join(tmp, f)): shutil.copy(os.path.join(tmp, f), bdir)
            print(f'   baseline saved ({bdir})'); continue
        if not os.path.isdir(bdir): print('   no baseline yet - run with --save once the results are approved'); continue
        diff = compare(_result(bdir), cur); total += len(diff)
        print('   no differences' if not diff else '\n'.join('   - ' + x for x in diff))
        print(f'   (this run: {tmp})')
    print(f'\n{total} difference(s) in total.')
    return 0


if __name__ == '__main__':
    sys.exit(main())
