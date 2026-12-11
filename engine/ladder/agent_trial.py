"""Cost and effectiveness trial of the multi-agent run (D-20) on the SYNTHETIC product only (no buyer drawing is sent).

  python -m ladder.agent_trial                  estimate, no key: a scripted Claude gives the reference answers, and the
                                                tokens are estimated from what WOULD be sent (text at 3.2 characters per
                                                token, pictures at width x height / 784, at most 4,784)
  python -m ladder.agent_trial --live           real calls through the gateway (needs ANTHROPIC_API_KEY); real tokens and USD
  --variant same-buyer | other-buyer | both     which known parts files the drafter may use as its pattern:
                                                same-buyer = NI2 + DR1 (BJS, as NI1); other-buyer = AW 4050 only

What it reports, per variant: calls, tokens and USD per step and in total, minutes, and how good the draft is:
  the score against the product's R&D sheet (identified / size / part, as ladder.score), the price difference against
  R&D, beside the same scores for the hand-written parts file; the parts drafted; lines left unexplained; changes the
  resolve loop kept and undid. The synthetic DWG was drawn FROM a parts list, so it is an easy drawing: read the
  result as a best case for real buyer drawings, not as accuracy.
Writes products/_example_synthetic/out_agents_<variant>/ and agent_trial.json beside it."""
import argparse, copy, io, json, os, re, shutil, sys, time

from . import settings as ST

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
PRODUCT = os.path.join(ROOT, 'products', '_example_synthetic', 'product.json')
VARIANTS = {'same-buyer': ['NI2-01041', 'DR1-06261'], 'other-buyer': ['AW 4050']}
CHARS_PER_TOKEN = 3.2


# ------------------------------------------------------------------ scripted Claude (estimate mode and tests)
def _img_tokens(b):
    from PIL import Image
    w, h = Image.open(io.BytesIO(b)).size
    s = min(1.0, 2576 / max(w, h))
    return min(4784, int(w * s * h * s / 784))


