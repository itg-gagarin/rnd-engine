"""One run command for any product (replaces the per-product run_vXX.py scripts).

  python -m ladder.run_product products/<name>/product.json [--until 4] [--settings file] [--llm]

product.json (paths are relative to the product file; standards files relative to standards/):
  name              product name for reports
  dwg               the buyer DWG (converted once; the conversion is cached in <out>/work)
  bom               reader output: parts with net boxes (geo) + layout + hardware        (required)
  views             where each view sits on the DWG                                       (needed for stages 3-4)
  resolutions       written reasons for unexplained line clusters        (optional, [] if missing)
  conv_resolutions  written reasons for uncovered hatched sections / X-boxes (optional)
  plan_views        view names drawn in the conventions picture        (optional)
  buyer_table       e.g. "buyer_BJS.json" - Tier 2 values and buyer habits (optional: without it Tier 2 only flags)
  house_rules       default "house_rules.json"
  rulebook          default: the newest standards/rulebook_v*.json; pin one for a test (its sha goes into the run summary)
  settings          default standards/engine_settings.json (or ENGINE_SETTINGS / --settings)
  price_book        e.g. "price_books/april_2025_bjs.json" (optional: template month)
  packing_rows      optional override of the buyer packing set: [[item, qty, price IDR], ...]; carton_rate optional
  bolt_line_keyword hardware line raised to the drawn bolt count, e.g. "jcbc" (optional; off when missing)
  rnd               optional {"file": "...xlsx", "sheet": "..."} - scored AFTER the costing, never read before
  prediction        optional {"identified": .., "mat": .., "size": .., "part": .., "price_pct": ..} - written BEFORE the R&D sheet
  in_sample         true when this product's R&D sheet was already seen (learning ignores it)
  out               output folder (default "out")

Stages: 0 read (inventory + conventions) | 1-2 parts, material (rulebook gate) | 3 redraw | 4 reconcile (gate: every cluster
and section explained) | 5 buyer habits, cost, MBF, as-drawn sheet | score (only with rnd). Output: run_summary.json + .md."""
import argparse, copy, hashlib, json, math, os, pickle, subprocess, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, '..'))
STD = os.path.join(ROOT, 'standards')
sys.path.insert(0, os.path.join(ROOT, 'tools', 'dwg'))

from . import settings as ST, rulebook as RB  # noqa: E402


def _sha(path):
    return hashlib.sha256(open(path, 'rb').read()).hexdigest()[:12]


def _rel(base, p):
    return None if not p else (p if os.path.isabs(p) else os.path.join(base, p))


def _std(p):
    return None if not p else (p if os.path.isabs(p) else os.path.join(STD, p))


def _load(p, default=None):
    if not p or not os.path.exists(p): return default
    with open(p, encoding='utf-8') as f: return json.load(f)


def convert(dwg, work, log):
    """DWG -> LibreDWG JSON (+ text from the DXF) -> inventory, segments. Cached: reruns skip it while the DWG is unchanged.
    dwg None: the drawing file was written already (a PDF drawing made into the engine's format, D-68)."""
    from . import inventory as INV
    os.makedirs(work, exist_ok=True)
    base = os.path.join(work, 'drawing'); stamp = os.path.join(work, 'dwg.sha')
    sha = _sha(dwg) if dwg else None
    if dwg and not (os.path.exists(stamp) and open(stamp).read() == sha and os.path.exists(base + '.json.pkl')):
        import shutil
        shutil.copy(dwg, base + '.dwg')
        r = subprocess.run(['bash', os.path.join(ROOT, 'tools', 'dwg', 'dwgprep.sh'), base + '.dwg'], capture_output=True, text=True,
                           env=dict(os.environ, PYTHON=sys.executable), timeout=1800)
        if not os.path.exists(base + '.json.pkl'):
            err = (r.stderr or r.stdout or '').strip()
            if not os.path.exists(base + '.json') or os.path.getsize(base + '.json') == 0:
                why = 'the DWG reader (LibreDWG dwgread) produced nothing: the file may be damaged, from a newer AutoCAD than the reader knows, or LibreDWG is missing on the worker'
            else:
                why = "the DWG reader's output could not be read even after repairing damaged values"
            raise RuntimeError(f'Could not read the drawing: {why}. Save it again from AutoCAD (as 2018 DWG) and drop it again. Details: ' + err[-300:])
        open(stamp, 'w').write(sha)
        rep = base + '.json.repairs'
        if os.path.exists(rep):
            n = len(open(rep).read().splitlines())
            log(f'converted the DWG; {n} damaged values in the reader output were set to empty (the lines they belong to are skipped)')
        else:
            log('converted the DWG')
    from dtxt import space
    where = space(base)[1]                     # model space, or the layout sheet that holds the drawing (D-64)
    if where != 'model': log(f'model space is empty: the drawing is read from {where}')
    inv = INV.inventory(base + '.json', os.path.join(work, 'img'), base + '.dxf' if os.path.exists(base + '.dxf') else None,
                        layout=where[len('layout '):] if where.startswith('layout ') else None)
    from dtxt import get
    segs, _, _ = get(base)
    segs = [(tuple(a[:2]), tuple(b[:2])) for a, b in segs]
    if len(segs) < MIN_DRAWN_LINES:          # stop before any AI spend: an empty drawing gives the agents nothing to read
        raise RuntimeError(empty_drawing_reason(base + '.json', len(segs)))
    return inv, segs, base + '.json'


MIN_DRAWN_LINES = 50


def empty_drawing_reason(json_path, n_segs):
    """why a converted drawing has (almost) no drawn lines, in words a person can act on (18 Dec 2026: a vanity drawing from
    Autodesk Mechanical Desktop 2006 had all its views as drawing-view objects the reader cannot decode, and with the older
    reader not even the objects section could be read)"""
    import pickle
    objs = []
    try:
        objs = pickle.load(open(json_path + '.pkl', 'rb'))[0]
    except Exception:
        pass
    unknown = sum(1 for o in objs if o.get('entity') in ('UNKNOWN_ENT', 'PROXY_ENTITY') and o.get('entmode') == 2)
    head = ''
    try:
        with open(json_path, encoding='utf-8', errors='replace') as f: head = f.read(8_000_000)
    except OSError:
        pass
    app = next((a for a, k in (('Autodesk Mechanical Desktop / AutoCAD Mechanical drawing views', 'AcMechDwgViewMgmt'),
                               ('AutoCAD Architecture / MEP objects', 'AecArchBase'), ('Civil 3D objects', 'AeccDb')) if k in head), None)
    if not any(o.get('entity') for o in objs):
        return ('Could not read the drawing: the DWG reader read only the file header, not its drawing objects (the file\'s '
                'section table is outside the reader\'s limits: damaged, or saved by another CAD program). Open it in AutoCAD, '
                'run AUDIT and fix the errors, save it as AutoCAD 2018 DWG and drop it again.')
    if unknown and (app or unknown > 10 * max(1, n_segs)):
        return (f'Could not read the drawing: its views are {unknown} {app or "special (proxy) objects"} that the engine\'s '
                'reader cannot draw, so it sees no lines. Open the file in a program that shows them (the Autodesk program that '
                'made it, or Rhino), save or export it as AutoCAD 2018 DWG with plain lines, and drop it again. Nothing was sent to the AI.')
    return (f'Could not read the drawing: only {n_segs} drawn lines were found in model space. If the views are in a layout '
            '(paper space) or in an external reference, bind or copy them into model space, save as AutoCAD 2018 DWG and drop it again.')


