"""Platform worker: runs the engine for runs queued on the platform (docs/ARCHITECTURE.md, decision D-09).

  python -m ladder.platform_worker --run-id 12     run one queued run (what the GitHub Actions workflow does)
  python -m ladder.platform_worker --poll          keep taking queued runs, oldest first (a computer as the worker)
  python -m ladder.platform_worker --poll --once   take at most one queued run, then stop

Needs DATABASE_URL (the platform's database; a role that may read products and files and write runs and files).

What it does for one run
  1. claims the run (queued -> running), so two workers never run the same one
  2. rebuilds the product folder from the database: the exact files the run recorded (input_files), checked by sha256
  3. runs the engine (ladder.run_product) with the product's buyer table and price book, standards from this checkout
  4. stores the summary, the block reason or the error, the engine's messages, and the output files
  5. clears the output files of runs older than the newest 3 for the product (D-12; summaries stay)

What it prints
  Only the run id and the final status. Product names, notes from the drawing and prices go to the database, never to
  stdout, because GitHub Actions logs can be read by anyone who can see the repository."""
import argparse, contextlib, hashlib, io, json, os, shutil, socket, sys, tempfile, time, traceback

PART_SIZE = 3 * 1024 * 1024          # same as server/files.ts
KEEP_RUNS_WITH_OUTPUTS = 3           # D-12
CONTENT_TYPES = {'.xlsx': 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet', '.png': 'image/png', '.json': 'application/json',
                 '.md': 'text/markdown', '.dxf': 'image/vnd.dxf', '.csv': 'text/csv'}
INPUT_NAMES = {'parts': 'parts.json', 'views': 'views.json', 'resolutions': 'resolutions.json', 'conv_resolutions': 'conv_resolutions.json',
               'key_numbers': 'key_numbers.json'}


def connect():
    import psycopg
    from .llm import load_env
    load_env()
    url = os.environ.get('DATABASE_URL', '').strip()
    if not url: raise SystemExit('DATABASE_URL is not set (the platform database).')
    return psycopg.connect(url, autocommit=True)


def claim(conn, run_id=None, worker='worker'):
    """queued -> running, atomically. Returns the run row or None when there is nothing (left) to do."""
    with conn.transaction():
        row = conn.execute(
            """UPDATE run SET status = 'running', started_at = now(), worker = %s
                WHERE id = (SELECT id FROM run WHERE status = 'queued' AND deleted_at IS NULL AND (%s::bigint IS NULL OR id = %s::bigint)
                            ORDER BY id FOR UPDATE SKIP LOCKED LIMIT 1)
            RETURNING id, product_id, until_stage, input_files, created_by, use_llm""", (worker, run_id, run_id)).fetchone()
    if not row: return None
    return dict(zip(('id', 'product_id', 'until', 'input_files', 'created_by', 'use_llm'), row))


def fetch_file(conn, file_id):
    meta = conn.execute('SELECT file_name, sha256, part_count FROM product_file WHERE id = %s AND status = %s', (file_id, 'ready')).fetchone()
    if not meta: raise RuntimeError(f'input file {file_id} is no longer available (deleted?)')
    parts = conn.execute('SELECT idx, content FROM file_part WHERE file_id = %s ORDER BY idx', (file_id,)).fetchall()
    data = b''.join(bytes(p[1]) for p in parts)
    if len(parts) != meta[2] or hashlib.sha256(data).hexdigest() != meta[1]:
        raise RuntimeError(f'input file {file_id} is damaged in the database (pieces or checksum do not match)')
    return meta[0], data


