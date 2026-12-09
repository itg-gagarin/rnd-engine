"""Step 2 of the target engine (D-14): read the drawing's must-read notes and embedded pictures ONCE with Claude.

The answer is a list of suggestions, one per note or picture: what kind it is, the facts in it, and a suggested
acknowledgement. Nothing is acknowledged automatically: rung 0 still blocks until a person writes notes_ack
(the review panel offers the suggestion). Cached by the DWG's checksum, so "Run again" does not pay twice.

Sends drawing content, so it runs only when llm.send_drawing_content is true (D-02 amendment)."""
import hashlib, json, os

MAX_PICTURES = 8              # pictures per call; more are listed for a person


def read(inv, gateway, dwg_sha, stage='0b notes'):
    notes = inv.get('must_read') or []
    pics = [p for p in inv.get('pictures') or [] if p.get('png') and os.path.exists(p['png'])]
    if not notes and not pics:
        return dict(status='nothing to read', notes=[])
    lines = [f"{n['id']} | {n.get('kind', 'text')} | {n.get('text', '')[:3000]}" for n in notes]
    images, shown = [], []
    for p in pics[:MAX_PICTURES]:
        with open(p['png'], 'rb') as f: images.append(('image/png', f.read()))
        shown.append(p['id'])
    q = ('Notes (id | kind | text):\n' + '\n'.join(lines) +
         (f"\n\nEmbedded pictures, in the order of the images above: {', '.join(shown)}" if shown else '') +
         '\n\nReturn one entry per note id and per picture id.')
    key = dict(dwg=dwg_sha, notes=hashlib.sha256(json.dumps(lines).encode()).hexdigest(), pictures=shown)
    a = gateway.ask('notes', q, key_inputs=key, images=images, stage=stage, drawing_content=True)
    out = dict(status=a.status, note=a.note, notes=(a.data or {}).get('notes', []),
               not_shown=[p['id'] for p in pics[MAX_PICTURES:]])
    known = {n['id'] for n in notes} | set(shown)
    out['notes'] = [n for n in out['notes'] if n.get('id') in known]          # ignore ids Claude made up
    return out