def PA_needs(p):
    from .pdf_ai import needs_check
    return needs_check(p)


def run(job_path, until=5, settings=None, use_llm=False, allow_no_dwg=False, gateway=None, progress=None):
    t0 = time.time()
    from .llm import load_env
    load_env()          # LIBREDWG_HOME, ENGINE_SETTINGS, ANTHROPIC_API_KEY from a local .env (never committed)
    job_path = os.path.abspath(job_path); base = os.path.dirname(job_path)
    J = _load(job_path)
    out = _rel(base, J.get('out', 'out')); work = os.path.join(out, 'work'); os.makedirs(work, exist_ok=True)
    from . import pricing as PR                      # S2: product price book, else the master price list; the month's IDR/USD on top
    pb_path, pb_used = PR.book_for(J.get('price_book'), work)
    lines = []

    def log(msg):
        lines.append(msg); print(msg)

    # ---------------- frozen inputs
    ST.use(settings or _rel(base, J.get('settings')) or os.environ.get('ENGINE_SETTINGS') or ST.DEFAULT_PATH)
    from .learn import current_rulebook
    rb_path = _std(J['rulebook']) if J.get('rulebook') else current_rulebook(); RB.use(rb_path)
    from . import ladder as LAD, mbf as MBF, redraw as RD, reconcile as RC, hardware_detect as HD, rnd_layout as RL, conventions as CV, report as REP, asdrawn as AD
    from .checks import Finding
    rules = _load(_std(J.get('house_rules', 'house_rules.json')))
    std = _load(_std(J.get('buyer_table')))
    bom = _load(_rel(base, J['bom'])) if J.get('bom') and until > 0 else None
    views = _load(_rel(base, J.get('views')))
    views = views.get('views', views) if views else None
    res = _load(_rel(base, J.get('resolutions')), [])
    cres = _load(_rel(base, J.get('conv_resolutions')), [])
    S = dict(product=J.get('name') or (bom or {}).get('product'), out=out, started=time.strftime('%Y-%m-%d %H:%M'), engine='1.1',
             rulebook=dict(file=os.path.basename(rb_path), version=RB.BOOK.get('version'), sha=_sha(rb_path)),
             settings=dict(file=ST.S['_path'], changed=[f'{s}.{k}' for s in ST.SPEC for k in ST.SPEC[s] if ST.S[s][k] != ST.defaults()[s][k]]),
             buyer_table=J.get('buyer_table'), price_book=J.get('price_book'), in_sample=bool(J.get('in_sample')), stages={}, blocked=None, outputs=[])
    if J.get('prediction'): S['prediction'] = J['prediction']
    if bom and bom.get('from_pdf'): S['pdf_parts'] = True      # an edited PDF costing: R&D's parts, no buyer or size rules (D-67)

    S['progress'] = []

    S['timing'] = {}                       # seconds each step took (owner's request 9 Dec 2026: which step takes the time)
    last_end = [time.time()]

    def mark(step, status='running', /, **info):
        """Live progress for the platform: each step as it starts ('running') and ends ('done' / 'stopped').
        An ended step carries 'secs': from its start, or (a step reported only at its end) from the previous step's end."""
        now = time.time()
        for e in S['progress']:
            if e['step'] == step and e['status'] == 'running' and status != 'running':
                e['status'] = status
                e['secs'] = S['timing'][step] = round(now - e.get('t', now), 1)
                last_end[0] = now
        if status == 'running' or not any(e['step'] == step for e in S['progress']):
            ev = dict(step=step, status=status, at=time.strftime('%H:%M:%S'), t=round(now, 1), info={k: v for k, v in info.items() if isinstance(v, (int, float, str))})
            if status != 'running':
                ev['secs'] = S['timing'][step] = round(now - last_end[0], 1)
                last_end[0] = now
            S['progress'].append(ev)
        if progress:
            try: progress(S['progress'])
            except Exception: pass

    def done(stage, **kw):
        S['stages'][stage] = kw
        mark(stage, 'done', **kw)

    gw = None

    def routes(S):
        """D-80: the workcenters each part goes through, from the routing knowledge base (an uploaded standards file); never fails the run"""
        bf = os.path.join(out, 'bom_final.json')
        if S.get('blocked') or not os.path.exists(bf): return
        try:
            from . import routing_kb as RK
            kb = RK.load(STD)
            if not kb:
                S['routing'] = dict(missing='no routing knowledge base uploaded (Standards page, kind "Routing knowledge base")'); return
            bom_f = json.load(open(bf))
            rows = RK.for_parts(bom_f, kb)
            json.dump(dict(knowledge=dict(kb.get('built_from') or {}, accuracy=kb.get('accuracy'), step_share=kb.get('step_share'),
                                          neighbours=kb.get('neighbours'), departments=kb.get('departments')), parts=rows),
                      open(os.path.join(out, 'workcenter.json'), 'w'), indent=1, default=str)
            try:                                       # the same routes as a landscape PDF to print or send (owner, 30 Dec 2026)
                RK.write_pdf(rows, dict(kb.get('built_from') or {}, accuracy=kb.get('accuracy')), S.get('product') or bom_f.get('product'),
                             os.path.join(out, 'workcenter.pdf'))
            except Exception as e:
                log(f'workcenter.pdf not written: {type(e).__name__}: {e}'[:200])
            from collections import Counter
            S['routing'] = dict(parts=len(rows), by_confidence=dict(Counter(r['confidence'] for r in rows)),
                                steps=sum(len(r['steps']) for r in rows))
        except Exception as e:
            S['routing'] = dict(error=f'{type(e).__name__}: {str(e)[:200]}')

    def finish():
        if S.get('blocked'):
            for e in S['progress']:
                if e['status'] == 'running': e['status'] = 'stopped'
            if not any(e['status'] == 'stopped' for e in S['progress']):
                S['progress'].append(dict(step='stopped', status='stopped', at=time.strftime('%H:%M:%S'), info=dict(reason=str(S['blocked'])[:300])))
            if progress:
                try: progress(S['progress'])
                except Exception: pass
        if gw is not None: S['llm_usage'] = gw.summary()
        routes(S)
        S['seconds'] = round(time.time() - t0)
        json.dump(S, open(os.path.join(out, 'run_summary.json'), 'w'), indent=1, default=str)
        open(os.path.join(out, 'run_summary.md'), 'w', encoding='utf-8').write(summary_md(S))
        return S

    # ---------------- stage 0: read everything
    inv, segs, dwg_json, dwg_sha = None, None, None, None
    # a PDF that is not an R&D sheet set (a mock-up or buyer drawing: views with dimensions, D-68 / plan F6) is made into the
    # engine's drawing file at true size, then read, drafted by the AI, redrawn, proven and costed exactly as a DWG
    pdfs = J.get('pdf') or []
    pdfs = [pdfs] if isinstance(pdfs, str) else list(pdfs)
    pdf_drawing = False
    if pdfs and not J.get('dwg') and bom is None and ST.get('pdf', 'on'):
        from . import pdf_drawing as PDD
        if not PDD.is_sheet_set(_rel(base, pdfs[0])):
            mark('0 PDF drawing to mm (code)')
            try:
                info = PDD.to_drawing([_rel(base, x) for x in pdfs], os.path.join(work, 'drawing'))
            except ValueError as e:
                S['blocked'] = str(e); return finish()
            S['pdf_drawing'] = dict(info, files=[os.path.basename(x) for x in pdfs])
            pdf_drawing = True
            done('0 PDF drawing to mm (code)', pages=len(info['pages']), dimensions=sum(x['dims'] for x in info['pages']),
                 numbers_on_a_line=sum(x['numbers_with_line'] for x in info['pages']), hatched_sections=sum(x['hatched_sections'] for x in info['pages']))
    if J.get('dwg') or pdf_drawing:
        mark('0 read')
        try:
            inv, segs, dwg_json = convert(None if pdf_drawing else _rel(base, J['dwg']), work, log)
        except RuntimeError:
            # model space empty: an R&D working-drawing DWG keeps every sheet in a paper-space layout (D-78), read below by code
            pk = os.path.join(work, 'drawing.json.pkl')
            from . import dwg_sheets as DWS
            if pdf_drawing or not ST.get('pdf', 'dwg_sheets') or not os.path.exists(pk) or not DWS.is_sheet_set(pk): raise
            inv, segs, dwg_json = dict(summary=dict(n_notes=0, n_must_read=0, n_pictures=0)), [], os.path.join(work, 'drawing.json')
        h = hashlib.sha256()
        for x in ([_rel(base, y) for y in pdfs] if pdf_drawing else [_rel(base, J['dwg'])]): h.update(open(x, 'rb').read())
        dwg_sha = h.hexdigest()
        try:                                       # what the engine read, for a person to check (drawing_read.xlsx / .png)
            from . import extract_report as XR
            XR.write(out, dwg_json, segs, inv)
        except Exception as e:
            log(f'drawing_read report not written: {type(e).__name__}: {e}'[:200])
        done('0 read', notes=inv['summary']['n_notes'], must_read=inv['summary']['n_must_read'], pictures=inv['summary']['n_pictures'], segments=len(segs))
    else:
        inv = _load(os.path.join(work, 'inventory.json'))
        if inv: done('0 read', note='inventory from an earlier run (no dwg in product.json)')
    if inv: json.dump(inv, open(os.path.join(work, 'inventory.json'), 'w'), indent=1, default=str)

    # ---------------- an R&D working-drawing set as a vector PDF (D-67): the parts come from its component sheets, by code. No AI is
    # called for this costing: the title blocks state the name, quantity and material, the bold numbers the finished sizes.
    sheet_set = None
    if pdfs and not pdf_drawing and bom is None and until > 0 and ST.get('pdf', 'on'):
        sheet_set = 'pdf'
    elif J.get('dwg') and bom is None and until > 0 and ST.get('pdf', 'dwg_sheets') and os.path.exists(os.path.join(work, 'drawing.json.pkl')):
        from . import dwg_sheets as DWS                  # D-78: an R&D DWG (AutoCAD Mechanical layouts) is read sheet by sheet like the PDF
        if DWS.is_sheet_set(os.path.join(work, 'drawing.json.pkl')): sheet_set = 'dwg'
    if sheet_set:
        from . import pdf_sheets as PDF
        mark('0p read the PDF sheets (code)')
        try:
            if sheet_set == 'pdf':
                pr = PDF.read(_rel(base, pdfs[0]), pictures_dir=os.path.join(out, 'pdf_pages'))
            else:
                from . import dwg_sheets as DWS
                pr = DWS.read(os.path.join(work, 'drawing.json.pkl'))
        except (PDF.PdfUnreadable, PDF.PdfNotASheetSet) as e:
            S['blocked'] = str(e); return finish()
        PDF.to_xlsx(pr, os.path.join(out, 'pdf_read.xlsx'))
        json.dump(dict(product=pr['product'], summary=pr['summary'], flags=pr['flags'], sheets=pr['sheets']),
                  open(os.path.join(out, 'pdf_read.json'), 'w'), indent=1, default=str)
        bom = pr['bom']
        S['product'] = S.get('product') or bom['product']
        src_file = _rel(base, pdfs[0]) if sheet_set == 'pdf' else _rel(base, J['dwg'])
        S['pdf'] = dict(pr['summary'], product=pr['product'], file=os.path.basename(src_file), source=sheet_set)
        # "vs drawing" for a sheet set (owner, 18 Dec 2026: 'need accuracy score too'): the share of component sheets read in full -
        # name, quantity, material and three sizes, exactly as written. A material the MBF cannot cost is still read; a sheet whose
        # sizes or quantity are unclear is not counted.
        comps = [p for p in pr['bom']['parts'] if p['role'] != 'assembly']
        full = [p for p in comps if not any(f.startswith(('sizes unclear', 'quantity', 'no material', 'title block empty')) for f in p['pdf']['flags'])]
        tb = [f for p in comps for f in p['pdf']['flags'] if f.startswith('title block empty')]
        empty = len(tb)
        filled = sum(1 for f in tb if 'taken from sheet' in f)          # D-72: material and quantity from a twin sheet, to confirm
        S['vs_drawing'] = dict(score=round(100 * len(full) / len(comps)) if comps else 0, by=f'{sheet_set} sheets', sheets_read=len(full), sheets=len(comps),
                               title_blocks_empty=empty, title_blocks_filled_from_twin=filled,
                               sizes_confirmed_by_line=pr['summary']['sizes_drawn'], sizes_checked=pr['summary']['sizes_drawn'] + pr['summary']['sizes_not_checked'])
        from . import draft_check as DC                  # only values the MBF can cost (stocked boards, known materials); no size rule
        bom, dc = DC.check(bom, pb_path, apply_rules=False)
        bom['draft_checked'] = True
        # D-77: the sheets code could not complete go to Claude (only when the costing asked for AI): proposals a person accepts
        if use_llm and ST.get('pdf', 'ai_check') and any(PA_needs(p) for p in bom['parts']):
            from . import pdf_ai as PA
            from .gateway import FileStore, Gateway
            g = gateway or Gateway(store=FileStore(os.path.join(ROOT, '.llm_cache', 'answers.json'), os.path.join(out, 'llm_calls.json')))
            mark('0p AI check of incomplete sheets')
            try:
                ai = PA.propose(bom, pr, os.path.join(out, 'pdf_pages'), g, open(src_file, 'rb').read(), log)
            except Exception as e:                       # the AI check never stops the costing
                ai = dict(error=f'{type(e).__name__}: {str(e)[:300]}')
            S['pdf_ai'] = ai
            S['llm_usage'] = g.summary()
            done('0p AI check of incomplete sheets', **{k: v for k, v in ai.items() if isinstance(v, (int, str))})
            if ai.get('proposals') and not ai.get('applied'):
                S['questions'] = (S.get('questions') or []) + [f"AI proposals for {ai['proposals']} incomplete sheet{'s' if ai['proposals'] != 1 else ''}: "
                                                               'check and accept them on the Costing page (name, quantity, material, with where they were seen).']
        json.dump(bom, open(os.path.join(out, 'parts_from_pdf.json'), 'w'), indent=1, default=str)
        unclear = [f"{f['part']} (PDF page {f['page']}): {f['msg']}" for f in pr['flags'] if 'material' not in f['msg']]
        S['questions'] = (S.get('questions') or []) + pr['questions'] + unclear + dc['questions']
        use_llm = False                                    # nothing in a PDF costing goes to the AI
        done('0p read the PDF sheets (code)', component_sheets=pr['summary']['component_sheets'], pieces=pr['summary']['pieces'],
             unclear=pr['summary']['unclear'], sizes_on_their_line=pr['summary']['sizes_drawn'], not_costed=len(dc['not_costed']))

    # ---------------- Claude through the gateway (D-14): only when asked for, and only via ladder/gateway.py
    from .gateway import BudgetExceeded, FileStore, Gateway
    if use_llm:
        gw = gateway or Gateway(store=FileStore(os.path.join(ROOT, '.llm_cache', 'answers.json'), os.path.join(out, 'llm_calls.json')))
    # ---------------- stage 0b (step 2): read the notes and pictures once; suggestions for the person who acknowledges them
    from .gateway import drawing_allowed
    agents_on = bom is None and not J.get('key_numbers') and ST.get('llm', 'agents') and drawing_allowed(dwg_sha)
    if gw is not None and inv and not agents_on:        # the agents' readers (D-20 step 2) read the notes themselves
        from . import notes_reader as NR
        try:
            n2 = NR.read(inv, gw, dwg_sha)
        except BudgetExceeded as e:
            S['blocked'] = f'Claude: {e}'; return finish()
        json.dump(n2, open(os.path.join(out, 'notes_facts.json'), 'w'), indent=1, default=str)
        done('0b notes (Claude)', status=n2['status'], read=len(n2['notes']), **({'note': n2['note']} if n2.get('note') else {}))
    if until == 0:          # reader step: notes, lists and pictures only (no parts file needed yet)
        if inv:
            open(os.path.join(out, 'notes_to_read.md'), 'w', encoding='utf-8').write(notes_md(inv))
            S['outputs'] = ['notes_to_read.md', 'work/inventory.json', 'work/img/']
        return finish()
    # ---------------- an AI costing from a drawing alone, on a drawing that may not go to the AI: say so plainly (owner, 10 Dec 2026:
    # the run used to fall into the person-reads-the-notes route and looked "stuck at the planner")
    if bom is None and not J.get('key_numbers') and gw is not None and inv and ST.get('llm', 'agents') and not drawing_allowed(dwg_sha):
        mark('2 readers (Claude)'); mark('2 readers (Claude)', 'stopped')
        S['blocked'] = ('AI reading of buyer drawings is off until the DX lead approves it (setting llm.send_drawing_content). '
                        'Add the parts file to cost this drawing without AI.')
        return finish()
    # ---------------- steps 3-4 (D-14): no parts file, but key numbers -> parts from the template; rules size them below
    if bom is None and J.get('key_numbers'):
        from . import generate as GEN
        try:
            g = GEN.generate(_load(_rel(base, J['key_numbers'])))
        except GEN.TemplateError as e:
            S['blocked'] = f'key numbers / template: {e}'; return finish()
        json.dump(g, open(os.path.join(out, 'generated_parts.json'), 'w'), indent=1, default=str)
        done('3-4 generate', template=g['bom']['generated_from']['template'], generated=g['generated'], missing=len(g['missing']))
        if g['missing']:
            S['blocked'] = ("R&D formulas missing in the template for: " + '; '.join(f"{m['role']} ({m['why']})" for m in g['missing'])[:900] +
                            ' - add them to standards/templates (pull request + holdout gate), or upload a parts file')
            return finish()
        bom = g['bom']
    # a saved AI draft costed again without the agents (product.json "draft_from_file": true, 11 Dec 2026): it keeps the
    # draft treatment (drawn items left unexplained are flags, not a stop), as when the agents drafted it in the same run
    if bom is not None and J.get('draft_from_file') and bom.get('drafted_from'):
        S['draft'] = dict(by='file', patterns=(bom['drafted_from'] or {}).get('patterns') or [], parts=len(bom['parts']))
        if not bom.get('draft_checked'):                 # the same step 5c as when the agents drafted it (16 Dec 2026: a saved draft
            from . import draft_check as DC              # skipped it, so its boards were never set to stocked thicknesses)
            bom, dc = DC.check(bom, pb_path, apply_rules=J.get('rnd_sizing', True) is not False and ST.get('llm', 'draft_mode') != 'as_drawn')
            S['questions'] = (S.get('questions') or []) + dc['questions']
            done('5c check the draft (code)', fixed=len(dc['fixed']), not_costed=len(dc['not_costed']))
        if views and segs and ST.get('register', 'on'):
            views, reg = RC.register_views(bom, views, segs)
            if reg: done('4b register views (code)', moved=reg)
    # ---------------- multi-agent run (D-20): a DWG alone -> readers, planner, drafter, resolve loop; the result is a draft
    if bom is None and gw is not None and inv and dwg_json and agents_on:
        from . import agents as AG
        try:
            d = AG.run(J, base, work, out, inv, segs, dwg_json, dwg_sha, gw, rules, std, log, views_given=views, res=res, cres=cres, mark=mark)
        except BudgetExceeded as e:
            S['blocked'] = f'Claude: {e}'; return finish()
        names = list(d['stages'])
        for k, v in d['stages'].items():
            if d.get('blocked') and k == names[-1]:
                S['stages'][k] = v; mark(k, 'stopped', **v)        # the step that stopped the draft
            else:
                done(k, **v)
        S['questions'] = d['questions']
        if d.get('blocked'):
            S['blocked'] = d['blocked']; return finish()
        S['draft'] = d['draft']; bom = d['bom']; views = d['views']
        # step 5c (code, D-29): only values the MBF can cost go into it; the rest is asked to R&D
        from . import draft_check as DC
        mark('5c check the draft (code)')
        bom, dc = DC.check(bom, pb_path, apply_rules=J.get('rnd_sizing', True) is not False and ST.get('llm', 'draft_mode') != 'as_drawn')
        json.dump(dc, open(os.path.join(out, 'draft_check.json'), 'w'), indent=1, default=str)
        bom['draft_checked'] = True
        json.dump(bom, open(os.path.join(out, 'parts_checked.json'), 'w'), indent=1, default=str)
        S['questions'] = (S.get('questions') or []) + dc['questions']
        if ST.get('snap', 'on') and views and dwg_json:     # snap the draft's edges to the drawing's dimensions (off by default)
            from . import dim_snap as DS, entities as EN
            bom, snap_log = DS.snap(bom, views, EN.build(dwg_json, segs)['dims'])
            S['snap'] = dict(edges=sum(1 for x in snap_log if 'axis' in x), sizes=[x for x in snap_log if 'field' in x][:40])
        done('5c check the draft (code)', fixed=len(dc['fixed']), not_costed=len(dc['not_costed']))
        json.dump(dict(views=views), open(os.path.join(out, 'views_draft.json'), 'w'), indent=1)
    if bom is None and not J.get('key_numbers') and gw is not None and ST.get('llm', 'agents') and not drawing_allowed(dwg_sha):
        S['blocked'] = ('no parts file: drafting the breakdown with the AI sends the drawing to Claude, which is off '
                        '(llm.send_drawing_content, D-02 amendment waiting for the DX lead) - upload a parts file instead')
        return finish()
    if bom is None and gw is not None and inv:
        from . import generate as GEN
        try:
            k3 = GEN.suggest(inv, gw, dwg_sha)
        except BudgetExceeded as e:
            S['blocked'] = f'Claude: {e}'; return finish()
        json.dump(k3, open(os.path.join(out, 'key_numbers_suggestion.json'), 'w'), indent=1, default=str)
        done('3 key numbers (Claude)', status=k3['status'])
        S['blocked'] = 'no parts file and no key numbers: confirm the key numbers on the Product page (Claude suggestion in key_numbers_suggestion.json) or upload a parts file'
        return finish()
    if bom is None: raise SystemExit('product.json has no "bom" (parts file) and no "key_numbers": write one first (docs/engine/READER_GUIDE.md), or run with --until 0 to list the notes.')
    if S.get('draft') or S.get('pdf') or S.get('pdf_parts'):   # S1 (16 Dec 2026): an AI draft (or a PDF set) gets finishing it left out; unpriced hardware is asked
        from . import finish as FIN
        fq = FIN.assign(bom)
        S['questions'] = (S.get('questions') or []) + fq
        done('5d finishing (code)', assemblies=sum(1 for p in bom['parts'] if p.get('role') == 'assembly' and p.get('fin')),
             members=sum(1 for p in bom['parts'] if p.get('fin_member')), questions=len(fq))
    if S.get('draft'):
        # D-52 (17 Dec 2026): R&D's general (Tier 1) conventions on the as-drawn draft; with R&D sizing off, the veneer species only
        from . import general_sizes as GS
        ack = bom.get('notes_ack') or {}                # how the AI applied each note: names the species it read
        facts = ' '.join(str(v) for v in (ack.values() if isinstance(ack, dict) else [a.get('text') for a in ack if isinstance(a, dict)]))
        glog, gq = GS.apply(bom, facts, rnd_sizing=J.get('rnd_sizing', True) is not False)   # off: the veneer species only
        S['general_sizes'] = glog
        S['questions'] = (S.get('questions') or []) + gq
        locked = GS.lock_drawn(bom)                       # sizes cited from the drawing: rules may only flag them from here
        done('5e R&D general sizes (code)', changes=len(glog), locked_from_drawing=locked)
    rungs = [0, 1, 2]
    if (S.get('pdf') or S.get('pdf_parts')) and (not inv or bom.get('from_pdf')):
        rungs = [1, 2]       # a sheet set (PDF, or an R&D DWG read layout by layout, D-78): each sheet's notes are read with its sheet
    elif not inv and allow_no_dwg:
        rungs = [1, 2]
        done('0 read', skipped='NO DWG: notes, lists and pictures were NOT read (allowed only for regression checks)')

    # ---------------- the owner's switch (10 Dec 2026): R&D's sizing rules on (default) or the sizes as read from the drawing only.
    # Off: every part's T, W and L are locked, so a rule may only FLAG what it would change (setf, A16), and the buyer habits are skipped.
    rnd_sizing = J.get('rnd_sizing', True) is not False or bool(S.get('pdf') or S.get('pdf_parts'))   # a PDF set: R&D's own sizes, locked; the switch does not apply
    S['rnd_sizing'] = rnd_sizing
    if J.get('supplier'): S['supplier'] = J['supplier']
    drawn_log = []
    if not rnd_sizing:
        bom = copy.deepcopy(bom)
        for p in bom['parts']:
            if p.get('role') != 'assembly':
                for k, v in (drawn_size(p) or {}).items():        # the costing sizes in a parts file (AI draft or R&D's) carry
                    if v != p.get(k):                             # R&D's spares: off means the drawn (net) size instead
                        drawn_log.append(dict(pass_no='0', code='L1', rule='R&D sizing off: size as drawn', conf='High', part=p['name'],
                                              field=k, old=p.get(k), new=v, msg='net drawn size (no R&D spare)'))
                        p[k] = v
                p['locked'] = dict(p.get('locked') or {}, **{k: 'drawing size (R&D sizing rules switched off)' for k in ('T', 'W', 'L')})
        S['drawn_sizes'] = len(drawn_log)

    # ---------------- stages 1-2
    mark('1-2 parts and material')
    from .checks import DRAFT_RUNGS
    table = DRAFT_RUNGS if S.get('draft') or S.get('pdf') or S.get('pdf_parts') else None      # an AI draft or a PDF set: no product- or buyer-learnt rule (checks.DRAFT_RUNGS)
    r = LAD.run(bom, rules, std, inv, rungs=rungs, table=table)
    done('1-2 parts and material', passes=len(r['passes']), fixes=len(r['log']), flags=len(r['open']))
    if r['stopped']:
        S['blocked'] = f"{r['stopped']}: " + '; '.join(o['msg'][:120] for o in r['open'] if o['sev'] == 'BLOCK')[:900]
        S['open'] = r['open']; return finish()
    b = r['bom']; log_all = drawn_log + list(r['log']); flags = list(r['open'])
    from . import studio as STU                       # files for the platform's Costing studio screen
    rec_parts, studio_checked = None, False
    if until < 3:
        STU.write(out, b, flags=flags, log=log_all); return finish()

    # ---------------- stages 3-4: redraw + reconcile
    stage4_block = []
    if views and segs and S.get('draft') and dwg_json and ST.get('proof', 'on'):
        # D-62: an AI draft's sizes proven against the drawing (code). Snapping moves whole assembly copies (sizes kept) when the
        # crew has not already done it; the proof of every part goes into the breakdown and proof.json, the share into "Proven 1:1"
        from . import proof as PF
        mark('5f prove the sizes (code)')
        from dtxt import get as _dget
        _, ptexts, praw = _dget(dwg_json[:-len('.json')])
        pdims = PF.dims_from_raw(praw)
        b = copy.deepcopy(b)
        pr, ps, moved = PF.run(b, views, segs, pdims, do_snap=not b.get('proof_snapped'), texts=ptexts)
        b['proof_snapped'] = True
        for p in b['parts']:
            if p['id'] in pr: p['proof'] = {f: dict(status=x['status'], by=x['by'][:2], size=x['size']) for f, x in pr[p['id']].items()}
        json.dump(dict(summary=ps, parts=pr, moves=moved), open(os.path.join(out, 'proof.json'), 'w'), indent=1, default=str)
        S['proof'] = dict({k: ps[k] for k in ('sizes', 'proven', 'pct', 'by_status', 'copies_short')}, work=ps['work'][:30])
        done('5f prove the sizes (code)', proven_pct=ps['pct'], not_proven=ps['sizes'] - ps['proven'], copies_moved=len(moved))
    if views and segs:
        mark('3 redraw')
        RD.write_dxf(b, views, os.path.join(out, 'redraw.dxf')); RD.draw_png(b, views, segs, os.path.join(out, 'redraw_vs_dwg.png'), S['product'])
        RD.write_dwg(os.path.join(out, 'redraw.dxf'), os.path.join(out, 'redraw.dwg'))
        dims = None
        if dwg_json:                                       # written dimensions: a part whose drawn size is dimensioned is high confidence
            from dtxt import get as _dtxt
            dims = _dtxt(dwg_json[:-len('.json')])[2]
        rec = RC.run(b, views, segs, dims=dims); rec_parts, studio_checked = rec['parts'], True
        # "vs drawing" (owner, 10 Dec 2026): from the drawing alone - drawn lines the parts explain, and parts whose outline is drawn
        ex = [v['explained'] for v in rec['views'].values() if v.get('explained') is not None]
        # drawing lines the parts explain = a share of ALL drawn lines (each view weighted by its drawn length). Until 15 Dec 2026 it
        # was the plain average of the views, so a 12-line outline view counted as much as a 6,000-line section (DR1 run 23: 29 % vs 45 %)
        wl = [(v['explained'], v.get('drawing_len') or 0) for v in rec['views'].values() if v.get('explained') is not None]
        # parts that are never on a drawing (pallet skids, a rule's or habit's klos marked no_geo) are not part of "vs drawing"
        off_drawing = {p['id'] for p in b['parts'] if p.get('no_geo') or str(p.get('role') or '').startswith('skid')}
        boxed = [x for x in rec['parts'] if x.get('shape', 'box') == 'box' and x['id'] not in off_drawing]
        # a part with no box at all is not drawn anywhere: it counts as not backed (before 17 Dec 2026 it was left out of the score)
        placed = {x['id'] for x in rec['parts']}
        boxed += [dict(id=p['id'], name=p['name'], best=0) for p in b['parts']
                  if p.get('role') != 'assembly' and p.get('qty') and p['id'] not in placed and p['id'] not in off_drawing]
        backed = [x for x in boxed if x['best'] >= ST.get('measure', 'accept')]
        # every copy drawn: a part with qty 4 and 2 boxes leaves 2 pieces off the redraw (DR1 run 35: 2 of 4 feet in the plan)
        want = {p['id']: int(round(float(p['qty']))) for p in b['parts'] if p.get('role') != 'assembly' and p.get('qty') and p['id'] not in off_drawing}
        have = {p['id']: len(p.get('geo') or []) for p in b['parts']}
        short = [(p['name'], have.get(p['id'], 0), want[p['id']]) for p in b['parts'] if p['id'] in want and have.get(p['id'], 0) < want[p['id']]]
        if ex and boxed and placed:                        # placed: some part has a box (a parts file without any is not scored)
            tot = sum(l for _, l in wl)
            lines_pct = round(100 * sum(e * l for e, l in wl) / tot) if tot else round(100 * sum(ex) / len(ex))
            parts_pct = round(100 * len(backed) / len(boxed))
            copies_pct = round(100 * sum(min(have.get(k, 0), n) for k, n in want.items()) / max(1, sum(want.values())))
            S['vs_drawing'] = dict(score=round((lines_pct + parts_pct + copies_pct) / 3), lines_explained=lines_pct, parts_backed=parts_pct,
                                   copies_drawn=copies_pct, lines_explained_view_average=round(100 * sum(ex) / len(ex)),
                                   parts=len(boxed), not_backed=[x['name'] for x in boxed if x['best'] < ST.get('measure', 'accept')][:20],
                                   copies_missing=[f'{n}: {h} of {w}' for n, h, w in short][:20])
        hw = HD.classify(HD.detect(segs, views), b, views); sug = HD.suggest(hw)
        clo = RC.closure(rec, views, b, hw, res)
        if clo: RC.crops(clo, views, segs, os.path.join(out, 'stage4_clusters.png'))
        unres = [c for c in clo if c['resolved'] == 'UNRESOLVED']
        f6, rows6 = [], []
        if dwg_json:
            conv = CV.read(dwg_json, segs, views)
            f6, rows6 = CV.check(conv, b, views, Finding, res=cres)
            pv = [v for v in (J.get('plan_views') or list(views)) if v in views]
            CV.draw(segs, conv, views, os.path.join(out, 'hatch_sections.png'), pv, rows=rows6, dpi=80)
        cvn, cvn_rows = RC.cost_vs_net(b, Finding)
        flags += [vars(x) for x in RC.findings(rec, Finding) + cvn if x.sev != 'PASS']
        done('3 redraw', parts=len([p for p in b['parts'] if p.get('geo')]), missing_geo=[p['name'] for p in RD.missing_geo(b)])
        done('4 reconcile', explained={k: v['explained'] for k, v in rec['views'].items()}, clusters=len(clo), unresolved=len(unres),
             sections=len(rows6), sections_uncovered=len(f6), bolts_drawn=sug['bolts_total'])
        json.dump(dict(clusters=clo, sections=rows6, support=rec['parts'], cost_vs_net=cvn_rows), open(os.path.join(work, 'stage4.json'), 'w'), indent=1, default=str)
        stage4_block = [f"cluster {c['view']} {c['at']} {c['length']} mm" for c in unres] + [f['msg'][:140] for f in map(vars, f6)]
    else:
        sug = None
        done('3-4 redraw and reconcile', skipped=('parts from the PDF sheets: each size is the sheet\'s own, checked against its dimension line when read'
                                                 if S.get('pdf') else 'no views file or no DWG: the parts were NOT checked against the drawing'))
    if stage4_block and gw is not None and not S.get('draft'):      # a draft already had its resolve loop (D-20 step 5)
        from . import exceptions as EX
        try:
            e6 = EX.ask(EX.items(clo, rows6), views, segs, b, gw, dwg_sha, labels=(inv or {}).get('labelled_dims') or [])
        except BudgetExceeded as e:
            S['blocked'] = f'Claude: {e}'; return finish()
        json.dump(e6, open(os.path.join(out, 'exception_proposals.json'), 'w'), indent=1, default=str)
        done('6 exceptions (Claude)', status=e6['status'], asked=e6.get('asked', 0), proposals=len(e6['proposals']), **({'note': '; '.join(e6['notes'])} if e6.get('notes') else {}))
    if stage4_block and S.get('draft'):
        # a Claude draft is costed even with items left unexplained: they are listed as questions and flags, the costing is a
        # proposal a person accepts (D-20). A person's own parts file still stops here until every item is explained.
        flags += [dict(sev='FLAG', code='D20', msg=f'draft: drawn item not explained by any part - {x}', part=None) for x in stage4_block]
        S['draft']['unexplained_left'] = len(stage4_block)
    elif stage4_block:
        STU.write(out, b, views, segs, rec_parts, flags, log_all, checked=True)
        S['blocked'] = f"stage 4: {len(stage4_block)} unexplained items - add the missing part or write a resolution: " + '; '.join(stage4_block[:12])
        return finish()
    if until < 5:
        STU.write(out, b, views, segs, rec_parts, flags, log_all, checked=studio_checked); return finish()

    # ---------------- stage 5: hardware layer, buyer habits, cost, MBF
    mark('5 cost')
    if sug:
        f5 = HD.findings(sug, b, Finding); flags += [vars(x) for x in f5 if x.sev != 'PASS']
        kw = (J.get('bolt_line_keyword') or '').lower()
        for h in b['hardware'] if kw else []:
            if kw in h[0].lower() and h[1] < sug['bolts_total']:
                log_all.append(dict(pass_no='5', code='R5', rule='hardware layer: drawn bolt count', conf='Medium', part=h[0], field='qty', old=h[1], new=sug['bolts_total'], msg='drawn threaded fasteners'))
                h[3] = f"{h[3]}; stage 4 hardware layer: {sug['bolts_total']} threaded fasteners drawn (was {h[1]})"; h[1] = sug['bolts_total']
    dual = []
    if std and not rnd_sizing and not S.get('draft') and not (S.get('pdf') or S.get('pdf_parts')):
        flags.append(dict(code='L1', sev='FLAG', msg='R&D sizing rules are switched off: buyer layout habits were not applied (sizes as read from the drawing)', part='', change={}, rule='owner switch', conf='High'))
    if std and rnd_sizing and not S.get('draft') and not (S.get('pdf') or S.get('pdf_parts')):       # buyer layout habits: a person's parts file only, never an AI draft or a PDF set
        fl, dual = RL.apply(b, std, Finding)
        for f in fl:
            if f.sev == 'FIX':
                field = next(iter(f.change), '') if f.change else ''
                old = next((d['drawn_cost'] for d in dual if d['part'] == _pname(b, f.part) and d['field'] == field), None)
                log_all.append(dict(pass_no='5', code=f.code, rule=f.rule, conf=f.conf, part=_pname(b, f.part), field=field, old=old, new=f.change.get(field) if field else None, msg=f.msg))
            else: flags.append(vars(f))
    r5 = LAD.run(b, rules, std, inv, rungs=[1, 3], table=table); final = r5['bom']; log_all += r5['log']; flags += r5['open']
    # rung 1 runs twice (stages 1-2 and 5): the same flag is shown once (17 Dec 2026: every message appeared twice on a part)
    _seen = set(); flags = [f for f in flags if not ((f.get('code'), f.get('msg'), f.get('part')) in _seen or _seen.add((f.get('code'), f.get('msg'), f.get('part'))))]
    pk = J.get('packing_rows')
    if pk: final['packing'] = dict(final.get('packing', {}), set_rows=dict(carton_rate=J.get('carton_rate', 25000), rows=pk))
    elif std and std.get('packing_set') and not (final.get('packing') or {}).get('set_rows'):
        p = std['packing_set']
        rows = ([['AKSESORIS', 1, p['aksesoris']]] if p.get('aksesoris') else []) + [[lab] + list(p[k]) for k, lab in (
            ('polyfoam_stiker', 'POLYFOAM / STIKER'), ('corner_honeycomb', 'CORNER HONEYCOMB'), ('middle_styrofoam', 'MIDDLE STYROFOAM'), ('pengikat', 'PENGIKAT STRAPING BAND')) if p.get(k)]
        final['packing'] = dict(final.get('packing', {}), set_rows=dict(carton_rate=p.get('carton_rate', 25000), rows=rows))
    llm = None
    if gw is not None and (not S.get('draft') or ST.get('llm', 'reviser_on_drafts')):    # an AI draft: no reviser by default (D-28)
        from . import llm as LLM
        try:
            llm = LLM.revise(final, [f for f in flags if f.get('sev') == 'FLAG'], gateway=gw)
        except BudgetExceeded as e:                         # the reviser only suggests: at the cap, cost without it
            llm = dict(status='skipped', note=f'not asked: {e}', applied=[], n_changes=0, n_questions=0, applied_n=0)
        json.dump(llm, open(os.path.join(out, 'llm_proposals.json'), 'w'), indent=1, default=str)
        if llm.get('applied'): log_all += llm['applied']
        S['llm'] = {k: llm.get(k) for k in ('status', 'model', 'n_changes', 'n_questions', 'applied_n', 'note')}
    json.dump(final, open(os.path.join(out, 'bom_final.json'), 'w'), indent=1, default=str)
    xl = os.path.join(out, 'MBF_costing.xlsx')
    priced, unpriced = PR.price_hardware(final, pb_path)            # hardware lines without a price, from the price list
    if unpriced: S['questions'] = (S.get('questions') or []) + [f"{len(unpriced)} hardware lines have no price and cost 0: {', '.join(map(str, unpriced[:12]))}. Add them to the price list on the Master data page."]
    S['pricing'] = dict(pb_used, hardware_priced=len(priced), hardware_unpriced=len(unpriced))
    rc = MBF.build(final, xl, price_book=pb_path)
    totals = read_totals(xl) if os.path.exists(xl) else {}
    if os.path.exists(xl):      # the as-drawn sheet is added with openpyxl, which drops cached values: recalculate again
        AD.write_sheet(xl, final)
        subprocess.run([sys.executable, MBF.RECALC, xl, '200'], capture_output=True, text=True)
    REP.write(os.path.join(out, 'ladder_report.xlsx'), {'run': dict(res=dict(r5, log=log_all, open=flags), score=None, inv=inv, recalc=rc)})
    json.dump(dict(log=log_all, flags=flags, dual=dual), open(os.path.join(out, 'changes.json'), 'w'), indent=1, default=str)
    errors_at = {t: (e.get('locations') or [])[:8] for t, e in (rc.get('error_summary') or {}).items()}
    if rc.get('total_errors'):                             # where the MBF went wrong, so a person (or the maintainer) can look
        where = '; '.join(f"{t} at {', '.join(map(str, locs))}" for t, locs in errors_at.items())
        roots = error_roots(xl)                            # the first broken lines and prices: where the totals' errors come from
        if roots: where = 'first: ' + '; '.join(roots[:6]) + ' | totals: ' + where
        flags.append(dict(code='M1', sev='FLAG', part='', rule='MBF recalculation', conf='High', change={},
                          msg=f"The MBF has {rc['total_errors']} formula errors ({where}): prices that depend on them are not reliable"))
    done('5 cost', recalc=rc.get('status'), formula_errors=rc.get('total_errors'), errors_at=errors_at, totals=totals, flags=len(flags), rule_changes=len(log_all))
    STU.write(out, final, views, segs, rec_parts, flags, log_all, checked=studio_checked, xlsx=xl)
    S['outputs'] = [f for f in sorted(os.listdir(out)) if os.path.isfile(os.path.join(out, f))]

    # ---------------- score (only after the costing exists)
    if J.get('rnd') and J['rnd'].get('pdf'):           # F5 (D-67): R&D's working-drawing PDF as the answer key: parts only, no price
        from . import score as SC, pdf_sheets as PDF
        sc = SC.score(final, PDF.answer_key(PDF.read(_rel(base, J['rnd']['pdf']))))
        json.dump(dict(agg=sc['agg'], rows=sc['rows'], extra=sc['extra'], price={}, answer_key='pdf'), open(os.path.join(out, 'score.json'), 'w'), indent=1, default=str)
        S['score'] = dict(agg=sc['agg'], price={}, answer_key='pdf')
    elif J.get('rnd'):
        from . import score as SC
        rp = _rel(base, J['rnd']['file'])
        sc = SC.score(final, SC.rnd_lines(rp, J['rnd']['sheet']))
        try: rt = read_totals(rp, J['rnd']['sheet'])
        except Exception: rt = {}
        price = {k: dict(engine=totals.get(k), rnd=rt.get(k), diff_pct=round(100 * (totals[k] - rt[k]) / rt[k], 1))
                 for k in ('dm', 'selling') if isinstance(totals.get(k), (int, float)) and isinstance(rt.get(k), (int, float)) and rt[k]}
        json.dump(dict(agg=sc['agg'], rows=sc['rows'], extra=sc['extra'], price=price), open(os.path.join(out, 'score.json'), 'w'), indent=1, default=str)
        S['score'] = dict(agg=sc['agg'], price=price)
    return finish()


