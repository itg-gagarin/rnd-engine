"""Rulebook gate (rulebook_v1.json): a FIX from a rule is applied only when its tier allows it.
Tier 1 = apply. Tier 2 = apply only when a buyer / collection table is given (std), otherwise FLAG. Tier 3 = always FLAG.
Tiers come from testing every rule on 15 R&D sheets from 6 buyer families (27 Nov 2026), not from the product the rule was learned on."""
import json, os, re
from .checks import Finding

DEFAULT = os.path.join(os.path.dirname(__file__), '..', 'standards', 'rulebook_v1.json')
BOOK = json.load(open(os.environ.get('MBF_RULEBOOK', DEFAULT)))


def use(path):
    """Point the gate at a frozen rulebook version (the platform freezes one per job)."""
    global BOOK
    BOOK = json.load(open(path))
    return BOOK.get('version')


def tier_of(f):
    if f.code == 'N22':
        m = f.msg.lower()
        if 'klos 350' in m or 'corner block' in m: return 3
        return 1
    return BOOK['engine_gate'].get(f.code, 1)


def rules_off():
    """the rule codes the owner switched off (engine setting ladder.rules_off)"""
    from . import settings as ST
    raw = str(ST.get('ladder', 'rules_off') or '')
    return {c.strip().upper() for c in re.split(r'[,;\s]+', raw) if c.strip() and c.strip().lower() != 'none'}


def gate(f, ctx):
    if f.sev != 'FIX': return f
    off = rules_off()
    if off:                                       # the finding's own code, or a rulebook code its rule names (e.g. 'N16', 'S10')
        named = {f.code.upper()} | set(re.findall(r'\b[A-Z]{1,2}\d{1,2}V?\b', str(f.rule or '').upper()))
        hit = sorted(off & named)
        if hit:
            return Finding(f.code, 'FLAG', f"[rule {', '.join(hit)} switched off by the owner, not applied] {f.msg}", f.part, {}, f"{f.rule} (switched off)", f.conf)
    t = tier_of(f)
    std = ctx.get('std') or {}
    # a Tier 2 rule needs a table that actually covers it: a collection standard (member widths) or a buyer table that lists the rule
    covered = bool(std.get('member_W')) or f.code in std.get('tier2_rules', [])
    if t == 3 or (t == 2 and not covered):
        why = 'seen on one buyer only' if t == 3 else ('buyer / collection specific and the buyer table does not cover this rule' if std else 'buyer / collection specific and no table for this buyer')
        return Finding(f.code, 'FLAG', f"[rulebook tier {t}, not applied: {why}] {f.msg}", f.part, {}, f"{f.rule} (tier {t})", f.conf)
    return f
