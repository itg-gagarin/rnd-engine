"""The crew (D-44, owner 11 Dec 2026: "a multi agent approach ... the best possible outcome"): who does what in one run.

  code  MEASURER   board.Board: views, cut pieces from the section hatches with their lengths, dimensions, the tools
  AI    READERS    (unchanged, agents.read_sheets) facts from the notes and the material list, each quoting a drawing text
  AI    PLANNER    (unchanged, agents.plan) which drawn group is which view, the overall size; code places the views
  AI    BUILDER    a tool-using agent: names and assembles the measured pieces, measures what code could not, adds what was
                   never cut; every size cites its source and code refuses a wrong citation (board.audit)
  code  VERIFIER   redraws the breakdown over the drawing (agents.Geometry) and lists drawn lines no part explains, plus the
                   sizes with no source and the measured pieces no part uses
  AI    INSPECTOR  a tool-using agent: takes the verifier's list, looks at the drawing, proposes fixes; code tries each fix on a
                   copy and KEEPS it only when the verifier's count goes down (at most llm.crew_inspect_rounds rounds)
  code  COST       unchanged (rules, MBF form) after the crew, in run_product

The agents talk through the board, not to each other: what one writes, the verifier checks, and the next one gets the
checked result. Nothing an agent says about a size is used unless its source holds."""
import copy, json, os

from .. import settings as ST
from .. import agents as AG
from .. import entities as EN
from .board import Board, _iou

READ_TOOLS = [
    dict(name='list_views', description='The views of the product (name, the two axes each shows, drawn size, how many lines, dimensions and cut pieces).',
         input_schema={'type': 'object', 'properties': {}, 'additionalProperties': False}),
    dict(name='list_pieces', description='The cut solid pieces code measured (id S.., sizes, box in product mm per axis, the view it was cut in, the axis it runs along, whether its length was found), 80 at a time: when the answer says "more", call again with that offset. Optional view filter.',
         input_schema={'type': 'object', 'properties': {'view': {'type': 'string'}, 'offset': {'type': 'integer'}}, 'additionalProperties': False}),
    dict(name='find_dims', description="The drawing's own dimensions (id D.., value, text, position and measured points in product mm). Filter by view, by value (within 0.6 mm), or near a point [across, up] of the view within radius mm.",
         input_schema={'type': 'object', 'properties': {'view': {'type': 'string'}, 'value': {'type': 'number'}, 'near': {'type': 'array', 'items': {'type': 'number'}}, 'radius': {'type': 'number'}}, 'additionalProperties': False}),
    dict(name='measure', description="The drawn lines that cross a straight path through a view, and the gaps between them. axis: the axis the path runs along (one of the view's two axes); at: the path's position on the view's other axis (mm); lo/hi: limits along the path. Each gap gets an id M.. you can cite as a size source.",
         input_schema={'type': 'object', 'properties': {'view': {'type': 'string'}, 'axis': {'type': 'string', 'enum': ['X', 'Y', 'Z']}, 'at': {'type': 'number'}, 'lo': {'type': 'number'}, 'hi': {'type': 'number'}},
                       'required': ['view', 'axis', 'at'], 'additionalProperties': False}),
    dict(name='lines_in', description="The drawn lines inside a box of a view: box = [across_min, across_max, up_min, up_max] in product mm. 'H z=572 x=21..589' is a line along the across axis at up = 572.",
         input_schema={'type': 'object', 'properties': {'view': {'type': 'string'}, 'box': {'type': 'array', 'items': {'type': 'number'}}}, 'required': ['view', 'box'], 'additionalProperties': False}),
    dict(name='find_texts', description='Texts on the drawing (id T.., text) containing a word, e.g. a part name or a material code.',
         input_schema={'type': 'object', 'properties': {'contains': {'type': 'string'}}, 'additionalProperties': False}),
]


REFUSE_AT_MOST = 2       # answers refused for wrong sources before the builder's answer is taken with those sizes unsourced