def notes_md(inv):
    L = ['# Notes to read before writing the parts file', '', f"{inv['summary']['n_notes']} texts in the DWG; {inv['summary']['n_must_read']} must be acknowledged in notes_ack, plus {inv['summary']['n_pictures']} pictures.", '',
         '| ID | Kind | Where | Text |', '|---|---|---|---|']
    for n in inv['must_read']:
        where = ('block ' + str(n.get('block'))) if n.get('block') else str(n.get('at', ''))
        L.append(f"| {n['id']} | {n['kind']} | {where} | {n['text'].replace(chr(10), ' / ').replace('|', '/')[:400]} |")
    for p in inv['pictures']:
        L.append(f"| {p['id']} | picture | {p.get('at')} | {'work/img/' + os.path.basename(p['png']) if p.get('png') else 'not decoded - open the DWG in CAD'} |")
    if inv['underlays']: L += ['', 'Underlays (open in CAD): ' + ', '.join(str(u.get('file')) for u in inv['underlays'])]
    if inv['labelled_dims']: L += ['', 'Labelled sizes: ' + '; '.join(inv['labelled_dims'][:80])]
    return '\n'.join(L) + '\n'


def _pname(b, pid):
    return next((p['name'] for p in b['parts'] if p['id'] == pid), pid)