class ScriptedClaude:
    """Answers each agent task with the reference answer for the synthetic product, and records the size of every request.
    ref: the hand-written parts file; missing: part ids left out of the draft so the resolve loop has work to do."""

    def __init__(self, ref, missing=('P28', 'P45'), thinking_factor=0.0):
        from types import SimpleNamespace as NS
        self.NS, self.ref, self.missing, self.tf = NS, ref, set(missing), thinking_factor
        self.requests, self.prefix_seen = [], set()
        self.beta = NS(messages=NS(create=self._create, stream=self._stream))
        self.messages = NS(create=self._create, stream=self._stream)

    def _stream(self, **kw):
        msg = self._create(**kw)

        class _S:
            def __enter__(s): return s
            def __exit__(s, *a): return False
            def get_final_message(s): return msg
        return _S()

    def with_options(self, **kw):
        return self

    def _task(self, kw):
        t = kw['system'][1]['text']
        for name, key in (('reader', 'ONE sheet'), ('planner', 'You plan the costing'), ('drafter', 'You draft the parts'), ('resolver', 'ONE such item'),
                          ('revision', 'You revise a parts breakdown'), ('builder', 'You are the BUILDER'), ('inspector', 'You are the INSPECTOR')):
            if key in t: return name
        return 'other'

    def answer(self, task, kw):
        q = ''.join(c.get('text', '') for c in kw['messages'][0]['content'] if c['type'] == 'text')
        ref = self.ref
        if task == 'reader':
            return dict(facts=[dict(kind='material', statement='top: MDF 6 core with mahogany veneer', value='MDF 6', text_id='N001', quote='CORE PANEL MDF 6 + MAHOGANY VENEER'),
                               dict(kind='material', statement='front frame in solid mahogany', value='solid mahogany', text_id='N001', quote='FRONT FRAME SOLID MAHOGANY'),
                               dict(kind='hardware', statement='bolts JCBC M6 x 35', value='M6 x 35', text_id='N002', quote='BAUT JCBC M6 x 35'),
                               dict(kind='hardware', statement='slide 35 x 350', value='35 x 350', text_id='N002', quote='SLIDE 35 X 999')],      # a wrong quote: must be dropped
                        groups=[dict(id='G1', shows='plan', note='base cut'), dict(id='G2', shows='plan', note='case cut'),
                                dict(id='G3', shows='front', note=''), dict(id='G4', shows='side', note='')], unreadable=None)
        if task == 'planner':
            return dict(product_type='nightstand',
                        views=[dict(group='G3', name='front', axes=['X', 'Z'], sign=[1, 1], zrange=None), dict(group='G4', name='side', axes=['Y', 'Z'], sign=[1, 1], zrange=None),
                               dict(group='G2', name='plan', axes=['X', 'Y'], sign=[1, 1], zrange=[0, 572]), dict(group='G1', name='plan', axes=['X', 'Y'], sign=[1, 1], zrange=[0, 380])],
                        size=dict(W=dict(value=610, evidence='extent', ref='G3.w'), D=dict(value=457, evidence='extent', ref='G4.w'), H=dict(value=610, evidence='extent', ref='G3.h')),
                        key_numbers=[dict(name='Hc', value=192, evidence='extent', ref='G3.h', why='a wrong reference: must stay unchecked')], questions=['top thickness 38: confirm'])
        if task == 'drafter':
            keep = ('id', 'asm', 'name', 'role', 'T', 'W', 'L', 'qty', 'mat', 'fin', 'visible', 'evidence', 'note', 'geo', 'veneer', 'shape')
            parts = [dict({k: p.get(k) for k in keep}, asm=p.get('asm') or '', geo=p.get('geo') or [], evidence=p.get('evidence') or 'P', note=p.get('note') or '',
                          visible=bool(p.get('visible')), fin=p.get('fin')) for p in ref['parts'] if p['id'] not in self.missing]
            return dict(parts=parts, hardware=[dict(name=h[0], qty=h[1], source=h[3] or '') for h in ref['hardware']], carton=ref['carton'],
                        finishing=ref.get('finishing'), finishing_system=ref.get('finishing_system'), material_note=ref.get('material_note'),
                        notes_ack=[dict(id=k, text=v) for k, v in ref['notes_ack'].items()], questions=['drawer box depth: confirm'],
                        layout=dict({k: ref['layout'].get(k) for k in ('top_T', 'feet_H', 'Hc', 'W_in', 'D_in', 'front_frame_T', 'case_label', 'top_side_frame_W', 'top_W')}, n_posts=ref['layout'].get('n_posts', 0),
                                    drawer_from=ref['layout'].get('drawer_from', 'rule'), base_corner_blocks=bool(ref['layout'].get('base_corner_blocks')),
                                    drawers=[{k: dr.get(k) for k in ('face_W', 'face_H', 'box_depth', 'n', 'box_W_confirm', 'box_H_confirm')} for dr in ref['layout'].get('drawers', [])]))
        if task == 'resolver':
            it = json.loads(re.search(r'Item: (\{.*\})', q).group(1))
            return self._for_item(it)
        if task == 'revision':          # one answer for every item; a missing part is given once
            items = json.loads(q[q.rindex('\n[') + 1:])
            out, given = [], set()
            for it in items:
                a = self._for_item(it)
                pid = (a.get('part') or {}).get('id')
                if pid in given: continue
                if pid: given.add(pid)
                out.append(dict(a, item=it['id']))
            if items and not self.missing.issuperset({'P01'}):      # one wrong change the geometry gate must undo (a correct part made longer)
                p1 = next((p for p in self.ref['parts'] if p['id'] == 'P01'), None)
                if p1 and p1.get('geo'):
                    g = [list(b) for b in p1['geo']]; g[0][1] += 200
                    out.append(dict(item=items[0]['id'], action='change_part', reason='test: a wrong change', kind=None, question=None, part=None,
                                    change=dict(id='P01', T=None, W=None, L=p1['L'] + 200, qty=None, geo=g)))
            return dict(changes=out, questions=[])
        return {}

    def _for_item(self, it):
        miss = [p for p in self.ref['parts'] if p['id'] in self.missing and p.get('geo')]
        ctr = {k: (sum(v) / 2 if isinstance(v, list) else v) for k, v in it['at'].items()}

        def dist(p):        # nearest drawn box of a missing part to the item, in the view's two axes
            ix = {'X': 0, 'Y': 1, 'Z': 2}
            return min(sum(max(b[2 * ix[k]] - c, 0, c - b[2 * ix[k] + 1]) for k, c in ctr.items()) for b in p['geo'])
        miss = [p for p in miss if dist(p) <= 30]
        if miss:
            p = min(miss, key=dist)
            return dict(action='add_part', reason='drawn outline matches a missing part', kind=None, question=None, change=None,
                        part={k: p.get(k) for k in ('id', 'asm', 'name', 'role', 'T', 'W', 'L', 'qty', 'mat', 'fin', 'visible', 'evidence', 'note', 'geo', 'veneer', 'shape')})
        return dict(action='not_a_part', reason='detail box', kind='detail', question=None, change=None, part=None)

    # ---------------- the crew (D-44): tool-using agents, scripted turn by turn
    KEEP = ('id', 'asm', 'name', 'role', 'T', 'W', 'L', 'qty', 'mat', 'fin', 'visible', 'evidence', 'note', 'geo', 'veneer', 'shape')

    def _crew_part(self, p, pieces):
        q = dict({k: p.get(k) for k in self.KEEP}, asm=p.get('asm') or '', geo=p.get('geo') or [], evidence=p.get('evidence') or 'G',
                 note=p.get('note') or '', visible=bool(p.get('visible')), fin=p.get('fin'))
        if q['geo'] and p.get('role') != 'assembly':      # the crew writes sizes AS DRAWN: the hand file's sizes carry R&D's spares
            b = q['geo'][0]; ext = sorted(round(abs(b[i + 1] - b[i]), 1) for i in (0, 2, 4))
            q['T'], q['W'], q['L'] = ext
        src, used = {}, []
        for k in ('T', 'W', 'L'):
            hit = next((pc['id'] for pc in pieces if p.get('role') != 'assembly' and any(abs(float(p.get(k) or 0) - s) <= 1.0 for s in pc['sizes'])), None)
            src[k] = hit or 'none'
            if hit and hit not in used: used.append(hit)
        q['src'], q['pieces'] = src, used
        return q

    def _crew_turn(self, task, kw):
        """one turn of a scripted crew agent: (tool calls, None) or (None, finish input)"""
        msgs = kw['messages']
        results = [b for m in msgs if m['role'] == 'user' and isinstance(m['content'], list) for b in m['content'] if isinstance(b, dict) and b.get('type') == 'tool_result']
        pieces = []
        for r in results:
            try: pieces = json.loads(r['content']).get('pieces', pieces)
            except Exception: pass
        refused = bool(results) and results[-1].get('is_error')
        if task == 'builder':
            if not results: return [('list_views', {}), ('list_pieces', {})], None
            ref = self.ref
            parts = [self._crew_part(p, pieces) for p in ref['parts'] if p['id'] not in self.missing]
            if not refused:            # the first answer carries one wrong citation: code must refuse it and send it back
                first = next(p for p in parts if p['role'] != 'assembly')
                first['src'] = dict(first['src'], T='D999')
            ans = dict(parts=parts, hardware=[dict(name=h[0], qty=h[1], source=h[3] or '') for h in ref['hardware']], carton=ref['carton'],
                       finishing=ref.get('finishing'), finishing_system=ref.get('finishing_system'), material_note=ref.get('material_note'),
                       notes_ack=[dict(id=k, text=v) for k, v in ref['notes_ack'].items()], questions=['drawer box depth: confirm'],
                       layout=dict({k: ref['layout'].get(k) for k in ('top_T', 'feet_H', 'Hc', 'W_in', 'D_in', 'front_frame_T', 'case_label', 'top_side_frame_W', 'top_W')},
                                   n_posts=ref['layout'].get('n_posts', 0), drawer_from=ref['layout'].get('drawer_from', 'rule'),
                                   base_corner_blocks=bool(ref['layout'].get('base_corner_blocks')),
                                   drawers=[{k: dr.get(k) for k in ('face_W', 'face_H', 'box_depth', 'n', 'box_W_confirm', 'box_H_confirm')} for dr in ref['layout'].get('drawers', [])]))
            return None, ans
        if task == 'inspector':
            if not results: return [('list_pieces', {})], None
            changes = [dict(op='add', id=p['id'], part=self._crew_part(p, pieces), why='drawn outline with no part') for p in self.ref['parts'] if p['id'] in self.missing]
            p1 = next((p for p in self.ref['parts'] if p['id'] == 'P01' and p.get('geo')), None)
            if p1:                      # one wrong change the verifier must undo: a correct part made 200 longer
                w = self._crew_part(p1, pieces)
                g = [list(b) for b in w['geo']]; ax = max(range(3), key=lambda i: g[0][2 * i + 1] - g[0][2 * i]); g[0][2 * ax + 1] += 200
                ln = max(('T', 'W', 'L'), key=lambda k: float(w[k] or 0))
                w = dict(w, geo=g, src=dict(w['src'], **{ln: 'none'}), **{ln: w[ln] + 200})
                changes.append(dict(op='change', id='P01', part=w, why='test: a wrong change'))
            return None, dict(changes=changes, questions=[])
        return None, {}

    def _create(self, **kw):
        task = self._task(kw)
        if task in ('builder', 'inspector'):
            NS = self.NS
            calls, ans = self._crew_turn(task, kw)
            n = len(self.requests)
            blocks = ([NS(type='tool_use', id=f'tu_{n}_{i}', name=nm, input=inp) for i, (nm, inp) in enumerate(calls)] if calls else
                      [NS(type='tool_use', id=f'tu_{n}_f', name='submit_breakdown' if task == 'builder' else 'submit_fixes', input=ans)])
            sz = lambda x: int(len(json.dumps(x, default=lambda o: getattr(o, '__dict__', str(o)))) / CHARS_PER_TOKEN)
            fixed = sz(kw['system']) + sz(kw.get('tools', []))
            history, last = sz(kw['messages'][:-1]), sz(kw['messages'][-1:])
            cr = fixed + history if len(kw['messages']) > 1 else 0          # earlier turns are read back from the cache
            cw = last if len(kw['messages']) > 1 else fixed + last          # the new part is written to it
            out = sz([b.input for b in blocks]) + 600                       # + the agent's thinking (an estimate)
            self.requests.append(dict(task=task, input=0, images=0, out=out, cache_write=cw, cache_read=cr, max_tokens=kw['max_tokens']))
            return NS(content=blocks, stop_reason='tool_use', model=kw['model'], stop_details=None,
                      usage=NS(input_tokens=0, output_tokens=out, cache_read_input_tokens=cr, cache_creation_input_tokens=cw))
        data = self.answer(task, kw)
        text = json.dumps(data)
        prefix = kw['system'][0]['text']
        rest = kw['system'][1]['text'] + ''.join(c.get('text', '') for c in kw['messages'][0]['content'] if c['type'] == 'text')
        imgs = sum(_img_tokens(__import__('base64').b64decode(c['source']['data'])) for c in kw['messages'][0]['content'] if c['type'] == 'image')
        pre = int(len(prefix) / CHARS_PER_TOKEN)
        cw = pre if kw['model'] not in self.prefix_seen else 0
        cr = 0 if cw else pre
        self.prefix_seen.add(kw['model'])
        inp = int(len(rest) / CHARS_PER_TOKEN) + imgs
        out = int(len(text) / CHARS_PER_TOKEN * (1 + self.tf))
        self.requests.append(dict(task=task, input=inp, images=imgs, out=out, cache_write=cw, cache_read=cr, max_tokens=kw['max_tokens']))
        NS = self.NS
        return NS(content=[NS(type='text', text=text)], stop_reason='end_turn', model=kw['model'], stop_details=None,
                  usage=NS(input_tokens=inp, output_tokens=out, cache_read_input_tokens=cr, cache_creation_input_tokens=cw))


