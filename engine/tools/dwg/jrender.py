"""Render LibreDWG JSON model space (with block inserts) to PNG.
usage: jrender.py json out.png x0,y0,x1,y1 [figw] [dpi] [--dims] [--text]
"""
import json, sys, math, pickle, os
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.collections import LineCollection

def H(h):
    if isinstance(h, list): return h[-1]
    return h

def load(path):
    pk = path + '.pkl'
    if os.path.exists(pk): return pickle.load(open(pk, 'rb'))
    import jfix                                            # repairs damaged values in LibreDWG's output
    d = jfix.load(open(path, encoding='utf-8', errors='replace').read())[0]
    objs = d['OBJECTS']
    byh = {}; owned = {}
    for o in objs:
        h = H(o.get('handle'))
        byh[h] = o
    cur = None
    # entities of blocks: use ownerhandle
    for o in objs:
        if 'entity' in o:
            ow = H(o.get('ownerhandle')) if o.get('ownerhandle') is not None else None
            owned.setdefault(ow, []).append(o)
    # block header -> block base point
    res = (objs, byh, owned)
    pickle.dump(res, open(pk, 'wb'))
    return res

def tf(pt, M):
    x, y = pt[0], pt[1]
    a, b, c, d, e, f = M
    return (a * x + b * y + e, c * x + d * y + f)

def mul(M1, M2):  # M1 after M2
    a1, b1, c1, d1, e1, f1 = M1; a2, b2, c2, d2, e2, f2 = M2
    return (a1 * a2 + b1 * c2, a1 * b2 + b1 * d2, c1 * a2 + d1 * c2, c1 * b2 + d1 * d2,
            a1 * e2 + b1 * f2 + e1, c1 * e2 + d1 * f2 + f1)

I = (1, 0, 0, 1, 0, 0)