TOT = dict(dm='W278', price='W283', added='W284', selling='W288', fx='W276')
TOT_KEY = dict(dm='total_dm', price='price', added='added', selling='selling', fx='fx')   # the summary label each total is read from


def error_roots(xlsx):
    """Where an MBF's formula errors start (17 Dec 2026: the message listed AC1, AD1, AT3: the totals at the top of the form,
    not the cause): errors on the part, veneer and hardware lines (rows 18-263, with the line's name) and in the price
    sheets, in sheet order. [] when the file cannot be read."""
    try:
        import openpyxl
        wb = openpyxl.load_workbook(xlsx, data_only=True)
    except Exception:
        return []
    bad = lambda v: isinstance(v, str) and v.startswith('#') and v[1:4] in ('VAL', 'N/A', 'REF', 'DIV', 'NAM', 'NUM')
    out = []
    if 'Tgl - Ket' in wb.sheetnames:
        ws = wb['Tgl - Ket']
        for r in range(18, 264):
            cells = [c.coordinate for c in ws[r][:30] if bad(c.value)]
            if cells: out.append(f"row {r} '{ws[f'B{r}'].value or ''}' ({ws[cells[0]].value} in {', '.join(cells[:3])})")
    for name in ('Matrix Price', 'Master Harga', 'Database'):
        if name in wb.sheetnames:
            cells = [c for row in wb[name].iter_rows() for c in row if bad(c.value)]
            if cells: out.append(f"{name} {', '.join(c.coordinate for c in cells[:4])} ({cells[0].value})")
    return out


