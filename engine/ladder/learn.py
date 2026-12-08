"""Learning with a gate: evidence from scored runs -> tier suggestions -> a person approves -> a new rulebook version.
Nothing here changes a rule on its own, and nothing edits engine code.

  python -m ladder.learn causes <out>            write <out>/causes.csv: one row per R&D line, fill "cause" (and "rule" for conventions) in Excel
  python -m ladder.learn collect <out>           store the run's evidence (rule changes vs R&D values) + the coded causes
  python -m ladder.learn suggest                 tier suggestions per rule code, from OUT-OF-SAMPLE evidence only
  python -m ladder.learn approve CODE TIER "why" write standards/rulebook_v<N+1>.json with one tier change and the evidence

Evidence: a change a rule made (code, part, field, old -> new) is a HIT when the new value is closer to R&D's value for the
matched line. Suggestions follow the rulebook tiers: Tier 1 needs >= 3 buyers, >= 80% hit, no buyer below 50%; a Tier 1 rule
failing on a buyer (< 50%) goes to Tier 2; < 50% overall goes to Tier 3. A rule that keeps hitting is never demoted because
the sample is small. Re-running one product is not new evidence: counts are by distinct product.
Causes: OK / misread (engine) / R&D convention / R&D slip / different drawing revision / missing line (engine) / extra line (engine) / price basis.
'R&D convention' rows with a written rule become Tier 3 rule ideas (they need code, written in a Claude session)."""
import csv, glob, json, os, re, sys, time
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
STD = os.path.join(HERE, '..', 'standards')
LDIR = os.path.join(STD, 'learning')
EVID, IDEAS = os.path.join(LDIR, 'evidence.json'), os.path.join(LDIR, 'rule_ideas.json')
FIELD = {'T': 1, 'W': 2, 'L': 3, 'qty': 4}
CAUSES = ['OK', 'misread (engine)', 'R&D convention', 'R&D slip', 'different drawing revision', 'missing line (engine)', 'extra line (engine)', 'price basis']
NOT_GATED = {'L1', 'L2', 'L3', 'L4', 'L5', 'R5', 'LLM'}   # buyer-table habits and stage-5 adjustments: tuned in the buyer table, not the gate
MIN_OBS, MIN_PRODUCTS = 5, 2


def _j(p, d=None):
    return json.load(open(p, encoding='utf-8')) if os.path.exists(p) else d


def _w(p, o):
    os.makedirs(os.path.dirname(p), exist_ok=True); json.dump(o, open(p, 'w', encoding='utf-8'), indent=1, default=str, ensure_ascii=False)


def _num(x):
    try: return float(x)
    except (TypeError, ValueError): return None


def causes_csv(out):
    sc = _j(os.path.join(out, 'score.json'))
    if not sc: raise SystemExit('No score.json in this folder: the run had no R&D sheet.')
    p = os.path.join(out, 'causes.csv')
    with open(p, 'w', newline='', encoding='utf-8-sig') as f:
        w = csv.writer(f); w.writerow(['row', 'rnd_line', 'rnd_mat_T_W_L_qty', 'engine_line', 'engine_mat_T_W_L_qty', 'score', 'cause', 'rule (for R&D convention)', 'note'])
        for i, r in enumerate(sc['rows']):
            s = sum(r['s'].values()) / 5
            w.writerow([i, r['rd'], ' / '.join(map(str, r['rd_v'] or [])), r['mine'] or '- missing', ' / '.join(map(str, r['my_v'] or [])), f'{s:.0%}', 'OK' if s >= 0.999 else '', '', ''])
    print(f'written {p} - allowed causes: ' + ', '.join(CAUSES))


def collect(out):
    S, sc, ch, bom = (_j(os.path.join(out, f)) for f in ('run_summary.json', 'score.json', 'changes.json', 'bom_final.json'))
    if not (S and sc and ch and bom): raise SystemExit('The folder needs run_summary.json, score.json, changes.json and bom_final.json (a finished run with an R&D sheet).')
    buyer, product, ins = bom.get('buyer') or S.get('buyer_table') or '?', S['product'], bool(S.get('in_sample'))
    by_mine = {r['mine']: r for r in sc['rows'] if r.get('mine')}
    rows = []
    for l in ch['log']:
        f = l.get('field')
        if f not in FIELD or l.get('part') not in by_mine: continue
        old, new, rd = _num(l.get('old')), _num(l.get('new')), _num(by_mine[l['part']]['rd_v'][FIELD[f]])
        if None in (old, new, rd) or old == new: continue
        rows.append(dict(product=product, buyer=buyer, in_sample=ins, run=S['started'], code=l['code'], rule=l.get('rule', ''), part=l['part'], field=f,
                         old=old, new=new, rnd=rd, hit=abs(new - rd) < abs(old - rd)))
    ev = [e for e in _j(EVID, []) if e['product'] != product] + rows
    _w(EVID, ev)
    ideas = [x for x in _j(IDEAS, []) if x['product'] != product]
    cp = os.path.join(out, 'causes.csv'); n_c = 0
    if os.path.exists(cp):
        for r in csv.DictReader(open(cp, encoding='utf-8-sig')):
            c = (r.get('cause') or '').strip()
            if c and c not in CAUSES: print(f"  row {r['row']}: unknown cause {c!r} ignored (allowed: {', '.join(CAUSES)})"); continue
            n_c += bool(c)
            rule = (r.get('rule (for R&D convention)') or '').strip()
            if c == 'R&D convention' and rule:
                ideas.append(dict(product=product, buyer=buyer, in_sample=ins, rnd_line=r['rnd_line'], rule=rule, status='Tier 3 - to implement'))
    _w(IDEAS, ideas)
    print(f"{product}: {len(rows)} rule changes compared with R&D ({sum(r['hit'] for r in rows)} hits){' - IN-SAMPLE, not used for tiers' if ins else ''}; "
          f"{n_c} causes coded; {len([x for x in ideas if x['product'] == product])} rule ideas")


