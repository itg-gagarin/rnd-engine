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
import argparse, contextlib, hashlib, io, json, os, re, shutil, socket, subprocess, sys, tempfile, time, traceback

PART_SIZE = 3 * 1024 * 1024          # same as server/files.ts
KEEP_RUNS_WITH_OUTPUTS = 3           # D-12
CONTENT_TYPES = {'.xlsx': 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet', '.png': 'image/png', '.json': 'application/json',
                 '.md': 'text/markdown', '.dxf': 'image/vnd.dxf', '.dwg': 'image/vnd.dwg', '.csv': 'text/csv',
                 '.pdf': 'application/pdf'}
# Output files kept in the database (D-24: only what the screens show or people download; the engine can make the rest again)
KEEP_OUTPUTS = {'MBF_costing.xlsx', 'redraw.dxf', 'redraw.dwg', 'redraw.json', 'redraw_vs_dwg.png', 'breakdown.json', 'costing.json',
                'bom_final.json', 'stage4_clusters.png', 'hatch_sections.png', 'notes_facts.json', 'exception_proposals.json',
                'llm_proposals.json', 'parts_resolved.json', 'views_draft.json', 'facts.json', 'plan.json', 'resolve_log.json',
                'score.json', 'compare.json', 'compare.xlsx', 'rnd_example.json', 'drawing_read.xlsx', 'drawing_read.png', 'key_numbers_suggestion.json', 'generated_parts.json', 'notes_to_read.md', 'ladder_report.xlsx',
                'pdf_read.xlsx', 'pdf_read.json', 'parts_from_pdf.json', 'compare_pdf.json', 'compare_pdf.xlsx', 'workcenter.json', 'workcenter.pdf'}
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
            RETURNING id, product_id, until_stage, input_files, created_by, use_llm, kind, source_run_id""", (worker, run_id, run_id)).fetchone()
    if not row: return None
    return dict(zip(('id', 'product_id', 'until', 'input_files', 'created_by', 'use_llm', 'kind', 'source_run_id'), row))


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
    p = conn.execute('SELECT code, name, buyer_table, price_book, in_sample, rnd_sheet, buyer, rnd_sizing, supplier FROM product WHERE id = %s',
                     (run['product_id'],)).fetchone()
    code, name, buyer_table, price_book, in_sample, rnd_sheet, buyer, rnd_sizing, supplier = p
    job = dict(name=f'{code} {name}', buyer_table=buyer_table, price_book=price_book, in_sample=bool(in_sample), out='out',
               buyer=buyer or None,          # the drafter (D-20) prefers patterns of the same buyer
               rnd_sizing=rnd_sizing is not False, supplier=supplier)   # owner's switch and supplier (10 Dec 2026, migration 009)
    pred = conn.execute('SELECT identified, mat, size, part, price_pct, locked_at FROM prediction WHERE product_id = %s AND deleted_at IS NULL',
                        (run['product_id'],)).fetchone()
    if pred:
        job['prediction'] = dict(zip(('identified', 'mat', 'size', 'part', 'price_pct'), (float(x) for x in pred[:5])))
    inp = run['input_files'] or {}
    if inp.get('pdf_set'):                    # D-68: several PDFs dropped together are one drawing, in file-name order
        os.makedirs(os.path.join(folder, 'pdf'), exist_ok=True)
        job['pdf'] = []
        for k, fid in enumerate(inp['pdf_set']):
            fname, data = fetch_file(conn, fid)
            rel = os.path.join('pdf', f'{k + 1:02d}_' + (os.path.basename(fname) or 'page.pdf'))
            with open(os.path.join(folder, rel), 'wb') as f: f.write(data)
            job['pdf'].append(rel)
    for kind, fid in inp.items():
        if kind == 'pdf_set' or (kind == 'pdf' and inp.get('pdf_set')): continue
        fname, data = fetch_file(conn, fid)
        if kind == 'dwg':
            os.makedirs(os.path.join(folder, 'dwg'), exist_ok=True)
            rel = os.path.join('dwg', os.path.basename(fname) or 'drawing.dwg')
            job['dwg'] = rel
        elif kind == 'pdf':                       # D-67: an R&D working-drawing set; the engine reads its sheets by code
            os.makedirs(os.path.join(folder, 'pdf'), exist_ok=True)
            rel = os.path.join('pdf', os.path.basename(fname) or 'drawing_set.pdf')
            job['pdf'] = rel
        elif kind == 'rnd_workbook':
            os.makedirs(os.path.join(folder, 'rnd'), exist_ok=True)
            rel = os.path.join('rnd', os.path.basename(fname) or 'rnd.xlsx')
            if rel.lower().endswith('.pdf'): job['rnd'] = dict(pdf=rel)         # D-67: R&D's working-drawing PDF as the answer key
            else: job['rnd'] = dict(file=rel, sheet=rnd_sheet)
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
    """Files worth keeping (KEEP_OUTPUTS), plus the inventory, stage-4 data, entities and pictures from out/work."""
    keep = [(f, os.path.join(out, f)) for f in sorted(os.listdir(out)) if os.path.isfile(os.path.join(out, f)) and f in KEEP_OUTPUTS]
    work = os.path.join(out, 'work')
    for f in ['inventory.json', 'stage4.json', 'entities.json'] + sorted(x for x in os.listdir(work) if x.startswith('sheet_') and x.endswith('.png')) if os.path.isdir(work) else []:
        if os.path.exists(os.path.join(work, f)): keep.append((f'work/{f}', os.path.join(work, f)))
    pages = os.path.join(out, 'pdf_pages')          # D-67: a picture of every page of a PDF drawing set
    if os.path.isdir(pages):
        keep += [(f'pdf_pages/{f}', os.path.join(pages, f)) for f in sorted(os.listdir(pages)) if f.lower().endswith('.png')]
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


class StopRequested(BaseException):
    """A person paused or cancelled the run. BaseException, so the engine's own error handling cannot swallow it."""
    def __init__(self, why): super().__init__(why); self.why = why


