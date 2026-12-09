"""Step 6 of the target engine (D-14): send ONLY what the redraw check could not settle to Claude, each item with a small
crop of the drawing, and turn the answers into proposals for the person who clears the block.

Items: stage-4 line clusters left UNRESOLVED and hatched sections / X-boxes no part covers. Each crop shows the drawing
lines (grey), the engine's parts (blue) and the item (red box). Answers never resolve anything by themselves: a
"missing_part" verdict tells the person to add the part; other verdicts pre-fill the resolution form.

Sends drawing content, so it runs only when llm.send_drawing_content is true (D-02 amendment)."""
import hashlib, io, json

from . import settings as ST

PER_CALL = 10                  # items (and crops) per question


def items(clusters, sections):
    out = []
    for c in clusters or []:
        if c.get('resolved') == 'UNRESOLVED':
            out.append(dict(kind='cluster', view=c['view'], at=c['at'], length=c.get('length')))
    for s in sections or []:
        if not s.get('part'):
            out.append(dict(kind='section', view=s['view'], at=s['at'], size=s.get('size'), section_kind=s.get('kind')))
    for i, it in enumerate(out): it['id'] = f'x{i + 1}'
    return out


def _centre(it, v):
    a, c = v['axes']; ox, oy = v['origin']; sa, sc = v.get('sign', (1, 1))
    mid = lambda x: (x[0] + x[1]) / 2 if isinstance(x, (list, tuple)) else x
    return ox + sa * mid(it['at'][a]), oy + sc * mid(it['at'][c])


def crop(it, views, segs, bom, half=None):
    """PNG bytes of a small picture around one item."""
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from matplotlib.patches import Rectangle
    from .redraw import rects
    half = ST.get('reconcile', 'crop_half_size_mm', half)
    v = views[it['view']]
    cx, cy = _centre(it, v)
    fig, ax = plt.subplots(figsize=(3.2, 3.2))
    for (p, q) in segs:
        if max(p[0], q[0]) >= cx - half and min(p[0], q[0]) <= cx + half and max(p[1], q[1]) >= cy - half and min(p[1], q[1]) <= cy + half:
            ax.plot([p[0], q[0]], [p[1], q[1]], color='0.35', lw=0.5)
    for r in rects(bom, v):
        x0, y0, x1, y1 = r['r']
        if x1 >= cx - half and x0 <= cx + half and y1 >= cy - half and y0 <= cy + half:
            ax.add_patch(Rectangle((x0, y0), x1 - x0, y1 - y0, fill=False, ec='tab:blue', lw=0.8))
    if it['kind'] == 'section':
        a, c = v['axes']; sa, sc = v.get('sign', (1, 1)); ox, oy = v['origin']
        xs = sorted(ox + sa * x for x in it['at'][a]); ys = sorted(oy + sc * y for y in it['at'][c])
        ax.add_patch(Rectangle((xs[0], ys[0]), xs[1] - xs[0], ys[1] - ys[0], fill=False, ec='red', lw=1.4))
    else:
        h = 12
        ax.add_patch(Rectangle((cx - h, cy - h), 2 * h, 2 * h, fill=False, ec='red', lw=1.4))
    ax.set_xlim(cx - half, cx + half); ax.set_ylim(cy - half, cy + half); ax.set_aspect('equal'); ax.set_xticks([]); ax.set_yticks([])
    buf = io.BytesIO(); fig.savefig(buf, format='png', dpi=80); plt.close(fig)
    return buf.getvalue()


def ask(found, views, segs, bom, gateway, dwg_sha, labels=(), stage='6 exceptions'):
    """Ask about every item, PER_CALL at a time. Returns {status, proposals: [item + verdict...], notes}."""
    if not found: return dict(status='nothing to ask', proposals=[])
    parts_sha = hashlib.sha256(json.dumps(bom['parts'], sort_keys=True, default=str).encode()).hexdigest()
    proposals, statuses, notes = [], [], []
    for i in range(0, len(found), PER_CALL):
        chunk = found[i:i + PER_CALL]
        imgs = [('image/png', crop(it, views, segs, bom)) for it in chunk]
        desc = [dict(id=it['id'], kind=it['kind'], view=it['view'], at=it['at'], length_mm=it.get('length'), size=it.get('size')) for it in chunk]
        q = ('Findings, in the order of the crops above:\n' + json.dumps(desc) +
             ('\nLabelled sizes on the drawing: ' + '; '.join(list(labels)[:60]) if labels else '') +
             '\nAnswer every finding id.')
        a = gateway.ask('exceptions', q, key_inputs=dict(dwg=dwg_sha, parts=parts_sha, items=desc), images=imgs, stage=stage, drawing_content=True)
        statuses.append(a.status)
        if a.note: notes.append(a.note)
        got = {x['id']: x for x in (a.data or {}).get('answers', [])}
        for it in chunk:
            if it['id'] in got: proposals.append(dict(it, **{k: v for k, v in got[it['id']].items() if k != 'id'}))
    status = 'answered' if statuses and all(s in ('answered', 'cached') for s in statuses) else (statuses[0] if len(set(statuses)) == 1 else 'partly answered')
    return dict(status=status, proposals=proposals, notes=sorted(set(notes)), asked=len(found))