def current_rulebook():
    fs = sorted(glob.glob(os.path.join(STD, 'rulebook_v*.json')), key=lambda f: int(re.search(r'_v(\d+)\.json$', f).group(1)))
    return fs[-1]


def suggestions():
    gate = _j(current_rulebook())['engine_gate']
    by = defaultdict(list)
    for e in _j(EVID, []):
        if not e['in_sample']: by[e['code']].append(e)
    out = []
    for code, es in sorted(by.items()):
        buyers = defaultdict(list)
        for e in es: buyers[e['buyer']].append(e['hit'])
        rate = {b: round(sum(h) / len(h), 2) for b, h in buyers.items()}
        overall = round(sum(e['hit'] for e in es) / len(es), 2); prods = len({e['product'] for e in es}); cur = gate.get(code, 1)
        if code in NOT_GATED: sug, why = None, 'buyer habit / stage-5 adjustment: tune it in the buyer table, not the rulebook'
        elif len(es) < MIN_OBS or prods < MIN_PRODUCTS: sug, why = None, f'not enough evidence: {len(es)} changes on {prods} product(s); needs {MIN_OBS} on {MIN_PRODUCTS}+'
        elif overall < 0.5: sug, why = 3, f'{overall:.0%} hit: moves values away from R&D more often than towards'
        elif min(rate.values()) < 0.5 and cur == 1: sug, why = 2, f'fails on a buyer: {rate}'
        elif len(buyers) >= 3 and overall >= 0.8 and min(rate.values()) >= 0.5: sug, why = 1, f'{len(buyers)} buyers, {overall:.0%} hit, worst buyer {min(rate.values()):.0%}'
        else: sug, why = cur, f'consistent with tier {cur} ({overall:.0%} on {len(buyers)} buyer(s))'
        out.append(dict(code=code, tier_now=cur, suggested=sug, change=sug not in (None, cur), why=why, changes=len(es), products=prods, hit=overall, per_buyer=rate))
    return out


def approve(code, tier, why):
    tier = int(tier)
    if tier not in (1, 2, 3): raise SystemExit('tier must be 1, 2 or 3')
    if code in NOT_GATED: raise SystemExit(f'{code} is tuned in the buyer table, not the rulebook')
    if not why.strip(): raise SystemExit('write why')
    src = current_rulebook(); b = _j(src); old = b['engine_gate'].get(code, 1)
    if old == tier: raise SystemExit(f'{code} is already tier {tier}')
    n = int(re.search(r'_v(\d+)\.json$', src).group(1)) + 1
    b['engine_gate'][code] = tier; b['version'] = f'{n}.0'; b['date'] = time.strftime('%Y-%m-%d')
    b.setdefault('changes', []).append(dict(version=f'v{n}', date=b['date'], code=code, tier_from=old, tier_to=tier, why=why,
                                            evidence=next((s for s in suggestions() if s['code'] == code), None)))
    dst = os.path.join(STD, f'rulebook_v{n}.json'); _w(dst, b)
    print(f'written {dst}: {code} tier {old} -> {tier}. New runs use it by default; product files that pin rulebook_v{n - 1}.json keep the old one.')
    print('Now: add the decision to docs/DECISIONS.md and CHANGELOG.md, run python -m ladder.regress, and save baselines once approved.')


if __name__ == '__main__':
    a = sys.argv[1:]
    if a[:1] == ['causes'] and len(a) == 2: causes_csv(a[1])
    elif a[:1] == ['collect'] and len(a) == 2: collect(a[1])
    elif a[:1] == ['suggest']:
        for s in suggestions():
            print(f"{s['code']:8s} tier {s['tier_now']} -> {s['suggested'] if s['suggested'] else '-'}{'  CHANGE' if s['change'] else ''} | {s['changes']} changes, {s['products']} products, hit {s['hit']:.0%} {s['per_buyer']} | {s['why']}")
    elif a[:1] == ['approve'] and len(a) == 4: approve(a[1], a[2], a[3])
    else: print(__doc__); sys.exit(2)