# ------------------------------------------------------------------ one trial run
def trial_settings(path, live, overrides=None):
    s = json.load(open(ST.DEFAULT_PATH, encoding='utf-8'))
    s.setdefault('llm', {})
    s['llm'].update(send_drawing_content=True, agents=True, cache_answers=live, max_tokens_per_run=600000)
    for k, v in (overrides or {}).items():                 # a scenario: e.g. llm.model_reader=claude-sonnet-5-5
        sec, key = k.split('.', 1)
        s.setdefault(sec, {})[key] = v
    if not s['llm'].get('budget_usd_per_run'): s['llm']['budget_usd_per_run'] = 10       # a hard stop for the trial
    json.dump(s, open(path, 'w'), indent=1)
    return path


def run_variant(variant, live, thinking_factor=0.0, product=PRODUCT, overrides=None):
    from . import run_product as RP
    from .gateway import FileStore, Gateway
    base = os.path.dirname(product)
    J = json.load(open(product, encoding='utf-8'))
    out = os.path.join(base, f'out_agents_{variant}')
    if os.path.isdir(out): shutil.rmtree(out)
    os.makedirs(os.path.join(out, 'work'), exist_ok=True)
    job = {k: v for k, v in J.items() if k not in ('bom', 'views', 'resolutions', 'prediction')}
    job.update(out=os.path.basename(out), drafter_examples=VARIANTS[variant], name=J['name'] + f' - agents ({variant})')
    jp = os.path.join(base, f'product_agents_{variant}.json')
    json.dump(job, open(jp, 'w'), indent=1)
    sp = trial_settings(os.path.join(out, 'trial_settings.json'), live, overrides)
    client = None
    if not live:
        client = ScriptedClaude(json.load(open(os.path.join(base, J['bom']), encoding='utf-8')), thinking_factor=thinking_factor)
    gw = Gateway(store=FileStore(os.path.join(out, 'answers.json'), os.path.join(out, 'llm_calls.json')), client=client)
    t0 = time.time()
    try:
        S = RP.run(jp, settings=sp, use_llm=True, gateway=gw)
    finally:
        os.remove(jp)
    if live and os.environ.get('DATABASE_URL'):         # the platform's AI spend includes trials (owner, 10 Dec 2026)
        try:
            import psycopg
            with psycopg.connect(os.environ['DATABASE_URL'], autocommit=True) as conn:
                note = f"live trial, GitHub Actions run {os.environ.get('GITHUB_RUN_ID', 'local')} ({variant}, synthetic drawing)"
                for c in gw.store.calls:
                    conn.execute("""INSERT INTO llm_call (run_id, stage, task, prompt_version, model, status, cache_hit, input_tokens, cache_read_tokens,
                                                      cache_write_tokens, output_tokens, cost_usd, duration_ms, note)
                                    VALUES (NULL, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)""",
                                 ('trial: ' + (c.get('stage') or ''), c.get('task'), c.get('prompt_version'), c.get('model'), c.get('status'), bool(c.get('cache_hit')),
                                  c.get('input_tokens', 0), c.get('cache_read_tokens', 0), c.get('cache_write_tokens', 0), c.get('output_tokens', 0),
                                  c.get('cost_usd'), c.get('duration_ms'), note))
        except Exception as e:
            print(f'trial spend not recorded in the platform: {type(e).__name__}', flush=True)
    return dict(variant=variant, mode='live' if live else 'estimate', minutes=round((time.time() - t0) / 60, 2), blocked=S.get('blocked'), timing=S.get('timing'),
                vs_hand=compare_parts(os.path.join(out, 'parts_resolved.json'), os.path.join(base, J['bom'])),
                drawn=compare_final(os.path.join(out, 'parts_checked.json'), os.path.join(base, J['bom'])),      # as read from the drawing, before rules
                final=compare_final(os.path.join(out, 'bom_final.json'), os.path.join(base, 'out', 'bom_final.json')),   # as costed, both after the same rules
                by_box={k: compare_geo(os.path.join(out, f), os.path.join(base, J['bom']))
                        for k, f in (('draft', 'parts_draft.json'), ('measured', 'parts_measured.json'), ('resolved', 'parts_resolved.json'))},
                planner=_brief(os.path.join(out, 'plan.json')), readers=_brief_facts(os.path.join(out, 'facts.json')),
                draft_check=_brief_check(out), top_costs=_top_costs(out), cost_blocks=_cost_blocks(out, os.path.join(base, 'out')),
                usage=gw.summary(), score=S.get('score'), draft=S.get('draft'), questions=len(S.get('questions') or []),
                stages={k: v for k, v in S['stages'].items() if k.startswith(('1 ', '2 ', '3 ', '4 ', '4b ', '5 ', '5a ', '5b ', '5c '))})


