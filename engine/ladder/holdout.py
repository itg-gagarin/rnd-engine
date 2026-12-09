"""Holdout sets and the merge gate (decision D-14, docs/ARCHITECTURE.md section 9.2).

  python -m ladder.holdout run --set development [--label "pull request 12"] [--settings file] [--llm] [--batch] [--baseline]
  python -m ladder.holdout run --set sealed --milestone "before the decision gate" [--llm]
  python -m ladder.holdout list [--set development]
  python -m ladder.holdout compare --set development --variant llm.effort=low [--variant llm.simple_model=claude-haiku-5-5 ...] [--batch]

Development set: every change to prompts, settings or the rulebook is run on these products and compared with the last
accepted run (the baseline). It passes when (settings section "gate"):
  - the mean part score and the mean size score each fall at most gate.max_mean_drop_points,
  - no single product falls more than gate.max_product_drop_points (part or size),
  - the median Claude cost per product stays within gate.max_cost_usd_per_run (0 = not set: reported, not gated).
Sealed set: run only at milestones (needs --milestone); it is never used to accept or reject one change.

Products are marked on the platform (Product page > Holdout set). Each needs its DWG, parts file, views file and R&D
workbook with the sheet name. Gate runs are not product runs: they never change a product's in-sample flag or blind log.

Needs DATABASE_URL. Prints only counts and mean scores (GitHub logs can be public); per-product results are stored in
the gate_run table and shown on the platform's Blind tests page.
--batch (with --llm): Claude's questions for all products go as one Batch API request (50% price); pass 2 reads the answers
from the cache. A batch can take up to 24 hours."""
import argparse, contextlib, io, json, os, shutil, statistics, subprocess, sys, tempfile

from . import settings as ST
from . import platform_worker as W

FILE_KINDS = ('dwg', 'parts', 'key_numbers', 'views', 'resolutions', 'conv_resolutions', 'rnd_workbook')


def products(conn, holdout_set):
    rows = conn.execute("SELECT id, code, rnd_sheet FROM product WHERE holdout = %s AND deleted_at IS NULL ORDER BY id", (holdout_set,)).fetchall()
    out = []
    for pid, code, sheet in rows:
        files = dict(conn.execute(
            """SELECT DISTINCT ON (kind) kind, id FROM product_file WHERE product_id = %s AND deleted_at IS NULL AND status = 'ready'
                AND kind = ANY(%s) ORDER BY kind, id DESC""", (pid, list(FILE_KINDS))).fetchall())
        missing = ([k for k in ('dwg', 'views', 'rnd_workbook') if k not in files] + ([] if 'parts' in files or 'key_numbers' in files else ['parts file or key numbers'])
                   + ([] if sheet else ['R&D sheet name']))
        out.append(dict(product_id=pid, code=code, files=files, missing=missing))
    return out


def run_one(conn, p, settings_path, gateway):
    """Run the engine for one holdout product; returns its scores and Claude usage. Nothing is written to the product."""
    from . import run_product as RP
    folder = tempfile.mkdtemp(prefix='mbf_gate_')
    try:
        job = W.build_folder(conn, dict(id=None, product_id=p['product_id'], input_files=p['files']), folder)
        before = (gateway.tokens, gateway.cost) if gateway else (0, 0.0)
        with contextlib.redirect_stdout(io.StringIO()):
            S = RP.run(job, settings=settings_path, use_llm=gateway is not None, gateway=gateway)
        agg = (S.get('score') or {}).get('agg') or {}
        price = ((S.get('score') or {}).get('price') or {}).get('selling') or {}
        return dict(product_id=p['product_id'], code=p['code'], blocked=S.get('blocked'),
                    part=round(100 * agg['part'], 1) if 'part' in agg else None, size=round(100 * agg['size'], 1) if 'size' in agg else None,
                    price_diff_pct=price.get('diff_pct'),
                    tokens=(gateway.tokens - before[0]) if gateway else 0, cost_usd=round((gateway.cost - before[1]), 6) if gateway else 0.0)
    except Exception as e:
        return dict(product_id=p['product_id'], code=p['code'], error=f'{type(e).__name__}: {e}'[:300])
    finally:
        shutil.rmtree(folder, ignore_errors=True)


def summarise(results):
    ok = [r for r in results if r.get('part') is not None and r.get('size') is not None]
    return dict(n=len(results), scored=len(ok),
                mean_part=round(statistics.mean(r['part'] for r in ok), 2) if ok else None,
                mean_size=round(statistics.mean(r['size'] for r in ok), 2) if ok else None,
                median_cost_usd=round(statistics.median(r.get('cost_usd') or 0 for r in ok), 6) if ok else None)