def build_folder(conn, run, folder):
    """Write product.json and the run's input files into folder. Returns the path of product.json."""
    p = conn.execute('SELECT code, name, buyer_table, price_book, in_sample, rnd_sheet, buyer FROM product WHERE id = %s', (run['product_id'],)).fetchone()
    code, name, buyer_table, price_book, in_sample, rnd_sheet, buyer = p
    job = dict(name=f'{code} {name}', buyer_table=buyer_table, price_book=price_book, in_sample=bool(in_sample), out='out',
               buyer=buyer or None)          # the drafter (D-20) prefers patterns of the same buyer
    pred = conn.execute('SELECT identified, mat, size, part, price_pct, locked_at FROM prediction WHERE product_id = %s AND deleted_at IS NULL',
                        (run['product_id'],)).fetchone()
    if pred:
        job['prediction'] = dict(zip(('identified', 'mat', 'size', 'part', 'price_pct'), (float(x) for x in pred[:5])))
    for kind, fid in (run['input_files'] or {}).items():
        fname, data = fetch_file(conn, fid)
        if kind == 'dwg':
            os.makedirs(os.path.join(folder, 'dwg'), exist_ok=True)
            rel = os.path.join('dwg', os.path.basename(fname) or 'drawing.dwg')
            job['dwg'] = rel
        elif kind == 'rnd_workbook':
            os.makedirs(os.path.join(folder, 'rnd'), exist_ok=True)
            rel = os.path.join('rnd', os.path.basename(fname) or 'rnd.xlsx')
            job['rnd'] = dict(file=rel, sheet=rnd_sheet)
            # blind = R&D's sheet is scored for the first time, against a prediction locked before it was uploaded
            job['_blind'] = bool(not in_sample and pred and pred[5] is not None)
        elif kind in INPUT_NAMES:
            rel = INPUT_NAMES[kind]
            job['bom' if kind == 'parts' else kind] = rel
        else:
            continue
        with open(os.path.join(folder, rel), 'wb') as f: f.write(data)
    path = os.path.join(folder, 'product.json')
    run['blind'] = job.pop('_blind', None)
    with open(path, 'w', encoding='utf-8') as f: json.dump({k: v for k, v in job.items() if v is not None}, f, indent=1)
    return path


def output_files(out):
    """Files worth keeping: the top of out/, plus the inventory, stage-4 data and decoded pictures from out/work."""
    keep = [(f, os.path.join(out, f)) for f in sorted(os.listdir(out)) if os.path.isfile(os.path.join(out, f))]
    work = os.path.join(out, 'work')
    for f in ['inventory.json', 'stage4.json', 'entities.json'] + sorted(x for x in os.listdir(work) if x.startswith('sheet_') and x.endswith('.png')) if os.path.isdir(work) else []:
        if os.path.exists(os.path.join(work, f)): keep.append((f'work/{f}', os.path.join(work, f)))
    img = os.path.join(work, 'img')
    if os.path.isdir(img):
        keep += [(f'work/img/{f}', os.path.join(img, f)) for f in sorted(os.listdir(img)) if f.lower().endswith('.png')]
    return keep