def write_progress(conn, run_id, steps):
    """Live progress after every step - and the moment to stop when a person paused or cancelled the run (owner, 10 Dec 2026)."""
    conn.execute('UPDATE run SET progress = %s WHERE id = %s', (json.dumps(steps, default=str), run_id))
    r = conn.execute('SELECT status, stop_requested FROM run WHERE id = %s', (run_id,)).fetchone()
    if r and (r[1] or r[0] != 'running'):
        raise StopRequested(r[1] or 'cancel')


def stopped(conn, run, why, steps):
    """pause: the run waits as 'paused' with its progress; cancel: it stays cancelled (the API already marked it)."""
    if why == 'pause':
        prog = [dict(e, status='paused') if e.get('status') == 'running' else e for e in (steps or [])]
        conn.execute("""UPDATE run SET status = 'paused', stop_requested = NULL, progress = %s WHERE id = %s AND status = 'running'""",
                     (json.dumps(prog, default=str), run['id']))
        return 'paused'
    return 'cancelled'


def source_output(conn, run_id, name):
    """One output file of an earlier run (bytes), or None."""
    f = conn.execute("SELECT id FROM product_file WHERE run_id = %s AND file_name = %s AND status = 'ready' AND deleted_at IS NULL ORDER BY id DESC LIMIT 1",
                     (run_id, name)).fetchone()
    return fetch_file(conn, f[0])[1] if f else None


