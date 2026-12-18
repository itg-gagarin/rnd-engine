"""The solid woods the MBF form prices (rev 30-10-26, sheet 'Matrix Price' B206:C233): code -> (index in the list, name).

The form has four wood slots (Tgl - Ket B15, D15, I15, P15: an index into this list). A part costed in solid wood carries the
wood's code in column H; a code the four slots do not hold costs nothing. Until 18 Dec 2026 the engine knew only M (mahogany)
and MX (mixwood) and fixed the slots to M, MX, K, MA, so a pine drawer box on an R&D sheet (Serena 60, code P on R&D's own
costing) could not be costed at all. Now every code of the form's list is a solid wood, and the slots follow the woods the
parts use (D-69)."""
import re

CODES = {
    'M': (1, 'MAHONI NON FSC'), 'P': (2, 'PINUS lokal NON FSC'), 'K': (3, 'KARET NON FSC'), 'R': (4, 'RED OAK 4/4 1 com NON FSC'),
    'RO': (5, 'RED OAK 5/4 1 com NON FSC'), 'SU': (8, 'SUNGKAI NON FSC'), 'J': (9, 'JATI NON FSC'), 'MI': (10, 'MINDI NON FSC'),
    'TP': (11, 'THERMO PINE NON FSC'), 'A': (12, 'AKASIA NON FSC'), 'MA': (13, 'MANGO NON FSC'), 'G': (14, 'GMELINA NON FSC'),
    'MF': (15, 'MAHONI FSC'), 'PF': (16, 'PINUS lokal FSC'), 'RF': (17, 'RED OAK FSC'), 'W': (19, 'WALNUT 6/4 1com NON FSC'),
    'WA': (20, 'WHITE ASH FSC'), 'B': (21, 'BALSA FSC'), 'S': (22, 'SENGON NON FSC'), 'MX': (23, 'MIXWOOD NON FSC'),
    'MXF': (24, 'MIXWOOD FSC'), 'PIF': (25, 'PINUS imp FSC'), 'PI': (26, 'PINUS imp NON FSC'), 'PC': (27, 'PINUS CLEAR NON FSC'),
    'OE': (28, 'OAK EUROPEAN 2000R 25%'),
}
DEFAULT_SLOTS = ('M', 'MX', 'K', 'MA')      # the engine's slots before D-69: kept when the parts use no other wood

# words written on drawings and material lists -> code (Indonesian and English). Only a single species is mapped: "OAK" or
# "PINE" alone could be several codes, so the most common one is taken and said in the part's note by the caller.
WORDS = {'MAHONI': 'M', 'MAHOGANY': 'M', 'PINUS': 'P', 'PINE': 'P', 'KARET': 'K', 'RUBBERWOOD': 'K', 'RUBBER WOOD': 'K',
         'SUNGKAI': 'SU', 'JATI': 'J', 'TEAK': 'J', 'MINDI': 'MI', 'AKASIA': 'A', 'ACACIA': 'A', 'MANGO': 'MA', 'GMELINA': 'G',
         'MIXWOOD': 'MX', 'MIX WOOD': 'MX', 'BALSA': 'B', 'WALNUT': 'W', 'WHITE ASH': 'WA', 'THERMO PINE': 'TP'}


def is_solid(code):
    return isinstance(code, str) and code.upper() in CODES and code not in ('m', 'p', 'l', 'y', 's')   # lower-case m/p/l/y are boards


def name(code):
    return CODES[code.upper()][1] if is_solid(code) else None


def slots(codes):
    """the four wood slots for the woods the parts use: those first (M and MX keep their usual slots when used), the
    engine's usual ones after. More than four woods: the first four by use, the rest are returned as not costable."""
    used = list(dict.fromkeys(c.upper() for c in codes if is_solid(c)))
    if len(used) > 4: return list(used[:4]), used[4:]
    out = [c for c in DEFAULT_SLOTS]
    rest = [c for c in used if c not in out]
    for c in rest:                                         # replace a usual slot nobody uses
        k = next(i for i in range(3, -1, -1) if out[i] not in used)
        out[k] = c
    return out, []


def code_for(text):
    """the wood code for a written species name ('SOLID PINUS', 'Mahoni', 'pine'), or None"""
    t = re.sub(r'\s+', ' ', str(text or '').upper()).strip()
    hits = [(m.start(), -len(w), c) for w, c in WORDS.items() for m in [re.search(r'(^|\W)' + re.escape(w) + r'(\W|$)', t)] if m]
    return min(hits)[2] if hits else None
