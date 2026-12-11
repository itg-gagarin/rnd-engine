"""Stage 3 - REDRAW: draw the breakdown back as a drawing.
Every part carries its NET geometry (as drawn, without costing spares) as one or more boxes in product coordinates:
  X = width from the left outside face, Y = depth from the front face, Z = height from the floor (mm).
A view maps two product axes onto drawing coordinates of the original DWG, so the redraw lands exactly on top of the original view.
  views = {'front': dict(axes=('X','Z'), origin=(x0, y0), sign=(1, 1), box=(x0,y0,x1,y1), zcut=None), ...}
Plan views may carry zrange=(z0, z1): only parts overlapping that height band are drawn (a plan section).
Outputs: DXF with one layer per assembly (+ part labels) and PNG per view."""
import json, math
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle

AX = {'X': 0, 'Y': 1, 'Z': 2}


def boxes(p):
    """net boxes of a part: p['geo'] = list of [x0,x1,y0,y1,z0,z1]"""
    return [b for b in (p.get('geo') or [])]


def project(b, v):
    a, c = v['axes']; ia, ic = AX[a], AX[c]
    lo = [b[0], b[2], b[4]]; hi = [b[1], b[3], b[5]]
    sa, sc = v.get('sign', (1, 1))
    ox, oy = v['origin']
    xs = sorted([ox + sa * lo[ia], ox + sa * hi[ia]]); ys = sorted([oy + sc * lo[ic], oy + sc * hi[ic]])
    return xs[0], ys[0], xs[1], ys[1]


def in_view(b, v):
    """A plan view with zrange is a horizontal section: it shows the parts cut at that height AND everything seen below
    the cut (11 Dec 2026: drawing only the cut band left most of a real plan "unexplained" - NI1 58 % -> 86 %)."""
    zr = v.get('zrange')
    if not zr: return True
    return b[4] < zr[1] - 0.1


def rects(bom, v):
    out = []
    for p in bom['parts']:
        if p['role'] == 'assembly' or not p.get('qty'): continue
        for b in boxes(p):
            if in_view(b, v): out.append(dict(id=p['id'], name=p['name'], asm=p.get('asm') or 'LOOSE', shape=p.get('shape', 'box'), r=project(b, v)))
    return out


def write_dxf(bom, views, path):
    import ezdxf
    doc = ezdxf.new('R2010'); msp = doc.modelspace()
    for vn, v in views.items():
        for r in rects(bom, v):
            import re as _re; lay = _re.sub(r'[^A-Za-z0-9_-]', '_', 'AI_' + r['asm'][:24])
            if lay not in doc.layers: doc.layers.add(lay)
            x0, y0, x1, y1 = r['r']
            msp.add_lwpolyline([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], close=True, dxfattribs=dict(layer=lay))
            if (x1 - x0) > 25 and (y1 - y0) > 6:
                msp.add_text(r['id'], dxfattribs=dict(layer=lay, height=min(5, (y1 - y0) * 0.6))).set_placement(((x0 + x1) / 2, (y0 + y1) / 2), align=ezdxf.enums.TextEntityAlignment.MIDDLE_CENTER)
    doc.saveas(path)


def colour(i):
    return plt.cm.tab20(i % 20)


def draw_png(bom, views, segs, path, title=''):
    """side by side per view: left = original DWG lines, right = redraw; third panel = overlay"""
    n = len(views)
    fig, axs = plt.subplots(n, 3, figsize=(21, 7 * n))
    if n == 1: axs = [axs]
    asms = sorted({(p.get('asm') or 'LOOSE') for p in bom['parts']})
    cmap = {a: colour(i) for i, a in enumerate(asms)}
    for row, (vn, v) in zip(axs, views.items()):
        x0, y0, x1, y1 = v['box']
        S = [s for s in segs if x0 <= s[0][0] <= x1 and y0 <= s[0][1] <= y1 and x0 <= s[1][0] <= x1 and y0 <= s[1][1] <= y1]
        for k, ax in enumerate(row):
            if k in (0, 2):
                for (a, b) in S: ax.plot([a[0], b[0]], [a[1], b[1]], color='0.15' if k == 0 else '0.65', lw=0.4)
            if k in (1, 2):
                for r in rects(bom, v):
                    rx0, ry0, rx1, ry1 = r['r']
                    ax.add_patch(Rectangle((rx0, ry0), rx1 - rx0, ry1 - ry0, fill=k == 1, alpha=0.25 if k == 1 else 1, lw=0.8,
                                           ec=cmap[r['asm']], fc=cmap[r['asm']] if k == 1 else 'none', ls='--' if r['shape'] != 'box' else '-'))
                    if k == 1 and (rx1 - rx0) > 30 and (ry1 - ry0) > 8:
                        ax.text((rx0 + rx1) / 2, (ry0 + ry1) / 2, r['id'], fontsize=6, ha='center', va='center')
            ax.set_xlim(x0, x1); ax.set_ylim(y0, y1); ax.set_aspect('equal'); ax.set_xticks([]); ax.set_yticks([])
            ax.set_title(f"{vn}: {['DWG (original)', 'REDRAW from breakdown', 'OVERLAY (grey DWG, colour redraw)'][k]}", fontsize=10)
    handles = [Rectangle((0, 0), 1, 1, fc=cmap[a], alpha=0.5) for a in asms]
    fig.legend(handles, asms, loc='lower center', ncol=5, fontsize=8)
    fig.suptitle(title, fontsize=12)
    fig.tight_layout(rect=(0, 0.03, 1, 0.98))
    fig.savefig(path, dpi=80); plt.close(fig)


def missing_geo(bom):
    return [p for p in bom['parts'] if p['role'] != 'assembly' and p.get('qty') and not p.get('geo') and not p.get('no_geo')]


def write_dwg(dxf_path, dwg_path):
    """The redraw as a DWG too (LibreDWG dxf2dwg; DWG writing in LibreDWG is marked experimental, so the DXF stays the
    safe file). Returns the path, or None when dxf2dwg is not installed or fails."""
    import os, shutil, subprocess
    exe = shutil.which('dxf2dwg') or (os.path.join(os.environ['LIBREDWG_HOME'], 'bin', 'dxf2dwg') if os.environ.get('LIBREDWG_HOME') else None)
    if not exe or not os.path.exists(exe) or not os.path.exists(dxf_path): return None
    try:
        subprocess.run([exe, '-y', '-o', dwg_path, dxf_path], capture_output=True, timeout=120)
    except Exception:
        return None
    return dwg_path if os.path.exists(dwg_path) and os.path.getsize(dwg_path) > 0 else None