def execute_compare(conn, run, folder):
    """A comparison run (D-24): the source run's parts and MBF against the uploaded manual costing. No engine run."""
    from . import compare as CMP
    src = run.get('source_run_id')
    bom, xl = source_output(conn, src, 'bom_final.json'), source_output(conn, src, 'MBF_costing.xlsx')
    if not bom or not xl:
        raise RuntimeError(f'run {src} has no final parts list or MBF to compare (it stopped before costing, or its files were cleared)')
    fid = (run['input_files'] or {}).get('rnd_workbook')
    if not fid: raise RuntimeError('no manual costing was uploaded for this comparison')
    name, manual = fetch_file(conn, fid)
    sheet = conn.execute('SELECT rnd_sheet FROM product WHERE id = %s', (run['product_id'],)).fetchone()[0] or 'Tgl - Ket'
    out = os.path.join(folder, 'out'); os.makedirs(out, exist_ok=True)
    for n, data in (('engine.xlsx', xl), ('manual.xlsx', manual)):
        with open(os.path.join(folder, n), 'wb') as f: f.write(data)
    bd = source_output(conn, src, 'breakdown.json')            # the costing's confidence per part, to check it against R&D
    try:                                                         # R&D example for the analog library (branch approach-90)
        from . import analog as AN
        b = json.loads(bom); cd, by = conn.execute('SELECT code, buyer FROM product WHERE id = %s', (run['product_id'],)).fetchone()
        ex = AN.example(cd, by or b.get('buyer'), (b.get('layout') or {}).get('type') or 'nightstand', b, os.path.join(folder, 'manual.xlsx'), sheet)
        json.dump(ex, open(os.path.join(out, 'rnd_example.json'), 'w'), indent=1, default=str)
    except Exception as e:
        print(f'rnd_example not written: {type(e).__name__}: {e}'[:200])
    code = conn.execute('SELECT code FROM product WHERE id = %s', (run['product_id'],)).fetchone()[0]
    if name.lower().endswith('.pdf'):                          # F5 (D-67): R&D's working-drawing PDF as the answer key, parts only
        os.replace(os.path.join(folder, 'manual.xlsx'), os.path.join(folder, 'manual.pdf'))
        c = CMP.write_pdf(out, json.loads(bom), os.path.join(folder, 'engine.xlsx'), os.path.join(folder, 'manual.pdf'),
                          breakdown=json.loads(bd) if bd else None, title=f'{code}: costing run {src} vs {name}')
        sheet = 'PDF'
    else:
        c = CMP.write(out, json.loads(bom), os.path.join(folder, 'engine.xlsx'), os.path.join(folder, 'manual.xlsx'), sheet,
                      breakdown=json.loads(bd) if bd else None, title=f'{code}: costing run {src} vs {name}')
    return dict(kind='compare', source_run=src, manual_file=name, sheet=sheet, totals=c['totals'], score=c['score'], by_confidence=c['by_confidence'],
                **({'warning': c['warning']} if c.get('warning') else {}),
                stages={'compare': dict(parts=len(c['parts']), missing=len(c['missing']), extra=len(c['extra']))})


def apply_standards(conn, engine_root):
    """Standards uploaded on the Standards screen replace the repository's copies for this run (D-24). Returns (used, undo):
    call undo() after the run to put the repository's files back."""
    std = os.path.join(engine_root, 'standards')
    rows = conn.execute("""SELECT DISTINCT ON (target_path) id, kind, file_name, target_path, meta, content FROM standard_file
                            WHERE deleted_at IS NULL AND target_path IS NOT NULL ORDER BY target_path, id DESC""").fetchall()
    saved, used = {}, []
    ex_path = os.path.join(std, 'drafter_examples.json')
    examples = None
    for fid, kind, fname, target, meta, content in rows:
        dest = os.path.normpath(os.path.join(std, target))
        if not dest.startswith(std + os.sep): continue                    # never outside engine/standards
        if dest not in saved: saved[dest] = open(dest, 'rb').read() if os.path.exists(dest) else None
        os.makedirs(os.path.dirname(dest), exist_ok=True)
        with open(dest, 'wb') as f: f.write(bytes(content))
        used.append(dict(id=fid, kind=kind, file=fname, target=target))
        if kind == 'known_product':
            if examples is None:
                saved.setdefault(ex_path, open(ex_path, 'rb').read())
                examples = json.load(open(ex_path, encoding='utf-8'))
            m = meta or {}
            examples['examples'].append(dict(code=m.get('code') or fname, type=(m.get('type') or 'other').lower(), buyer=m.get('buyer') or '',
                                             file=os.path.relpath(dest, engine_root)))
    if examples is not None:
        with open(ex_path, 'w', encoding='utf-8') as f: json.dump(examples, f, indent=2)

    def undo():
        for path, data in saved.items():
            if data is None:
                if os.path.exists(path): os.remove(path)
            else:
                with open(path, 'wb') as f: f.write(data)
    return used, undo