def walk(ents, M, byh, owned, segs, texts, dims, depth=0, opts=None):
    for o in ents:
        t = o.get('entity')
        if o.get('invisible'): continue
        try:
            if t == 'LINE':
                segs.append((tf(o['start'], M), tf(o['end'], M)))
            elif t == 'LWPOLYLINE':
                pts = [tf(p, M) for p in o['points']]
                closed = o.get('flag', 0) & 512 or o.get('flag', 0) & 1
                for i in range(len(pts) - 1): segs.append((pts[i], pts[i + 1]))
                if closed and len(pts) > 2: segs.append((pts[-1], pts[0]))
            elif t in ('POLYLINE_2D', 'POLYLINE_3D'):
                # old-style polyline: its vertices are separate entities it owns (Rhino and ODA exports write these;
                # 18 Dec 2026: a vanity drawing saved from Rhino had its sheets' outlines as POLYLINE_2D only)
                vs = [v for v in owned.get(H(o.get('handle')), []) if str(v.get('entity', '')).startswith('VERTEX')]
                pts = [tf(v['point'], M) for v in vs if v.get('point') is not None and not (v.get('flag', 0) & 16)]
                for i in range(len(pts) - 1): segs.append((pts[i], pts[i + 1]))
                if (o.get('flag', 0) & 1) and len(pts) > 2: segs.append((pts[-1], pts[0]))
            elif t in ('ARC', 'CIRCLE'):
                c = o['center']; r = o['radius']
                a0 = o.get('start_angle', 0); a1 = o.get('end_angle', 2 * math.pi)
                if t == 'CIRCLE': a0, a1 = 0, 2 * math.pi
                if a1 < a0: a1 += 2 * math.pi
                n = max(8, int((a1 - a0) / 0.2))
                pts = [tf((c[0] + r * math.cos(a0 + (a1 - a0) * k / n), c[1] + r * math.sin(a0 + (a1 - a0) * k / n)), M) for k in range(n + 1)]
                for i in range(n): segs.append((pts[i], pts[i + 1]))
            elif t == 'ELLIPSE':
                c = o['center']; ma = o['sm_axis']; ratio = o['axis_ratio']
                a0, a1 = o.get('start_angle', 0), o.get('end_angle', 2 * math.pi)
                if a1 < a0: a1 += 2 * math.pi
                L = math.hypot(ma[0], ma[1]); ang = math.atan2(ma[1], ma[0])
                n = 24; pts = []
                for k in range(n + 1):
                    u = a0 + (a1 - a0) * k / n
                    x = L * math.cos(u); y = L * ratio * math.sin(u)
                    pts.append(tf((c[0] + x * math.cos(ang) - y * math.sin(ang), c[1] + x * math.sin(ang) + y * math.cos(ang)), M))
                for i in range(n): segs.append((pts[i], pts[i + 1]))
            elif t == 'SPLINE':
                p = o.get('fit_pts') or o.get('ctrl_pts') or []
                pts = [tf(q if not isinstance(q, dict) else (q.get('x', 0), q.get('y', 0)), M) for q in p]
                for i in range(len(pts) - 1): segs.append((pts[i], pts[i + 1]))
            elif t == 'HATCH':
                if opts is not None and 'hatch_list' in opts:   # hatches with their block placement applied (11 Dec 2026)
                    hl = opts['hatch_list']
                    pts = []
                    for path in o.get('paths', []) or []:
                        for sg in path.get('segs', []) or []:
                            for k in ('first_endpoint', 'second_endpoint', 'center'):
                                if isinstance(sg.get(k), list) and len(sg[k]) >= 2: pts.append(tf(sg[k][:2], M))
                        for q in path.get('polyline_paths', []) or []:
                            pt = q.get('point') if isinstance(q, dict) else q
                            if isinstance(pt, list) and len(pt) >= 2: pts.append(tf(pt[:2], M))
                    pts = [q for q in pts if all(isinstance(v, (int, float)) and v == v for v in q)]
                    loops = []                                   # each boundary loop on its own (15 Dec 2026): one hatch can fill
                    for path in o.get('paths', []) or []:        # several separate solids, or a solid with a hole
                        lp = []
                        for sg in path.get('segs', []) or []:
                            for k in ('first_endpoint', 'second_endpoint'):
                                if isinstance(sg.get(k), list) and len(sg[k]) >= 2: lp.append(tf(sg[k][:2], M))
                        for q in path.get('polyline_paths', []) or []:
                            pt = q.get('point') if isinstance(q, dict) else q
                            if isinstance(pt, list) and len(pt) >= 2: lp.append(tf(pt[:2], M))
                        lp = [q for q in lp if all(isinstance(v, (int, float)) and v == v for v in q)]
                        if len(lp) >= 3: loops.append(lp)
                    if pts:
                        hl.append(dict(pattern=o.get('name'), box=(min(q[0] for q in pts), min(q[1] for q in pts), max(q[0] for q in pts), max(q[1] for q in pts)),
                                       loops=loops))
                if opts and opts.get('hatch'):
                    for path in o.get('paths', []):
                        pp = [tf(q['point'], M) for q in path.get('polyline_paths', [])]
                        for i in range(len(pp)): segs.append((pp[i], pp[(i + 1) % len(pp)]))
            elif t == 'SOLID':
                pass
            elif t == 'TEXT':
                texts.append((tf(o['ins_pt'], M), o['text_value'], o.get('height', 2)))
            elif t == 'MTEXT':
                s = o['text']
                if len(s) < 80: texts.append((tf(o['ins_pt'], M), s, o.get('text_height', 2)))
            elif t.startswith('DIMENSION'):
                span = None                                       # the two points the dimension measures between (10 Dec 2026)
                if t == 'DIMENSION_LINEAR' or t == 'DIMENSION_ALIGNED':
                    try: span = (tf(o['xline1_pt'], M), tf(o['xline2_pt'], M))
                    except (KeyError, TypeError, IndexError): span = None
                dims.append((tf(o['text_midpt'], M), o.get('act_measurement'), o.get('user_text'), span))
            elif t == 'INSERT' and depth < 6:
                bh = H(o['block_header'])
                hdr = byh.get(bh)
                if hdr is None: continue
                base = (0, 0)
                ents2 = owned.get(bh, [])
                for e in ents2:
                    if e.get('entity') == 'BLOCK' and 'base_pt' in e: base = e['base_pt']
                sx, sy = o['scale'][0], o['scale'][1]; r = o.get('rotation', 0)
                cs, sn = math.cos(r), math.sin(r)
                ip = o['ins_pt']
                L = (cs * sx, -sn * sy, sn * sx, cs * sy, ip[0], ip[1])
                Bm = (1, 0, 0, 1, -base[0], -base[1])
                walk(ents2, mul(M, mul(L, Bm)), byh, owned, segs, texts, dims, depth + 1, opts)
        except Exception as ex:
            pass

def model(objs):
    return [o for o in objs if o.get('entmode') == 2]

if __name__ == '__main__':
    js, out, box = sys.argv[1], sys.argv[2], [float(v) for v in sys.argv[3].split(',')]
    figw = float(sys.argv[4]) if len(sys.argv) > 4 else 14
    dpi = int(sys.argv[5]) if len(sys.argv) > 5 else 110
    flags = sys.argv[6:]
    objs, byh, owned = load(js)
    segs, texts, dims = [], [], []
    walk(model(objs), I, byh, owned, segs, texts, dims, opts={'hatch': '--hatch' in flags})
    x0, y0, x1, y1 = box
    def inb(p): return x0 <= p[0] <= x1 and y0 <= p[1] <= y1
    segs = [s for s in segs if inb(s[0]) or inb(s[1])]
    fig = plt.figure(figsize=(figw, figw * (y1 - y0) / (x1 - x0)))
    ax = fig.add_axes([0, 0, 1, 1]); ax.set_xlim(x0, x1); ax.set_ylim(y0, y1); ax.set_aspect('equal'); ax.axis('off')
    ax.add_collection(LineCollection(segs, linewidths=0.4, colors='k'))
    scale = (x1 - x0) / figw  # units per inch
    if '--dims' in flags:
        for dd in dims:
            p, m = dd[0], dd[1]
            if inb(p) and m is not None:
                ax.text(p[0], p[1], f'{m:g}', fontsize=max(4, min(9, 600 / scale)), color='red', ha='center', va='center')
    if '--text' in flags:
        for p, s, h in texts:
            if inb(p): ax.text(p[0], p[1], s[:40], fontsize=max(3, min(8, h * 72 / scale)), color='blue')
    fig.savefig(out, dpi=dpi)
    print('segs', len(segs))