def _brief(path):
    if not os.path.exists(path): return None
    p = json.load(open(path, encoding='utf-8'))
    return dict(product_type=p.get('product_type'), size=p.get('size'), views={k: [v['group'], v['axes'], v['sign'], v.get('zrange')] for k, v in (p.get('views') or {}).items()},
                key_numbers_checked=[f"{k['name']}={k['value']}" for k in p.get('key_numbers', []) if k.get('checked')], unchecked=p.get('unchecked'))


def _brief_facts(path):
    if not os.path.exists(path): return None
    f = json.load(open(path, encoding='utf-8'))
    return dict(status=f['status'], facts=len(f['facts']), dropped=[d.get('quote') for d in f['dropped']], groups=f['groups'])


def compare_parts(draft_path, ref_path, tol=5):
    """The draft against the hand-written parts file: parts paired by role (then nearest size); how many roles are found,
    how many paired parts have T, W and L within tol mm and the same quantity, and the parts only one side has."""
    if not os.path.exists(draft_path): return None
    d = [p for p in json.load(open(draft_path, encoding='utf-8'))['parts'] if p.get('role') != 'assembly']
    r = [p for p in json.load(open(ref_path, encoding='utf-8'))['parts'] if p.get('role') != 'assembly']
    left, pairs = list(d), []
    for p in r:
        cands = [q for q in left if q.get('role') == p['role']]
        if not cands: continue
        q = min(cands, key=lambda q: sum(abs((q.get(k) or 0) - (p.get(k) or 0)) for k in ('T', 'W', 'L')))
        left.remove(q); pairs.append((p, q))
    size_ok = sum(1 for p, q in pairs if all(abs((q.get(k) or 0) - (p.get(k) or 0)) <= tol for k in ('T', 'W', 'L')))
    qty_ok = sum(1 for p, q in pairs if q.get('qty') == p.get('qty'))
    mat_ok = sum(1 for p, q in pairs if q.get('mat') == p.get('mat'))
    paired = {id(p) for p, _ in pairs}
    return dict(hand=len(r), draft=len(d), paired=len(pairs), size_within_5mm=size_ok, qty_same=qty_ok, mat_same=mat_ok,
                missing=[p['name'] for p in r if id(p) not in paired][:15], extra=[q['name'] for q in left][:15])


