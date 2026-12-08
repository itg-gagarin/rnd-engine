"""Claude reviser: sends the open FLAG findings plus the parts list to Claude and gets back proposed changes or questions for R&D.

The API key
  Read only from the environment variable ANTHROPIC_API_KEY. For a local run you may put it in a file called .env
  (in the repository root or in engine/): one line  ANTHROPIC_API_KEY=...  . .env is in .gitignore and must never be
  committed, pasted into chat, written into HANDOFF.md or printed. This module never prints or logs the key.

What Claude may do
  Proposals only, by default (settings llm.auto_apply = false): they are saved in llm_proposals.json for a person to accept.
  With auto_apply = true a proposal is applied only when it is safe: the part exists, the field is T / W / L / qty / mat,
  the value has the right type, and the field is not locked by the drawing (A16). Every applied change is logged (code LLM,
  confidence Medium). Claude is told never to invent a size that is not in the drawing, the spec, the R&D layout or a table.

  python -m ladder.llm ping                                   check that the key works (one short call)
  python -m ladder.llm review out/bom_final.json out/changes.json [--apply]   ask Claude about a finished run's open flags"""
import json, os, sys
from . import settings as ST

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
FIELDS = {'T': (int, float), 'W': (int, float), 'L': (int, float), 'qty': (int, float), 'mat': (str,)}
SYSTEM = ("You review an Integra Material Breakdown Form (MBF) bill of materials built from a buyer DWG for furniture costing. "
          "Answer each open finding with a JSON change or a question for R&D. Never invent sizes that are not in the drawing, the spec, "
          "the R&D layout or the collection standard; if unknown, return a question. Only these fields may change: T, W, L, qty, mat. "
          "Reply with JSON only.")


def load_env():
    """Read KEY=VALUE lines from .env (repository root, then engine/) into the environment, without overriding what is already set."""
    for d in (os.path.dirname(ROOT), ROOT):
        p = os.path.join(d, '.env')
        if not os.path.exists(p): continue
        for line in open(p, encoding='utf-8'):
            line = line.strip()
            if not line or line.startswith('#') or '=' not in line: continue
            k, v = line.split('=', 1)
            os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


def _client():
    load_env()
    key = os.environ.get('ANTHROPIC_API_KEY', '').strip()
    if not key: return None, 'no ANTHROPIC_API_KEY in the environment or .env'
    try:
        import anthropic
    except ImportError:
        return None, 'the anthropic package is not installed: pip install anthropic'
    return anthropic.Anthropic(api_key=key, timeout=ST.get('llm', 'timeout_s')), None


def _model():
    return os.environ.get('MBF_MODEL') or ST.get('llm', 'model')


def build_prompt(bom, open_findings):
    slim = [dict(id=p['id'], name=p['name'], role=p['role'], T=p['T'], W=p['W'], L=p['L'], qty=p['qty'], mat=p['mat'], evidence=p.get('evidence'),
                 locked=sorted((p.get('locked') or {}).keys()) or None) for p in bom['parts']]
    fl = [dict(code=f.get('code'), msg=f.get('msg'), part=f.get('part'), rule=f.get('rule')) for f in open_findings]
    return (f"Product: {bom.get('product')}\nSize: {json.dumps(bom.get('size'))}\nLayout: {json.dumps(bom.get('layout'))}\n"
            f"Parts: {json.dumps(slim)}\nOpen findings: {json.dumps(fl)}\n"
            'Return JSON: {"changes": [{"id": "P01", "field": "W", "value": 400, "why": "..."}], "questions": ["..."]}')


def _parse(text):
    try:
        j = json.loads(text[text.find('{'): text.rfind('}') + 1])
        return dict(changes=list(j.get('changes') or []), questions=list(j.get('questions') or []))
    except Exception:
        return dict(changes=[], questions=[], unreadable=text[:500])