def store_file(conn, run, name, data):
    sha = hashlib.sha256(data).hexdigest()
    n = max(1, -(-len(data) // PART_SIZE))
    ctype = CONTENT_TYPES.get(os.path.splitext(name)[1].lower(), 'application/octet-stream')
    with conn.transaction():
        fid = conn.execute(
            """INSERT INTO product_file (product_id, run_id, kind, file_name, content_type, size_bytes, sha256, part_size, part_count, status, created_by, updated_by)
               VALUES (%s, %s, 'output', %s, %s, %s, %s, %s, %s, 'ready', %s, %s) RETURNING id""",
            (run['product_id'], run['id'], name, ctype, max(1, len(data)), sha, PART_SIZE, n, run['created_by'], run['created_by'])).fetchone()[0]
        for i in range(n):
            conn.execute('INSERT INTO file_part (file_id, idx, content, created_by, updated_by) VALUES (%s, %s, %s, %s, %s)',
                         (fid, i, data[i * PART_SIZE:(i + 1) * PART_SIZE] or b'\0', run['created_by'], run['created_by']))


def prune_old_outputs(conn, product_id):
    """Clear output files of runs beyond the newest KEEP_RUNS_WITH_OUTPUTS for this product (summaries stay)."""
    with conn.transaction():
        old = conn.execute(
            """SELECT f.id FROM product_file f WHERE f.product_id = %s AND f.kind = 'output' AND f.deleted_at IS NULL
                 AND f.run_id NOT IN (SELECT id FROM run WHERE product_id = %s AND deleted_at IS NULL ORDER BY id DESC LIMIT %s)""",
            (product_id, product_id, KEEP_RUNS_WITH_OUTPUTS)).fetchall()
        ids = [r[0] for r in old]
        if ids:
            conn.execute('DELETE FROM file_part WHERE file_id = ANY(%s)', (ids,))
            conn.execute("UPDATE product_file SET status = 'purged', deleted_at = now() WHERE id = ANY(%s)", (ids,))
    return len(ids)


def mark_scored(conn, run):
    """A run was scored against R&D's sheet: record whether it was the blind test, and make the product in-sample, because
    every later run has seen R&D's sheet (test protocol step 6)."""
    blind = bool(run.get('blind'))
    with conn.transaction():
        conn.execute('UPDATE run SET blind = %s WHERE id = %s', (blind, run['id']))
        changed = conn.execute('UPDATE product SET in_sample = true WHERE id = %s AND NOT in_sample RETURNING id', (run['product_id'],)).fetchone()
        if changed:
            conn.execute("INSERT INTO audit_log (action, entity, entity_id, after) VALUES ('product.in_sample', 'product', %s, %s)",
                         (run['product_id'], json.dumps(dict(reason=f"scored against R&D's sheet in run {run['id']}", blind=blind))))


def finish(conn, run, status, summary=None, blocked=None, error=None, log=''):
    with conn.transaction():
        conn.execute(
            """UPDATE run SET status = %s, summary = %s, blocked_reason = %s, error = %s, log = %s, finished_at = now()
                WHERE id = %s AND status = 'running'""",
            (status, json.dumps(summary, default=str) if summary is not None else None, blocked, error, log[-60000:], run['id']))
        conn.execute("INSERT INTO audit_log (action, entity, entity_id, after) VALUES ('run.finish', 'run', %s, %s)",
                     (run['id'], json.dumps(dict(status=status))))


def execute(conn, run, engine=None):
    """Run the engine for a claimed run and store everything. `engine` can be replaced in tests."""
    from . import run_product as RP
    from .gateway import DbStore, Gateway
    gw = Gateway(store=DbStore(conn, run['id'])) if run.get('use_llm') else None      # Claude only when the run asked for it (D-14)
    engine = engine or (lambda path, until, gateway=None: RP.run(path, until=until, use_llm=gateway is not None, gateway=gateway))
    folder = tempfile.mkdtemp(prefix=f'mbf_run_{run["id"]}_')
    buf = io.StringIO()
    try:
        job = build_folder(conn, run, folder)
        try:
            with contextlib.redirect_stdout(buf):
                S = engine(job, run['until'], gateway=gw)
        except SystemExit as e:              # the engine stops with a plain message (e.g. no parts file)
            finish(conn, run, 'failed', error=str(e.code), log=buf.getvalue()); return 'failed'
        out = os.path.join(folder, 'out')
        for name, path in output_files(out) if os.path.isdir(out) else []:
            with open(path, 'rb') as f: store_file(conn, run, name, f.read())
        status = 'blocked' if S.get('blocked') else 'done'
        finish(conn, run, status, summary=S, blocked=S.get('blocked'), log=buf.getvalue())
        if S.get('score'): mark_scored(conn, run)
        prune_old_outputs(conn, run['product_id'])
        return status
    except Exception as e:                   # anything unexpected: the run is marked failed with the reason
        finish(conn, run, 'failed', error=f'{type(e).__name__}: {e}', log=buf.getvalue() + '\n' + traceback.format_exc())
        return 'failed'
    finally:
        shutil.rmtree(folder, ignore_errors=True)


def worker_name():
    if os.environ.get('GITHUB_RUN_ID'): return f"github-actions run {os.environ['GITHUB_RUN_ID']}"
    return f'worker on {socket.gethostname()}'


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--run-id', type=int); ap.add_argument('--poll', action='store_true'); ap.add_argument('--once', action='store_true')
    ap.add_argument('--interval', type=int, default=10, help='seconds between looks for queued runs (with --poll)')
    a = ap.parse_args(argv)
    if not a.run_id and not a.poll: ap.error('give --run-id N or --poll')
    conn = connect()
    gh = None
    if os.environ.get('GITHUB_RUN_ID') and os.environ.get('GITHUB_REPOSITORY'):
        gh = f"{os.environ.get('GITHUB_SERVER_URL', 'https://github.com')}/{os.environ['GITHUB_REPOSITORY']}/actions/runs/{os.environ['GITHUB_RUN_ID']}"
    while True:
        run = claim(conn, a.run_id, worker_name())
        if run:
            if gh: conn.execute('UPDATE run SET github_run_url = %s WHERE id = %s', (gh, run['id']))
            t = time.time()
            status = execute(conn, run)
            print(f"run {run['id']}: {status} ({round(time.time() - t)} s)", flush=True)
        elif a.run_id:
            print(f'run {a.run_id}: not queued (already taken, finished or cancelled)', flush=True)
        if a.run_id or a.once or (not run and not a.poll): return 0
        if not run: time.sleep(a.interval)


if __name__ == '__main__':
    sys.exit(main())