def execute(conn, run, engine=None):
    """Run the engine for a claimed run and store everything. `engine` can be replaced in tests."""
    from . import run_product as RP
    from .gateway import DbStore, Gateway
    gw = Gateway(store=DbStore(conn, run['id'])) if run.get('use_llm') else None      # Claude only when the run asked for it (D-14)
    last = {'steps': []}

    def prog(steps):
        last['steps'] = steps
        write_progress(conn, run['id'], steps)
    engine = engine or (lambda path, until, gateway=None: RP.run(path, until=until, use_llm=gateway is not None, gateway=gateway, progress=prog))
    folder = tempfile.mkdtemp(prefix=f'mbf_run_{run["id"]}_')
    buf = io.StringIO()
    undo = lambda: None
    out = os.path.join(folder, 'out')

    def keep_outputs():
        for name, path in output_files(out) if os.path.isdir(out) else []:
            with open(path, 'rb') as f: store_file(conn, run, name, f.read())
    try:
        if run.get('kind') == 'compare':
            S = execute_compare(conn, run, folder)
            keep_outputs()
            finish(conn, run, 'done', summary=S, log='comparison'); return 'done'
        used, undo = apply_standards(conn, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        job = build_folder(conn, run, folder)
        try:
            with contextlib.redirect_stdout(buf):
                S = engine(job, run['until'], gateway=gw)
        except SystemExit as e:              # the engine stops with a plain message (e.g. no parts file)
            keep_outputs()
            finish(conn, run, 'failed', error=str(e.code), log=buf.getvalue()); return 'failed'
        if used: S['standards_uploaded'] = used
        keep_outputs()
        status = 'blocked' if S.get('blocked') else 'done'
        finish(conn, run, status, summary=S, blocked=S.get('blocked'), log=buf.getvalue())
        if S.get('score'): mark_scored(conn, run)
        prune_old_outputs(conn, run['product_id'])
        return status
    except StopRequested as e:               # paused or cancelled by a person: stop here, spend nothing more
        return stopped(conn, run, e.why, last['steps'])
    except Exception as e:                   # anything unexpected: the run is marked failed with the reason; files made so far are kept
        try: keep_outputs()
        except Exception: pass
        finish(conn, run, 'failed', error=f'{type(e).__name__}: {e}', log=buf.getvalue() + '\n' + traceback.format_exc())
        return 'failed'
    finally:
        undo()
        shutil.rmtree(folder, ignore_errors=True)


def record_trial_spend(conn, path=None):
    """Load the live agent trials run before trials recorded their own spend (db/seed/trial_spend_2026-12.json) into llm_call,
    once: a GitHub run already recorded is skipped. Owner, 10 Dec 2026: the platform's AI spend includes everything spent."""
    path = path or os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'db', 'seed', 'trial_spend_2026-12.json')
    if not os.path.exists(path): return 0
    rows = json.load(open(path, encoding='utf-8'))['rows']
    done_runs = {r[0] for r in conn.execute("SELECT DISTINCT substring(note from 'GitHub Actions run ([0-9]+)') FROM llm_call WHERE note LIKE 'live trial, GitHub Actions run %'").fetchall()}
    n = 0
    for r in rows:
        if str(r['github_run']) in done_runs: continue
        k = max(1, int(r['calls']))
        for _ in range(k):
            conn.execute("""INSERT INTO llm_call (run_id, stage, task, prompt_version, model, status, cache_hit, input_tokens, cost_usd, note, created_at)
                            VALUES (NULL, %s, %s, 'trial', %s, 'answered', false, %s, %s, %s, %s)""",
                         (f"trial: {r['stage']}", r['task'], r['model'], r['tokens'] // k, r['cost_usd'] / k,
                          f"live trial, GitHub Actions run {r['github_run']} ({r['variant']}, synthetic drawing)", r['at']))
            n += 1
    return n


def claim_regress(conn):
    """S4: the newest settings save waiting for its regression check (older waiting ones are superseded: only the live file
    matters) -> its id, or None. Taken only when no costing is queued (the poll loop asks for a run first)."""
    row = conn.execute("""UPDATE tuning_proposal SET regress_status = 'running', regress_at = now()
                           WHERE id = (SELECT id FROM tuning_proposal WHERE regress_status = 'queued' AND deleted_at IS NULL
                                        ORDER BY id DESC LIMIT 1 FOR UPDATE SKIP LOCKED) RETURNING id""").fetchone()
    if not row: return None
    conn.execute("""UPDATE tuning_proposal SET regress_status = 'done', regress_at = now(), regress_result = %s
                    WHERE regress_status = 'queued' AND id < %s""", (json.dumps(dict(note=f'superseded by the later save {row[0]}')), row[0]))
    return row[0]