def drop_bad_sources(board, parts):
    """a size whose cited source does not hold becomes unsourced (the verifier lists it, the inspector looks at it)"""
    for p in parts:
        if p.get('role') == 'assembly': continue
        src = dict(p.get('src') or {})
        for k in ('T', 'W', 'L'):
            got = board.source_value(src.get(k)) if src.get(k) not in (None, 'none') else None
            if src.get(k) not in (None, 'none') and (got is None or not any(abs(float(p.get(k) or 0) - g) <= 1.0 for g in got)): src[k] = 'none'
        p['src'] = src
    return parts


SNAP_CROSS = 1.0        # mm, both cross-section sizes together (a drawer box front 12 x 160 is not the face panel 13 x 159)
SNAP_IOU = 0.3          # a part's box overlapping a measured piece this much, with the same cross-section, IS that piece


def snap_to_pieces(board, parts):
    """Code, after the builder (live DR1 runs 23-27, 15 Dec 2026): the builder kept shortening pieces the drawing cuts at full length
    ('rails between stiles': 347 where the rail is cut 477; counterweight rails 612 where they are cut 692), even when told not to.
    A part whose box overlaps a measured piece (all three sizes read) with the same cross-section takes that piece's length and box.
    A length that cites a written dimension stays (a dimension wins over a measured line). Returns the list of changes."""
    done = []
    # only to a measured length a dimension on the drawing measures exactly (its two points at the piece's ends): a length read
    # through another view moves with that view's placement (DR1: 612 or 692 depending on 2 mm), and a wrong snap is worse than none
    full = [pc for pc in board.pieces if pc['complete'] and board.dim_measures(pc['along'], *pc['box'][pc['along']])]
    for p in parts:
        if p.get('role') == 'assembly' or not p.get('geo'): continue
        g = p['geo'][0]
        if len(g) != 6: continue
        gb = {'X': sorted(g[0:2]), 'Y': sorted(g[2:4]), 'Z': sorted(g[4:6])}
        try: sizes = sorted(float(p[k]) for k in ('T', 'W', 'L'))
        except (TypeError, ValueError, KeyError): continue
        best, bi = None, 0.0
        for pc in full:
            if sum(abs(a - b) for a, b in zip(sizes[:2], pc['sizes'][:2])) > SNAP_CROSS: continue   # not the same cross-section
            i = _iou(gb, pc['box'])
            if i > bi: best, bi = pc, i
        if not best or bi < SNAP_IOU or abs(sizes[2] - best['sizes'][2]) <= 1.0: continue
        lk = max(('T', 'W', 'L'), key=lambda k: float(p[k]))                                     # the field holding the length
        if str((p.get('src') or {}).get(lk, '')).startswith('D'): continue                       # a written dimension stays
        old = p[lk]
        p[lk] = best['sizes'][2]
        b = best['box']; p['geo'] = [[b['X'][0], b['X'][1], b['Y'][0], b['Y'][1], b['Z'][0], b['Z'][1]]] + p['geo'][1:]
        p['src'] = dict(p.get('src') or {}, **{lk: best['id']})
        p['note'] = ((p.get('note') or '') + f' | [code] length {old} -> {p[lk]}: the drawing cuts this piece ({best["id"]}) at full length')[:500]
        done.append(dict(id=p.get('id'), name=p.get('name'), was=old, now=p[lk], piece=best['id']))
    return done


