"""Pass ladder runner. Rung by rung (0 read everything, 1 parts, 2 material, 3 cost): run the checks, apply every FIX, log it as a new pass,
repeat the rung until it is clean (max 4 passes per rung). FLAG / BLOCK findings are collected for the reviewer or the LLM reviser."""
from . import settings as ST
import copy, json, os
from .checks import RUNGS, RUNG_NAME, Finding
from . import rulebook as RB


def apply(b, f, pass_no, log):
    ch = f.change
    if '_bom' in ch:
        for k, v in ch['_bom'].items():
            log.append(dict(pass_no=pass_no, code=f.code, rule=f.rule, conf=f.conf, part='(sheet)', field=k, old=str(b.get(k))[:80], new=str(v)[:80], msg=f.msg))
            b[k] = v
        return
    if '_add' in ch:
        p = dict(ch['_add']); p['id'] = f"X{len(b['parts']) + 1:02d}"; p.setdefault('asm', None); p.setdefault('offcut', False); p.setdefault('note', f'{f.rule} (added by ladder)')
        b['parts'].append(p)
        log.append(dict(pass_no=pass_no, code=f.code, rule=f.rule, conf=f.conf, part=p['name'], field='ADD', old='', new=f"{p['T']} x {p['W']} x {p['L']} q{p['qty']} {p['mat']}", msg=f.msg))
        return
    p = next(x for x in b['parts'] if x['id'] == f.part)
    if ch.get('_remove'):
        b['parts'] = [x for x in b['parts'] if x['id'] != f.part]
        log.append(dict(pass_no=pass_no, code=f.code, rule=f.rule, conf=f.conf, part=p['name'], field='REMOVE', old=f"{p['T']} x {p['W']} x {p['L']} q{p['qty']}", new='', msg=f.msg))
        return
    for k, v in ch.items():
        log.append(dict(pass_no=pass_no, code=f.code, rule=f.rule, conf=f.conf, part=p['name'], field=k, old=p.get(k), new=v, msg=f.msg))
        p[k] = v
    if not k.startswith('_'):
        p['note'] = (p.get('note') or '') + f' | ladder {f.code}: {f.rule}'


def run(bom, rules, std=None, inventory=None, max_per_rung=None, stop_on_block=True, use_rulebook=True, rungs=None, table=None):
    """table: the checks per rung (default RUNGS; an AI draft runs DRAFT_RUNGS, checks.py)"""
    T = table or RUNGS
    max_per_rung = ST.get('ladder', 'max_passes_per_rung', max_per_rung)
    b = copy.deepcopy(bom)
    ctx = dict(rules=rules, std=std, inventory=inventory)
    log, passes, open_items = [], [], []
    pass_no = 1
    passes.append(dict(pass_no=1, rung='input', fixes=0, snapshot=copy.deepcopy(b)))
    for rung in sorted(rungs if rungs is not None else T):
        for it in range(max_per_rung):
            found = [f for chk in T.get(rung, []) for f in chk(b, ctx)]
            if use_rulebook: found = [RB.gate(f, ctx) for f in found]
            blocks = [f for f in found if f.sev == 'BLOCK']
            if blocks and stop_on_block:
                open_items += blocks
                return dict(bom=b, log=log, passes=passes, open=[vars(x) for x in open_items], stopped=f'rung {rung} BLOCK')
            fixes = [f for f in found if f.sev == 'FIX']
            if it == 0:
                open_items += [f for f in found if f.sev in ('FLAG',)]
            if not fixes: break
            pass_no += 1
            for f in fixes:
                try: apply(b, f, pass_no, log)
                except StopIteration: pass
            passes.append(dict(pass_no=pass_no, rung=f'{rung} {RUNG_NAME[rung]}', fixes=len(fixes), snapshot=copy.deepcopy(b)))
    # de-duplicate flags
    seen, flags = set(), []
    for f in open_items:
        k = (f.code, f.msg)
        if k not in seen: seen.add(k); flags.append(vars(f))
    return dict(bom=b, log=log, passes=passes, open=flags, stopped=None)