def validate(bom, changes):
    """Split Claude's proposals into safe ones and rejected ones (with the reason)."""
    ok, bad = [], []
    for c in changes:
        p = next((x for x in bom['parts'] if x['id'] == c.get('id')), None)
        f, v = c.get('field'), c.get('value')
        why = None
        if not p: why = 'no part with this id'
        elif p['role'] == 'assembly': why = 'assembly rows are not changed'
        elif f not in FIELDS: why = f'field {f!r} may not be changed'
        elif not isinstance(v, FIELDS[f]) or isinstance(v, bool): why = f'value {v!r} has the wrong type'
        elif f in (p.get('locked') or {}): why = f'{f} is locked by the drawing ({p["locked"][f]})'
        elif isinstance(v, (int, float)) and v <= 0 and f != 'qty': why = 'size must be above 0'
        (bad if why else ok).append(dict(c, reason=why) if why else c)
    return ok, bad


def revise(bom, open_findings, apply=None, client=None):
    """Ask Claude about the open flags. Returns a dict that is safe to save (never contains the key)."""
    apply = ST.get('llm', 'auto_apply') if apply is None else apply
    prompt = build_prompt(bom, open_findings)
    base = dict(model=_model(), prompt=prompt, changes=[], rejected=[], questions=[], applied=[], n_flags=len(open_findings))
    if not open_findings: return dict(base, status='nothing to ask', note='no open flags')
    if client is None:
        client, err = _client()
        if err: return dict(base, status='not sent', note=err + ' - the questions are returned for a person', questions=[f.get('msg') for f in open_findings])
    try:
        msg = client.messages.create(model=_model(), max_tokens=ST.get('llm', 'max_tokens'), system=SYSTEM, messages=[{'role': 'user', 'content': prompt}])
    except Exception as e:      # the SDK error text never contains the key
        return dict(base, status='error', note=f'{type(e).__name__}: {str(e)[:300]}', questions=[f.get('msg') for f in open_findings])
    text = ''.join(getattr(c, 'text', '') for c in msg.content)
    j = _parse(text)
    ok, bad = validate(bom, j['changes'])
    out = dict(base, status='answered', changes=ok, rejected=bad, questions=j['questions'], unreadable=j.get('unreadable'),
               usage=dict(input_tokens=getattr(msg.usage, 'input_tokens', None), output_tokens=getattr(msg.usage, 'output_tokens', None)))
    if apply:
        for c in ok:
            p = next(x for x in bom['parts'] if x['id'] == c['id'])
            out['applied'].append(dict(pass_no='LLM', code='LLM', rule='Claude reviser (accepted automatically)', conf='Medium', part=p['name'], field=c['field'],
                                       old=p.get(c['field']), new=c['value'], msg=c.get('why', '')))
            p[c['field']] = c['value']; p['note'] = (p.get('note') or '') + f" | LLM {c['field']} -> {c['value']}: {c.get('why', '')[:120]}"
    out.update(n_changes=len(ok), n_questions=len(j['questions']), applied_n=len(out['applied']))
    return out


def ping():
    client, err = _client()
    if err: return dict(ok=False, note=err)
    try:
        m = client.messages.create(model=_model(), max_tokens=20, messages=[{'role': 'user', 'content': 'Reply with the single word OK.'}])
        return dict(ok=True, model=_model(), reply=''.join(getattr(c, 'text', '') for c in m.content).strip()[:40])
    except Exception as e:
        return dict(ok=False, model=_model(), note=f'{type(e).__name__}: {str(e)[:300]}')


if __name__ == '__main__':
    if len(sys.argv) > 1 and sys.argv[1] == 'ping':
        r = ping(); print(json.dumps(r, indent=1)); sys.exit(0 if r['ok'] else 1)
    if len(sys.argv) > 3 and sys.argv[1] == 'review':
        bom = json.load(open(sys.argv[2])); ch = json.load(open(sys.argv[3]))
        flags = [f for f in ch.get('flags', []) if f.get('sev') == 'FLAG']
        r = revise(bom, flags, apply='--apply' in sys.argv)
        outp = os.path.join(os.path.dirname(os.path.abspath(sys.argv[2])), 'llm_proposals.json')
        json.dump(r, open(outp, 'w'), indent=1, default=str)
        if r['applied']: json.dump(bom, open(sys.argv[2], 'w'), indent=1, default=str)
        print(f"{r['status']}: {r.get('n_changes', 0)} changes ({len(r['rejected'])} rejected), {len(r['questions'])} questions -> {outp}")
        sys.exit(0)
    print(__doc__); sys.exit(2)