def fill_instances(board, parts, size):
    """A part with qty n needs n boxes, one per piece, or the redraw shows one drawer of seven and "vs drawing" counts the rest as
    unexplained (DR1 run 29, 15 Dec 2026: the builder gave one box per row). Missing boxes come from measured pieces with the same
    sizes that no other part's box covers (the drawing's own copies: left / right rails, every drawer's sides); then from the
    mirror image of a box already placed: across the width (left / right, as before), then front / back and both, which are kept
    only where the drawing shows the box (DR1 run 35, 17 Dec 2026: the back feet and back stiles were never placed, so the plan
    and side views showed 2 of 4 feet). A mirrored copy is refused only when it repeats a box already placed, not when it touches
    another part's box (the builder's boxes overlap by a few mm: the console's fourth side stile was refused on the back panel).
    Returns how many boxes were added."""
    from ..reconcile import supporter
    W = float((size or {}).get('W') or 0); D = float((size or {}).get('D') or 0)
    taken = [g for p in parts for g in (p.get('geo') or [])]
    shows = None                                      # the drawing check, built on first use
    accept = float(ST.get('measure', 'accept'))

    def overlaps(a, b):
        return all(min(a[2 * i + 1], b[2 * i + 1]) - max(a[2 * i], b[2 * i]) > 1 for i in range(3))

    def same(a, b):                                   # the same box: it shares most of its volume with b
        inter = vol = 1.0
        for i in range(3):
            inter *= max(0.0, min(a[2 * i + 1], b[2 * i + 1]) - max(a[2 * i], b[2 * i])); vol *= max(a[2 * i + 1] - a[2 * i], 1e-6)
        return inter >= 0.5 * vol
    added = 0
    for p in parts:
        if p.get('role') == 'assembly' or not p.get('geo'): continue
        try: n, sizes = int(round(float(p.get('qty') or 1))), sorted(float(p[k]) for k in ('T', 'W', 'L'))
        except (TypeError, ValueError, KeyError): continue
        geo = [list(g) for g in p['geo'] if len(g) == 6]
        for pc in board.pieces:
            if len(geo) >= n: break
            if not pc['complete'] or any(abs(a - b) > 1.0 for a, b in zip(sizes, pc['sizes'])): continue
            b = pc['box']; g = [b['X'][0], b['X'][1], b['Y'][0], b['Y'][1], b['Z'][0], b['Z'][1]]
            if any(overlaps(g, t) for t in taken): continue
            geo.append(g); taken.append(g); added += 1
        mirrors = []
        if W: mirrors.append((lambda g: [W - g[1], W - g[0], g[2], g[3], g[4], g[5]], False))
        if D: mirrors.append((lambda g: [g[0], g[1], D - g[3], D - g[2], g[4], g[5]], True))
        if W and D: mirrors.append((lambda g: [W - g[1], W - g[0], D - g[3], D - g[2], g[4], g[5]], True))
        for flip, check in mirrors:
            for g in list(geo):
                if len(geo) >= n: break
                m = flip(g)
                if any(same(m, t) for t in taken): continue
                if check:
                    if shows is None: shows = supporter(board.views, board.segs, size, axis='Y')
                    if shows(m) < accept: continue
                geo.append(m); taken.append(m); added += 1
        p['geo'] = geo
    return added


def _finish_tool(name, description, prompt_name):
    from .. import gateway as G
    return dict(name=name, description=description, input_schema=G.load_prompt(prompt_name)['schema'])


def _sha(x):
    return AG._sha(x)