def drawn_size(p):
    """{W, L} of a part as drawn: its net drawn box (geo, no spare). The box's three extents are matched to the part's
    own T, W and L by rank, so a part keeps which side is its width and which its length; T stays the part's own (the
    stocked board thickness). None without a drawn box."""
    g = (p.get('geo') or [None])[0]
    if not g or len(g) != 6 or not all(isinstance(x, (int, float)) for x in (p.get('T'), p.get('W'), p.get('L'))): return None
    ext = sorted([abs(g[1] - g[0]), abs(g[3] - g[2]), abs(g[5] - g[4])])
    if ext[0] <= 0: return None
    order = sorted(('T', 'W', 'L'), key=lambda k: p[k])            # the part's sides, smallest first
    size = dict(zip(order, (round(e, 1) for e in ext)))
    return {k: size[k] for k in ('W', 'L')}


def read_totals(xlsx, sheet='Tgl - Ket'):
    import openpyxl
    wb = openpyxl.load_workbook(xlsx, data_only=True, read_only=True)
    ws = wb[sheet if sheet in wb.sheetnames else wb.sheetnames[0]]
    # a number, or None: a cell error ("#VALUE!", "#N/A") or text is never passed on as a price (owner, 10 Dec 2026:
    # one such value broke every list on the platform); the cell errors themselves are recorded by the costing stage
    num = lambda v: round(v, 4) if isinstance(v, (int, float)) and not isinstance(v, bool) else None
    from . import mbf_read as MR                         # found by label: R&D's sheets are not always the template's rows
    cells = MR.summary_cells(ws)
    out = {k: num(MR.value(ws, cells, TOT_KEY[k])) for k in TOT}
    out['dm'] = num(MR.direct_material(ws, cells))
    if out['price'] is None: out['price'] = num(MR.value(ws, cells, 'total_price'))   # R&D's revision: no PRICE line before added cost
    return out