def run_regress(conn, pid, engine_root=None):
    """S4: the regression check (python -m ladder.regress, no AI) with the live settings and standards written into
    engine/standards first, as for a costing. The result (differences per stored product) goes back to the save."""
    engine_root = engine_root or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    used, undo = apply_standards(conn, engine_root)
    try:
        env = {k: v for k, v in os.environ.items() if k != 'ANTHROPIC_API_KEY'}            # never an AI call in a regression check
        r = subprocess.run([sys.executable, '-m', 'ladder.regress'], cwd=engine_root, capture_output=True, text=True, timeout=3600, env=env)
        out = (r.stdout or '') + (r.stderr or '')[-2000:]
        m = re.search(r'(\d+) difference\(s\) in total', out)
        lines = [l for l in out.splitlines() if l.strip() and '(this run:' not in l]
        result = dict(differences=int(m.group(1)) if m else None, exit=r.returncode, report=lines[-60:], standards=[u['target'] for u in used])
        status = 'done' if m and r.returncode == 0 else 'failed'
    except Exception as e:                       # never stops the worker
        result, status = dict(differences=None, error=f'{type(e).__name__}: {e}'[:500]), 'failed'
    finally:
        undo()
    conn.execute('UPDATE tuning_proposal SET regress_status = %s, regress_result = %s, regress_at = now() WHERE id = %s', (status, json.dumps(result), pid))
    return status, result


def requeue(conn, run_id):
    """Run again from GitHub Actions (engine-requeue.yml): the same as the Run again button - a new costing of the same product with
    the same input files and options; the AI answers already paid for are reused from the answer cache."""
    r = conn.execute("SELECT product_id, until_stage, input_files, use_llm, created_by, kind FROM run WHERE id = %s AND deleted_at IS NULL", (run_id,)).fetchone()
    if not r: raise SystemExit(f'run {run_id} does not exist')
    if r[5] != 'cost': raise SystemExit(f'run {run_id} is not a costing')
    busy = conn.execute("SELECT id FROM run WHERE product_id = %s AND status IN ('queued', 'running') AND deleted_at IS NULL", (r[0],)).fetchone()
    if busy: raise SystemExit(f'run {busy[0]} of the same product is still waiting or running')
    new = conn.execute("""INSERT INTO run (product_id, until_stage, input_files, use_llm, kind, created_by, updated_by, dispatch_note)
                          VALUES (%s, %s, %s, %s, 'cost', %s, %s, 'Queued again from GitHub Actions (engine-requeue).') RETURNING id""",
                       (r[0], r[1], json.dumps(r[2]), r[3], r[4], r[4])).fetchone()[0]
    conn.execute("INSERT INTO audit_log (action, entity, entity_id, after) VALUES ('run.rerun', 'run', %s, %s)",
                 (new, json.dumps(dict(source_run=run_id, by='engine-requeue workflow'))))
    return new


def show(conn, run_id):
    """Read-only: what a run did (steps, the planner's views, the breakdown), for diagnosis from GitHub Actions (engine-show.yml)."""
    r = conn.execute('SELECT status, blocked_reason, error, summary FROM run WHERE id = %s', (run_id,)).fetchone()
    if not r: raise SystemExit(f'run {run_id} does not exist')
    print(f'run {run_id}: {r[0]}', r[1] or '', (r[2] or '')[:300])
    for k, v in ((r[3] or {}).get('stages') or {}).items(): print(f'STAGE {k}: {json.dumps(v, default=str)[:400]}')
    if (r[3] or {}).get('vs_drawing'): print('VS_DRAWING ' + json.dumps(r[3]['vs_drawing'], default=str))
    if (r[3] or {}).get('kind') == 'compare':                       # a comparison with R&D's costing: totals and every paired row
        print('COMPARE_TOTALS ' + json.dumps((r[3] or {}).get('totals'), default=str))
        print('COMPARE_SCORE ' + json.dumps((r[3] or {}).get('score'), default=str))
        f = conn.execute("SELECT id FROM product_file WHERE run_id = %s AND file_name = 'compare.json' AND status = 'ready' ORDER BY id DESC LIMIT 1", (run_id,)).fetchone()
        if f:
            c = json.loads(fetch_file(conn, f[0])[1])
            for k, v in (c.get('summary') or {}).items(): print('COMPARE_LINE ' + json.dumps(dict(key=k, **v), default=str))
            for x in c.get('parts', []): print('COMPARE_ROW ' + json.dumps({k: x.get(k) for k in ('manual', 'manual_v', 'engine', 'engine_v', 'differs', 'cost_manual', 'cost_engine')}, default=str))
            for x in c.get('extra', []): print('COMPARE_EXTRA ' + json.dumps(x, default=str))
        else: print('compare.json: not stored')
        return
    for name in ('plan.json', 'views_draft.json', 'parts_resolved.json'):
        f = conn.execute("SELECT id FROM product_file WHERE run_id = %s AND file_name = %s AND status = 'ready' ORDER BY id DESC LIMIT 1", (run_id, name)).fetchone()
        if not f: print(f'{name}: not stored'); continue
        d = json.loads(fetch_file(conn, f[0])[1])
        if name == 'plan.json':
            print('PLAN ' + json.dumps({k: d.get(k) for k in ('product_type', 'size', 'plan_views', 'view_problems')}, default=str))
        elif name == 'views_draft.json':
            print('VIEWS ' + json.dumps(d.get('views'), default=str))
        else:
            for p in d.get('parts', []):
                print('PART ' + json.dumps({k: p.get(k) for k in ('id', 'asm', 'name', 'role', 'T', 'W', 'L', 'qty', 'mat', 'src', 'pieces', 'geo')}, separators=(',', ':'), default=str))
    for st, n, usd in conn.execute('SELECT stage, count(*), sum(cost_usd) FROM llm_call WHERE run_id = %s GROUP BY stage ORDER BY stage', (run_id,)).fetchall():
        print(f'SPEND {st}: {n} calls, {float(usd or 0):.4f} USD')