def verdict(results, baseline, gate=None):
    """Compare a gate run with the baseline. Returns (status, lines): status passed | failed | error | baseline."""
    gate = gate or {k: ST.get('gate', k) for k in ('max_mean_drop_points', 'max_product_drop_points', 'max_cost_usd_per_run')}
    s = summarise(results)
    lines = []
    bad = [r for r in results if r.get('error') or r.get('part') is None]
    if bad:
        lines.append(f'{len(bad)} of {len(results)} products could not be scored (error, blocked or no R&D score): the gate cannot judge')
        return 'error', lines
    if not results:
        return 'error', ['the set has no products']
    if baseline is None:
        return 'baseline', [f'no baseline yet: this run becomes the baseline (mean part {s["mean_part"]}, mean size {s["mean_size"]})']
    b = summarise(baseline)
    failed = False
    for k, name in (('mean_part', 'mean part score'), ('mean_size', 'mean size score')):
        drop = round(b[k] - s[k], 2)
        ok = drop <= gate['max_mean_drop_points']
        failed |= not ok
        lines.append(f"{'ok  ' if ok else 'FAIL'} {name}: {b[k]} -> {s[k]} (change {s[k] - b[k]:+.1f}, allowed fall {gate['max_mean_drop_points']})")
    old = {r['product_id']: r for r in baseline}
    worst = 0.0
    for r in results:
        o = old.get(r['product_id'])
        if not o or o.get('part') is None: continue
        worst = max(worst, o['part'] - r['part'], o['size'] - r['size'])
    ok = worst <= gate['max_product_drop_points']
    failed |= not ok
    lines.append(f"{'ok  ' if ok else 'FAIL'} largest fall of one product: {round(worst, 1)} points (allowed {gate['max_product_drop_points']})")
    cap = gate['max_cost_usd_per_run']
    if cap:
        ok = (s['median_cost_usd'] or 0) <= cap
        failed |= not ok
        lines.append(f"{'ok  ' if ok else 'FAIL'} median Claude cost per product: {s['median_cost_usd']} USD (allowed {cap})")
    else:
        lines.append(f"info median Claude cost per product: {s['median_cost_usd']} USD (no cost limit set: gate.max_cost_usd_per_run = 0)")
    return ('failed' if failed else 'passed'), lines


def baseline_of(conn, holdout_set):
    # Only runs marked 'baseline' are references: the first run of a set, and main after each merge (--baseline).
    # A pull request that passed but was not merged must never become the reference.
    r = conn.execute("""SELECT id, results FROM gate_run WHERE holdout_set = %s AND status = 'baseline' AND deleted_at IS NULL
                         ORDER BY id DESC LIMIT 1""", (holdout_set,)).fetchone()
    return (r[0], r[1]['products']) if r else (None, None)


def git_ref():
    if os.environ.get('GITHUB_SHA'): return os.environ['GITHUB_SHA'][:12]
    try:
        return subprocess.run(['git', 'rev-parse', '--short=12', 'HEAD'], capture_output=True, text=True, timeout=10).stdout.strip() or None
    except Exception:
        return None


def run_gate(conn, holdout_set, label, settings_path=None, use_llm=False, batch=False, make_baseline=False, client=None, poll_s=60):
    from .gateway import DbStore, Gateway
    settings_path = settings_path or ST.DEFAULT_PATH
    ST.use(settings_path)
    gid = conn.execute("INSERT INTO gate_run (holdout_set, label, git_ref, status) VALUES (%s, %s, %s, 'running') RETURNING id",
                       (holdout_set, label, git_ref())).fetchone()[0]
    store = DbStore(conn, run_id=None, gate_run_id=gid)
    ps = products(conn, holdout_set)
    missing = [p for p in ps if p['missing']]
    if missing:
        results = [dict(product_id=p['product_id'], code=p['code'], error='missing: ' + ', '.join(p['missing'])) for p in missing]
    else:
        gw = Gateway(store=store, client=client) if use_llm else None
        if gw is not None and batch:
            gw.mode = 'collect'
            for p in ps: run_one(conn, p, settings_path, gw)        # pass 1: collect every question
            bid = gw.submit_batch()
            if bid: gw.collect_batch(bid, poll_s=poll_s)
            gw.mode = 'live'; gw.tokens = gw.cost = 0
            # the batch calls are already logged with their cost; pass 2 answers from the cache
        results = [run_one(conn, p, settings_path, gw) for p in ps]
        if gw is not None and batch:
            batch_cost = conn.execute('SELECT coalesce(sum(cost_usd), 0) FROM llm_call WHERE gate_run_id = %s AND batch', (gid,)).fetchone()[0]
            for r in results: r['cost_usd'] = round(float(batch_cost) / max(1, len(results)), 6)
    base_id, base = baseline_of(conn, holdout_set)
    status, lines = verdict(results, None if make_baseline else base)
    if make_baseline and status != 'error': status, lines = 'baseline', [f'marked as the new baseline by request'] + lines
    s = summarise(results)
    conn.execute("""UPDATE gate_run SET status = %s, baseline_id = %s, results = %s, mean_part = %s, mean_size = %s, median_cost_usd = %s, note = %s
                    WHERE id = %s""", (status, None if make_baseline else base_id, json.dumps(dict(products=results, verdict=lines, summary=s)),
                                       s['mean_part'], s['mean_size'], s['median_cost_usd'], '\n'.join(lines)[:2000], gid))
    return dict(id=gid, status=status, lines=lines, summary=s)