# ------------------------------------------------------------------ the builder
def build(board, read, pl, J, inv, examples, gw, dwg_sha):
    """The builder agent: returns (Answer, accepted breakdown data or None)."""
    must = [f"{n['id']}: {n['text'][:1500]}" for n in (inv or {}).get('must_read') or []]
    pieces = [board.piece_row(p) for p in board.pieces]
    q = (f"THIS PRODUCT: type {pl['product_type']}, buyer {J.get('buyer') or 'unknown'}, size {json.dumps(pl['size'])}\n"
         'Checked facts (id, kind, statement): ' + json.dumps([{k: f.get(k) for k in ('id', 'kind', 'statement', 'value', 'text_id')} for f in read['facts']]) +
         '\nNotes to acknowledge:\n' + '\n'.join(must) +
         '\n\nVIEWS: ' + board.tool_list_views() +
         f'\n\nMEASURED CUT PIECES ({len(pieces)}): ' + json.dumps(pieces, separators=(',', ':')) +
         # names only: the material and every size come from THIS drawing (17 Dec 2026: no other product's material as a hint)
         '\n\nNAMING PATTERNS (roles and names the engine uses on other products; never their materials or sizes): ' +
         json.dumps(sorted({(p.get('role'), p.get('name')) for e in examples for p in e['bom'].get('parts', []) if p.get('role') != 'assembly'})[:120]) +
         '\nROLE NAMES: ' + ', '.join(AG.role_names(examples)) +
         '\n\nWrite the full parts breakdown of THIS PRODUCT as drawn, then call submit_breakdown.')
    finish = _finish_tool('submit_breakdown', 'Submit the whole parts breakdown (same shape as the engine\'s parts file, plus src and pieces per part). Wrong size sources are refused and sent back.', 'builder')

    refusals = [0]

    def run_tool(name, inp):
        if name == 'submit_breakdown':
            probs = []
            for p in inp.get('parts', []):
                if p.get('role') == 'assembly': continue
                pr, _ = board.audit(p); probs += pr
            if probs and refusals[0] < REFUSE_AT_MOST:
                refusals[0] += 1
                return 'Fix these and submit again:\n' + '\n'.join(probs[:60])
            return ''          # after that the answer is taken and every size whose source does not hold counts as unsourced
        return board.run_tool(name, inp)

    a = gw.agent('builder', q, key_inputs=dict(dwg=dwg_sha, plan=_sha(pl), pieces=_sha(pieces), patterns=[e['code'] for e in examples]),
                 tools=READ_TOOLS + [finish], run_tool=run_tool, finish='submit_breakdown', stage='4 builder (crew)',
                 max_turns=int(ST.get('llm', 'crew_turns')))
    return a


# ------------------------------------------------------------------ the verifier (code)
def verify(board, geo, bom):
    """the issue list the inspector works from, and one number to beat: drawn items unexplained + unsourced sizes + unused pieces"""
    g = geo.check(bom)
    parts = [p for p in bom['parts'] if p.get('role') != 'assembly']
    unsourced, wrong = [], []
    for p in parts:
        pr, un = board.audit(p)
        wrong += pr; unsourced += [f"{p['id']} {p.get('name')} {k}={p.get(k)}" for k in un]
    unused = board.unused_pieces(parts)
    # pieces missing from the redraw (a part with fewer boxes than its quantity) count as problems; a measured piece no part
    # uses is listed but no longer counted, so a fix that invents a part to use one up never scores better (17 Dec 2026)
    short = []
    for p in parts:
        try: q = int(round(float(p.get('qty') or 0)))
        except (TypeError, ValueError): q = 0
        if p.get('geo') is not None and 0 < len(p.get('geo') or []) < q: short.append(f"{p['id']} {p.get('name')}: {len(p['geo'])} of {q} pieces drawn")
    unproven = []
    if getattr(geo, 'proof', None) is not None and ST.get('proof', 'inspector_list'):
        from .. import proof as PF                       # D-62: a size the drawing does not prove is a problem to settle or ask
        names = {p['id']: p.get('name') for p in parts}
        for pid, r in PF.prove(bom, None, None, None, dw=geo.proof).items():
            for f, x in r.items():
                if x['status'] not in PF.PROVEN:
                    unproven.append(f"{pid} {names.get(pid)}: {f} {x['size']:g} {x['status']}" + (f" ({', '.join(x['by'][:2])})" if x['by'] else ''))
    n = (g['n'] if not g['stopped'] else 10 ** 6) + len(unsourced) + len(wrong) + len(short) + len(unproven)
    return dict(n=n, geometry=g, unsourced=unsourced, wrong=wrong, unused=unused, short=short, unproven=unproven)


def _issue_text(v, limit=40):
    rows = [f"unexplained {it['kind']} in {it['view']} at {json.dumps(it['at'])}" for it in v['geometry'].get('items', [])[:limit]]
    rows += [f'size with no source: {x}' for x in v['unsourced'][:limit]]
    rows += [f'wrong source: {x}' for x in v['wrong'][:limit]]
    rows += [f'pieces missing from the redraw: {x}' for x in v.get('short', [])[:limit]]
    rows += [f'size the drawing does not prove: {x}' for x in v.get('unproven', [])[:limit]]
    rows += [f'measured piece no part uses (a question unless it is a member): {sid}' for sid in v['unused'][:limit]]
    return '\n'.join(rows)