def worker_name():
    if os.environ.get('GITHUB_RUN_ID'): return f"github-actions run {os.environ['GITHUB_RUN_ID']}"
    return f'worker on {socket.gethostname()}'


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--run-id', type=int); ap.add_argument('--poll', action='store_true'); ap.add_argument('--once', action='store_true')
    ap.add_argument('--interval', type=int, default=10, help='seconds between looks for queued runs (with --poll)')
    ap.add_argument('--show', type=int, help='print what a run did (read-only, for diagnosis)')
    ap.add_argument('--requeue', help='queue a costing again with the same files (Run again, from GitHub Actions)')
    ap.add_argument('--stop-file', help='with --poll: stop between runs once this file exists (new engine code: the next job takes over)')
    a = ap.parse_args(argv)
    if a.show:
        show(connect(), a.show); return 0
    if a.requeue:
        conn = connect()
        rid = a.requeue
        if rid == 'last-token-stop':          # the latest costing stopped by the token cap (its number is on the costing page)
            r = conn.execute("SELECT id FROM run WHERE status = 'blocked' AND blocked_reason LIKE %s AND deleted_at IS NULL ORDER BY id DESC LIMIT 1",
                             ('%token budget reached%',)).fetchone()
            if not r: raise SystemExit('no costing stopped by the token cap')
            rid = r[0]
        print(f'run {rid} queued again as run {requeue(conn, int(rid))}', flush=True); return 0
    if not a.run_id and not a.poll: ap.error('give --run-id N or --poll')
    conn = connect()
    if a.poll:
        try:
            k = record_trial_spend(conn)
            if k: print(f'recorded {k} AI calls of earlier live trials', flush=True)
        except Exception as e:                # never stops the worker
            print(f'trial spend not recorded: {type(e).__name__}: {e}', flush=True)
    gh = None
    if os.environ.get('GITHUB_RUN_ID') and os.environ.get('GITHUB_REPOSITORY'):
        gh = f"{os.environ.get('GITHUB_SERVER_URL', 'https://github.com')}/{os.environ['GITHUB_REPOSITORY']}/actions/runs/{os.environ['GITHUB_RUN_ID']}"
    while True:
        if a.stop_file and os.path.exists(a.stop_file):        # never in the middle of a run
            print('new engine code: handing over to the next worker', flush=True); return 0
        run = claim(conn, a.run_id, worker_name())
        if run:
            if gh: conn.execute('UPDATE run SET github_run_url = %s WHERE id = %s', (gh, run['id']))
            t = time.time()
            status = execute(conn, run)
            print(f"run {run['id']}: {status} ({round(time.time() - t)} s)", flush=True)
        elif a.run_id:
            print(f'run {a.run_id}: not queued (already taken, finished or cancelled)', flush=True)
        elif a.poll:                                      # nothing to cost: a settings save waiting for its regression check (S4)
            try:
                pid = claim_regress(conn)
                if pid:
                    st, res = run_regress(conn, pid)
                    print(f"settings save {pid}: regression check {st} ({res.get('differences')} differences)", flush=True)
                    continue
            except Exception as e:
                print(f'regression check not run: {type(e).__name__}: {e}', flush=True)
        if a.run_id or a.once or (not run and not a.poll): return 0
        if not run: time.sleep(a.interval)


if __name__ == '__main__':
    sys.exit(main())