def trial_settings(base_path, assignments):
    """A temporary settings file: the base file with section.key=value overrides, checked like any settings file."""
    with open(base_path, encoding='utf-8') as f: d = json.load(f)
    for a in assignments:
        if '=' not in a or '.' not in a.split('=', 1)[0]: raise ValueError(f'variant {a!r} must look like section.key=value')
        name, raw = a.split('=', 1); sec, key = name.split('.', 1)
        try: val = json.loads(raw)
        except json.JSONDecodeError: val = raw
        d.setdefault(sec, {})[key] = val
    errs = ST.validate(d)
    if errs: raise ValueError('; '.join(errs))
    fd, path = tempfile.mkstemp(prefix='mbf_trial_', suffix='.json')
    with os.fdopen(fd, 'w', encoding='utf-8') as f: json.dump(d, f)
    return path


def compare(conn, holdout_set, variants, base_settings=None, batch=False, client=None, poll_s=60):
    """Slice E6: run each variant (one or more comma-separated overrides) on the set with Claude switched on, and report score and
    cost against the baseline. Trial runs are labelled 'trial: ...' and never become the baseline."""
    base_settings = base_settings or ST.DEFAULT_PATH
    rows = []
    for v in variants:
        path = trial_settings(base_settings, [x.strip() for x in v.split(',') if x.strip()])
        try:
            r = run_gate(conn, holdout_set, f'trial: {v}', path, use_llm=True, batch=batch, client=client, poll_s=poll_s)
        finally:
            os.remove(path)
        if r['status'] == 'baseline':      # no baseline existed: a trial must not become one
            conn.execute("UPDATE gate_run SET status = 'passed', note = 'trial run with no baseline to compare with' WHERE id = %s", (r['id'],))
            r['status'] = 'no baseline'
        rows.append(dict(variant=v, **r))
    return rows


def report(r, holdout_set):
    """Counts and means only: safe for a public log."""
    s = r['summary']
    text = [f"holdout gate {r['id']} ({holdout_set} set): {r['status'].upper()}",
            f"products {s['n']}, scored {s['scored']}, mean part {s['mean_part']}, mean size {s['mean_size']}"] + r['lines']
    print('\n'.join(text))
    if os.environ.get('GITHUB_STEP_SUMMARY'):
        with open(os.environ['GITHUB_STEP_SUMMARY'], 'a', encoding='utf-8') as f:
            f.write('### Holdout gate\n\n' + '\n'.join(f'- {t}' for t in text) + '\n')


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest='cmd', required=True)
    r = sub.add_parser('run')
    r.add_argument('--set', required=True, choices=['development', 'sealed'])
    r.add_argument('--label', default='manual run'); r.add_argument('--settings'); r.add_argument('--milestone')
    r.add_argument('--llm', action='store_true'); r.add_argument('--batch', action='store_true'); r.add_argument('--baseline', action='store_true')
    l = sub.add_parser('list'); l.add_argument('--set', choices=['development', 'sealed'])
    c = sub.add_parser('compare')
    c.add_argument('--set', default='development', choices=['development'])
    c.add_argument('--variant', action='append', required=True, help='section.key=value[,section.key=value]; repeat for more variants')
    c.add_argument('--settings'); c.add_argument('--batch', action='store_true')
    a = ap.parse_args(argv)
    conn = W.connect()
    if a.cmd == 'list':
        q = 'SELECT id, holdout_set, label, status, mean_part, mean_size, median_cost_usd, created_at FROM gate_run WHERE deleted_at IS NULL'
        rows = conn.execute(q + (' AND holdout_set = %s' if a.set else '') + ' ORDER BY id DESC LIMIT 30', ((a.set,) if a.set else ())).fetchall()
        for row in rows: print(' | '.join(str(x) for x in row))
        return 0
    if a.cmd == 'compare':
        rows = compare(conn, a.set, a.variant, a.settings, batch=a.batch)
        print('variant | result | mean part | mean size | median Claude cost per product (USD)')
        for r in rows:
            s = r['summary']; print(f"{r['variant']} | {r['status']} | {s['mean_part']} | {s['mean_size']} | {s['median_cost_usd']}")
            for line in r['lines']: print('   ' + line)
        return 0
    if a.set == 'sealed' and not a.milestone:
        print('The sealed set runs only at milestones: give --milestone "why now" (it is never used to accept one change).')
        return 2
    label = f'milestone: {a.milestone}' if a.set == 'sealed' else a.label
    res = run_gate(conn, a.set, label, a.settings, use_llm=a.llm, batch=a.batch, make_baseline=a.baseline)
    report(res, a.set)
    return {'passed': 0, 'baseline': 0, 'failed': 1}.get(res['status'], 2)


if __name__ == '__main__':
    sys.exit(main())