def _iou(a, b):
    v = 1.0
    for i in (0, 2, 4):
        o = min(a[i + 1], b[i + 1]) - max(a[i], b[i])
        if o <= 0: return 0.0
        v *= o
    va = (a[1] - a[0]) * (a[3] - a[2]) * (a[5] - a[4]); vb = (b[1] - b[0]) * (b[3] - b[2]) * (b[5] - b[4])
    return v / (va + vb - v)


def _brief_check(out):
    p = os.path.join(out, 'draft_check.json')
    if not os.path.exists(p): return None
    d = json.load(open(p, encoding='utf-8'))
    return dict(fixed=[f"{x['name']} {x['field']} {x['was']}->{x['now']}" for x in d['fixed']][:15], not_costed=[f"{x['name']}: {x['why']}" for x in d['not_costed']][:15])


def _cost_blocks(out, hand_out):
    """draft vs hand-written file, USD per cost block (wood, boards, veneer, finishing, hardware, packing): where the price gap is"""
    def blocks(d):
        p = os.path.join(d, 'costing.json')
        if not os.path.exists(p): return {}
        return {s['key']: round(s['usd'], 2) for s in json.load(open(p, encoding='utf-8')).get('summary', []) if isinstance(s.get('usd'), (int, float))}
    a, b = blocks(out), blocks(hand_out)
    keys = ['wood_M', 'wood_MX', 'mdf', 'particle_board', 'lvl', 'veneer', 'finishing', 'hardware', 'packing', 'dm', 'selling']
    return {k: [a.get(k), b.get(k)] for k in keys if k in a or k in b}