def summary_md(S):
    L = [f"# Run summary: {S['product']}", f"Started {S['started']} · engine {S['engine']} · rulebook {S['rulebook']['version']} ({S['rulebook']['sha']}) · "
         f"buyer table {S['buyer_table'] or 'none'} · price book {S['price_book'] or 'template month'}{' · IN-SAMPLE' if S['in_sample'] else ''}",
         f"Settings: {S['settings']['file'] or 'defaults'}; changed from v0.9: {', '.join(S['settings']['changed']) or 'none'}", '']
    if S.get('blocked'): L += [f"**BLOCKED** - {S['blocked']}", '']
    L += ['| Stage | Result |', '|---|---|'] + [f"| {k} | {json.dumps(v, default=str)[:300]} |" for k, v in S['stages'].items()]
    if S.get('prediction'): L += ['', f"Prediction (written before the R&D sheet): {S['prediction']}"]
    if S.get('score'):
        a = S['score']['agg']
        L += ['', f"Score vs R&D: identified {a['identified']:.0%}, material {a['mat']:.0%}, size {a['size']:.0%}, qty {a['q']:.0%}, part {a['part']:.0%}, precision {a['precision']:.0%}",
              f"Price: {S['score']['price']}"]
    if S.get('llm'): L += ['', f"Claude reviser: {S['llm']}"]
    if S['outputs']: L += ['', 'Files: ' + ', '.join(S['outputs'])]
    return '\n'.join(L) + '\n'


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('product'); ap.add_argument('--until', type=int, default=5, help='stop after this stage: 0 = list the notes only, 2, 4 or 5')
    ap.add_argument('--settings'); ap.add_argument('--llm', action='store_true', help='send open flags to Claude (needs ANTHROPIC_API_KEY)')
    ap.add_argument('--no-dwg', action='store_true', help='run without a DWG (rung 0 skipped) - for checks only, never for a real costing')
    a = ap.parse_args()
    s = run(a.product, a.until, a.settings, a.llm, a.no_dwg)
    print(('BLOCKED: ' + s['blocked']) if s.get('blocked') else 'done', '-', os.path.join(s['out'], 'run_summary.md'))
    sys.exit(2 if s.get('blocked') else 0)