# ------------------------------------------------------------------ the inspector
def inspect(board, geo, bom, v, gw, dwg_sha, rnd):
    """One inspector round: the agent proposes fixes; code keeps each one only when verify() improves. Returns (bom, log)."""
    parts_txt = json.dumps([{k: p.get(k) for k in ('id', 'asm', 'name', 'role', 'T', 'W', 'L', 'qty', 'mat', 'geo', 'src', 'pieces')} for p in bom['parts']], separators=(',', ':'))
    q = (f'BREAKDOWN (round {rnd}): {parts_txt}\n\nWHAT CODE FOUND WRONG ({v["n"]} items):\n{_issue_text(v)}\n\n'
         'Look at the drawing, then call submit_fixes with your changes (each is tried and kept only if the check improves).')
    finish = _finish_tool('submit_fixes', 'Submit the proposed changes (change / add / remove) and questions.', 'inspector')

    def run_tool(name, inp):
        if name == 'submit_fixes':
            probs = []
            for c in inp.get('changes', []):
                if c['op'] in ('change', 'add') and c.get('part'): probs += board.audit(c['part'])[0]
                if c['op'] in ('change', 'add') and not c.get('part'): probs.append(f"{c['id']}: {c['op']} needs the part")
            return ('Fix these and submit again:\n' + '\n'.join(probs[:60])) if probs else ''
        return board.run_tool(name, inp)

    a = gw.agent('inspector', q, key_inputs=dict(dwg=dwg_sha, parts=_sha(bom['parts']), round=rnd), tools=READ_TOOLS + [finish], run_tool=run_tool,
                 finish='submit_fixes', stage=f'5 inspector round {rnd} (crew)', max_turns=int(ST.get('llm', 'crew_inspect_turns')))
    log = dict(round=rnd, status=a.status, note=a.note, proposed=0, kept=0, undone=0, questions=[], before=v['n'])
    if not a.ok: return bom, v, log
    log['questions'] = a.data.get('questions', [])
    used = {p['id'] for p in bom['parts']}
    for c in a.data.get('changes', []):
        log['proposed'] += 1
        trial = copy.deepcopy(bom)
        if c['op'] == 'remove':
            trial['parts'] = [p for p in trial['parts'] if p['id'] != c['id']]
        elif c['op'] == 'change':
            if not any(p['id'] == c['id'] for p in trial['parts']): log['undone'] += 1; continue
            trial['parts'] = [AG.clean_part(dict(c['part'], id=c['id']), {x['id'] for x in trial['parts'] if x['id'] != c['id']}) if p['id'] == c['id'] else p for p in trial['parts']]
        else:
            trial['parts'].append(AG.clean_part(dict(c['part']), set(used)))
        v2 = verify(board, geo, trial)
        if v2['n'] < v['n']:
            bom, v = trial, v2; log['kept'] += 1; used = {p['id'] for p in bom['parts']}
        else:
            log['undone'] += 1
    log['after'] = v['n']
    return bom, v, log