def _top_costs(out, n=6):
    """the most expensive lines of the draft's costing: a price far off R&D shows here first"""
    p = os.path.join(out, 'costing.json')
    if not os.path.exists(p): return None
    lines = [l for l in json.load(open(p, encoding='utf-8')).get('lines', []) if l.get('kind') == 'part']
    usd = lambda l: (l.get('material_usd') or 0) + (l.get('finishing_usd') or 0)
    return [f"{l.get('name')} {l.get('board') or l.get('wood') or ''} {round(usd(l), 2)} USD" for l in sorted(lines, key=usd, reverse=True)[:n]]


def compare_geo(draft_path, ref_path, tol=5):
    """Sizing apart from naming: each hand-written part is paired with the draft part whose first box overlaps it most
    (3-D intersection over union). Counts how many are found (overlap >= 0.5), how many drawn boxes and costing sizes are
    within tol mm, and whether the draft's own costing size agrees with its own box (sorted extents, spare <= 20 mm).
    Also lists the paired parts with the worst size error, so a log shows where sizing goes wrong."""
    if not os.path.exists(draft_path): return None
    d = [p for p in json.load(open(draft_path, encoding='utf-8'))['parts'] if p.get('role') != 'assembly' and p.get('geo')]
    r = [p for p in json.load(open(ref_path, encoding='utf-8'))['parts'] if p.get('role') != 'assembly' and p.get('geo')]
    net = lambda g: sorted([g[1] - g[0], g[3] - g[2], g[5] - g[4]])
    rows = []
    for p in r:
        q = max(d, key=lambda q: _iou(p['geo'][0], q['geo'][0]), default=None)
        if q is None or _iou(p['geo'][0], q['geo'][0]) < 0.5: rows.append(dict(hand=p['name'], found=False)); continue
        nh, nd = net(p['geo'][0]), net(q['geo'][0])
        ch, cd = sorted([p['T'], p['W'], p['L']]), sorted([q['T'], q['W'], q['L']])
        rows.append(dict(hand=p['name'], draft=q['name'], found=True, iou=round(_iou(p['geo'][0], q['geo'][0]), 2),
                         box_ok=all(abs(a - b) <= tol for a, b in zip(nh, nd)), cost_ok=all(abs(a - b) <= tol for a, b in zip(ch, cd)),
                         self_ok=all(-1.5 <= c - n <= 21.5 for c, n in zip(cd, nd)),
                         err=round(max(abs(a - b) for a, b in zip(ch, cd)), 1), hand_size=ch, draft_size=cd, draft_box=[round(x, 1) for x in nd]))
    f = [x for x in rows if x['found']]
    return dict(hand=len(r), found=len(f), box_within_5mm=sum(x['box_ok'] for x in f), cost_within_5mm=sum(x['cost_ok'] for x in f),
                draft_size_agrees_with_its_box=sum(x['self_ok'] for x in f),
                not_found=[x['hand'] for x in rows if not x['found']][:20],
                worst=[{k: x[k] for k in ('hand', 'draft', 'iou', 'hand_size', 'draft_size', 'draft_box')} for x in sorted(f, key=lambda x: -x['err'])[:15] if not x['cost_ok']])