# ------------------------------------------------------------------ the whole crew (steps 1-5 of an AI run)
def run(J, base, work, out, inv, segs, dwg_json, dwg_sha, gw, rules, std, log, views_given=None, res=(), cres=(), mark=None):
    """Same contract as agents.run: dict(bom, views, stages, questions, draft, blocked)."""
    stages, questions = {}, []
    mark = mark or (lambda *a, **k: None)
    mark('1 extract')
    ent, pngs = EN.write(work, dwg_json, segs, inv)
    stages['1 extract'] = ent['summary']; mark('1 extract', 'done', **ent['summary'])
    mark('2 readers (Claude)')
    rd = AG.read_sheets(ent, pngs, gw, dwg_sha)
    for i, f in enumerate(rd['facts']): f.setdefault('id', f'F{i + 1}')
    json.dump(rd, open(os.path.join(out, 'facts.json'), 'w'), indent=1, default=str)
    stages['2 readers (Claude)'] = dict(status=rd['status'], facts=len(rd['facts']), dropped_unquoted=len(rd['dropped']), sheets=len(pngs))
    if rd['status'] not in ('answered', 'cached', 'partly answered'):
        return dict(stages=stages, questions=questions, blocked=f"readers: {'; '.join(rd['notes']) or rd['status']}", draft=None)
    mark('2 readers (Claude)', 'done', facts=len(rd['facts']))
    mark('3 planner (Claude)')
    pl = AG.plan(ent, rd, pngs, gw, dwg_sha)
    stages['3 planner (Claude)'] = dict(status=pl['status'], size=pl.get('size'))
    questions += pl.get('questions', [])
    if not pl.get('ok'):
        json.dump(pl, open(os.path.join(out, 'plan.json'), 'w'), indent=1, default=str)
        return dict(stages=stages, questions=questions, draft=None,
                    blocked='planner: the overall size could not be tied to the drawing - ' + '; '.join(pl.get('unchecked') or [pl.get('note') or pl['status']])[:600])
    views, vprob = AG.make_views(pl['plan_views'], pl['size'], ent, segs)
    if views_given: views = views_given
    pl['views'] = views; pl['view_problems'] = vprob
    json.dump(pl, open(os.path.join(out, 'plan.json'), 'w'), indent=1, default=str)
    if not views:
        return dict(stages=stages, questions=questions + vprob, draft=None, blocked='planner: no usable view of the product')
    mark('3 planner (Claude)', 'done')
    mark('3b measure the drawing (code)')
    board = Board(ent, segs, views, pl['size'], facts=rd['facts'], dwg_base=os.path.join(work, 'drawing'))
    if board.registered:
        # the views as the board lined them up are the views from here on: the builder's boxes are in these coordinates, and the
        # redraw and "vs drawing" must use the same (DR1 run 29: the planner's views made one plan section explain 22 %, not 46 %)
        views = {k: dict(v) for k, v in board.views.items()}
        pl['views'] = views
    json.dump(dict(pieces=[board.piece_row(p) for p in board.pieces], dims=len(board.dims)), open(os.path.join(out, 'pieces.json'), 'w'), indent=1, default=str)
    stages['3b measure the drawing (code)'] = dict(pieces=len(board.pieces), complete=sum(p['complete'] for p in board.pieces), dims=len(board.dims),
                                                   **({'views_lined_up': board.registered} if board.registered else {}))
    mark('3b measure the drawing (code)', 'done', pieces=len(board.pieces))
    blob = ' '.join(t['text'] for t in ent['texts']) + ' ' + os.path.basename(str(J.get('dwg') or '')) + ' ' + str(J.get('name') or '')
    examples = AG.pick_examples(blob, pl['product_type'], J.get('buyer'), only=J.get('drafter_examples'))
    mark('4 builder (crew)')
    a = build(board, rd, pl, J, inv, examples, gw, dwg_sha)
    trace = (a.data or {}).pop('_trace', None) if a.data else None
    stages['4 builder (crew)'] = dict(status=a.status, **({'tools': trace['tools'], 'turns': trace['turns'], 'refused_answers': trace['refused_answers']} if trace else {}),
                                      **({'note': a.note} if a.note else {}))
    if not a.ok:
        return dict(stages=stages, questions=questions, draft=None, blocked=f'builder: {a.note or a.status}')
    drop_bad_sources(board, a.data['parts'])
    bom = AG.draft_bom(a.data, pl, examples, J, inv)
    for p, src in zip(bom['parts'], a.data['parts']):           # draft_bom keeps the extra keys; make sure src and pieces survive
        p.setdefault('src', src.get('src')); p.setdefault('pieces', src.get('pieces', []))
    bom['source_pass'] = 'Claude crew draft (D-44): a proposal until a person accepts it'
    questions += a.data['questions']
    json.dump(bom, open(os.path.join(out, 'parts_draft.json'), 'w'), indent=1, default=str)
    mark('4 builder (crew)', 'done', parts=len(bom['parts']))
    placed = fill_instances(board, bom['parts'], pl['size'])          # one box per piece, so the redraw shows every drawer
    if placed: stages['4 builder (crew)']['copies_placed'] = placed
    if ST.get('register', 'on'):
        from ..reconcile import register_views
        views, reg = register_views(bom, views, segs)
        if reg: stages['4b register views (code)'] = dict(moved=reg)
    # the snap reads the drawing on the views as finally placed: on DR1 the planner's plan section sat 16 mm off in depth and its
    # counterweight rails read 612 there, 692 once the views were fitted to the draft (15 Dec 2026)
    final = Board(ent, segs, views, pl['size'], facts=rd['facts'], hatch_list=board.hatches) if (ST.get('register', 'on') and reg) else board
    snapped = snap_to_pieces(final, bom['parts'])
    if snapped:                                                       # a corrected part's copies are placed again at its new length
        ids = {x['id'] for x in snapped}
        for p in bom['parts']:
            if p.get('id') in ids: p['geo'] = p['geo'][:1]
        fill_instances(final, bom['parts'], pl['size'])
        stages['4 builder (crew)'].update(snapped_to_pieces=len(snapped), examples=[f"{x['name']}: {x['was']} -> {x['now']}" for x in snapped[:8]])
    geo = AG.Geometry(views, segs, dwg_json, rules, std, inv, res, cres)
    if ST.get('proof', 'on'):
        # D-62: move whole assembly copies onto the drawn lines (sizes kept), then every size the drawing does not prove is a
        # work item for the inspector (proof.py)
        from .. import proof as PF
        mark('5a prove the sizes (code)')
        geo.proof = PF.Drawing(bom, views, segs, ent.get('dims'), ent.get('texts'))
        moved = PF.snap(bom, views, segs, None, dw=geo.proof) if ST.get('proof', 'snap_on') else []
        bom['proof_snapped'] = True                    # run_product proves again at the end but does not move the boxes twice
        s0 = PF.summary(PF.prove(bom, views, segs, None, dw=geo.proof), bom)
        stages['5a prove the sizes (code)'] = dict(copies_moved=len(moved), proven_pct=s0['pct'], not_proven=s0['sizes'] - s0['proven'])
        mark('5a prove the sizes (code)', 'done', proven_pct=s0['pct'])
    mark('5 verify and inspect (crew)')
    v = verify(board, geo, bom)
    rounds = []
    for rnd in range(1, int(ST.get('llm', 'crew_inspect_rounds')) + 1):
        if v['n'] == 0: break
        bom, v, lg = inspect(board, geo, bom, v, gw, dwg_sha, rnd)
        rounds.append(lg); questions += lg['questions']
        if not lg['kept']: break
    json.dump(dict(rounds=rounds, left=_issue_text(v, 200).splitlines()), open(os.path.join(out, 'inspector_log.json'), 'w'), indent=1, default=str)
    json.dump(bom, open(os.path.join(out, 'parts_resolved.json'), 'w'), indent=1, default=str)
    stages['5 verify and inspect (crew)'] = dict(rounds=len(rounds), kept=sum(r['kept'] for r in rounds), undone=sum(r['undone'] for r in rounds),
                                                 issues_before=rounds[0]['before'] if rounds else v['n'], issues_after=v['n'],
                                                 unsourced=len(v['unsourced']), unused_pieces=len(v['unused']))
    mark('5 verify and inspect (crew)', 'done', kept=stages['5 verify and inspect (crew)']['kept'])
    log(f"crew: {len(bom['parts'])} parts, {len(board.pieces)} measured pieces; inspector kept {stages['5 verify and inspect (crew)']['kept']}, "
        f"issues {stages['5 verify and inspect (crew)']['issues_before']} -> {v['n']}")
    return dict(bom=bom, views=views, stages=stages, questions=questions, blocked=None,
                draft=dict(by='claude crew', accepted=False, patterns=[e['code'] for e in examples], parts=len(bom['parts']),
                           unexplained_left=v['geometry']['n'] if not v['geometry']['stopped'] else None, resolve_kept=stages['5 verify and inspect (crew)']['kept'],
                           resolve_undone=stages['5 verify and inspect (crew)']['undone'], proposals=[]))