def compare_final(final_path, ref_path, tol=5):
    """The breakdown that is costed (after R&D's rules) against the drawing (the hand-written parts file), in the owner's two numbers:
    breakdown = hand-written parts found; sizing = found parts whose costing size is within tol mm. Pairs by drawn box first, then a
    part the rules added (no drawn box, e.g. klos 350) by its role. Also lists paired parts whose role differs (a rule may not fire)."""
    if not os.path.exists(final_path): return None
    d = [p for p in json.load(open(final_path, encoding='utf-8'))['parts'] if p.get('role') != 'assembly' and p.get('qty')]
    r = [p for p in json.load(open(ref_path, encoding='utf-8'))['parts'] if p.get('role') != 'assembly' and p.get('qty')]
    left, pairs = list(d), []
    for p in r:
        q = None
        if p.get('geo'):
            c = [x for x in left if x.get('geo')]
            q = max(c, key=lambda x: _iou(p['geo'][0], x['geo'][0]), default=None)
            if q is not None and _iou(p['geo'][0], q['geo'][0]) < 0.5: q = None
        if q is None:
            c = [x for x in left if x.get('role') == p['role']]
            q = min(c, key=lambda x: sum(abs((x.get(k) or 0) - (p.get(k) or 0)) for k in ('T', 'W', 'L')), default=None)
        if q is not None: left.remove(q); pairs.append((p, q))
    size = lambda x: sorted([x.get('T') or 0, x.get('W') or 0, x.get('L') or 0])
    ok = [(p, q) for p, q in pairs if all(abs(a - b) <= tol for a, b in zip(size(p), size(q)))]
    paired = {id(p) for p, _ in pairs}
    return dict(hand=len(r), found=len(pairs), breakdown_pct=round(100 * len(pairs) / len(r)), size_right=len(ok),
                sizing_pct=round(100 * len(ok) / max(1, len(pairs))), both_pct=round(100 * len(ok) / len(r)), extra=len(left),
                missing=[p['name'] for p in r if id(p) not in paired],
                wrong_size=[f"{p['name']}: {size(q)} vs {size(p)}" for p, q in pairs if (p, q) not in ok][:12],
                role_differs=[f"{p['name']}: {q.get('role')} vs {p['role']}" for p, q in pairs if q.get('role') != p['role']][:20])


def baseline(product=PRODUCT):
    """The hand-written parts file's own score (no Claude): the bar the draft is compared with."""
    p = os.path.join(os.path.dirname(product), 'out', 'run_summary.json')
    if not os.path.exists(p):
        from . import run_product as RP
        RP.run(product)
    S = json.load(open(p, encoding='utf-8'))
    return dict(score=S.get('score'))


def table(rep):
    L = []
    b = (rep['baseline'].get('score') or {})
    ba, bp = b.get('agg') or {}, (b.get('price') or {}).get('selling') or {}
    L.append(f"Hand-written parts file: part {ba.get('part')}, size {ba.get('size')}, identified {ba.get('identified')}, selling price vs R&D {bp.get('diff_pct')} %")
    for r in rep['runs']:
        u = r['usage']; s = r.get('score') or {}; a = s.get('agg') or {}; pr = (s.get('price') or {}).get('selling') or {}
        L.append(f"\n[{r['variant']}] {r['mode']}: {u['calls']} calls, {u['tokens']:,} tokens, {u['cost_usd']:.3f} USD, {r['minutes']} min"
                 + (f"  BLOCKED: {r['blocked']}" if r['blocked'] else ''))
        for st, v in sorted(u['by_stage'].items()):
            L.append(f"   {st:<28} {v['calls']:>3} calls {v['tokens']:>9,} tokens {v['cost_usd']:>8.4f} USD")
        d = r.get('draft') or {}
        L.append(f"   draft: {d.get('parts')} parts, patterns {d.get('patterns')}, resolve kept {d.get('resolve_kept')} / undid {d.get('resolve_undone')}, "
                 f"unexplained left {d.get('unexplained_left')}, questions {r['questions']}")
        if r.get('readers'): L.append(f"   readers: {json.dumps(r['readers'])[:400]}")
        if r.get('planner'): L.append(f"   planner: {json.dumps(r['planner'])[:700]}")
        if r.get('vs_hand'): L.append(f"   draft vs hand-written parts file: {json.dumps(r['vs_hand'])[:900]}")
        for lab, k in (('AS READ FROM THE DRAWING (checked draft vs hand-written file, before R&D layout rules)', 'drawn'), ('AS COSTED (final vs the hand-written file\'s final, same rules)', 'final')):
            f = r.get(k)
            if not f: continue
            L.append(f"   {lab}: breakdown {f['found']}/{f['hand']} = {f['breakdown_pct']} %, sizing {f['size_right']}/{f['found']} = {f['sizing_pct']} % "
                     f"(both right {f['both_pct']} % of all parts), extra parts {f['extra']}")
            L.append(f"      missing: {json.dumps(f['missing'])}")
            L.append(f"      wrong size: {json.dumps(f['wrong_size'])}")
            L.append(f"      role differs: {json.dumps(f['role_differs'])}")
        for k, v in (r.get('by_box') or {}).items():
            if v: L.append(f"   by box, {k}: {json.dumps({x: y for x, y in v.items() if x != 'worst'})}")
        w = ((r.get('by_box') or {}).get('draft') or {}).get('worst') or []
        for x in w: L.append(f"      worst: {json.dumps(x)}")
        if a: L.append(f"   score vs R&D: part {a.get('part')}, size {a.get('size')}, identified {a.get('identified')}, precision {a.get('precision')}; selling price vs R&D {pr.get('diff_pct')} %")
        if r.get('draft_check'): L.append(f"   draft check: {json.dumps(r['draft_check'])[:900]}")
        if r.get('top_costs'): L.append(f"   costliest lines: {json.dumps(r['top_costs'])[:700]}")
        if r.get('cost_blocks'): L.append(f"   cost blocks, draft vs hand-written USD: {json.dumps(r['cost_blocks'])}")
        c5 = (r.get('stages') or {}).get('5 cost') or {}
        if c5: L.append(f"   costing of the draft: {json.dumps({k: c5.get(k) for k in ('recalc', 'formula_errors', 'totals')})}")
    return '\n'.join(L)


def _overrides(pairs):
    out = {}
    for x in pairs or []:
        k, v = x.split('=', 1)
        out[k.strip()] = json.loads(v) if v.strip() in ('true', 'false') or v.strip().replace('.', '', 1).isdigit() else v.strip()
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--live', action='store_true'); ap.add_argument('--variant', default='both', choices=['same-buyer', 'other-buyer', 'both'])
    ap.add_argument('--thinking-factor', type=float, default=0.0, help='estimate only: thinking tokens as a multiple of the answer')
    ap.add_argument('--set', action='append', default=[], metavar='SECTION.KEY=VALUE',
                    help='a scenario: change a setting for this trial, e.g. --set llm.model_reader=claude-sonnet-5-5 (repeatable)')
    a = ap.parse_args(argv)
    from .llm import load_env
    load_env()
    if a.live and not os.environ.get('ANTHROPIC_API_KEY'):
        raise SystemExit('ANTHROPIC_API_KEY is not set (GitHub secret, or python -m ladder.setkey on a computer)')
    variants = list(VARIANTS) if a.variant == 'both' else [a.variant]
    rep = dict(baseline=baseline(), runs=[run_variant(v, a.live, a.thinking_factor, overrides=_overrides(a.set)) for v in variants],
               note='synthetic product only; the DWG was drawn from a parts list (an easy drawing): a best case, not accuracy')
    json.dump(rep, open(os.path.join(os.path.dirname(PRODUCT), 'agent_trial.json'), 'w'), indent=1, default=str)
    print(table(rep))
    return rep


if __name__ == '__main__':
    main()
