"""Prices for a costing (S2, owner 16 Dec 2026: "a module where we can upload the pricing source and its USD conversion").

Where prices come from, in this order:
  1. the product's own price book (product.json "price_book"), if it names one;
  2. else the master price list uploaded on the Master data page (standards/price_books/master.json, written from the
     upload by the platform), if there is one;
  3. else the MBF form's own month (Master Harga).
On top of any of them: the IDR per USD rate set on the Master data page for a month (standards/pricing_fx.json, one rate
for every product). The price book actually used is written to the run's work folder and named in the run summary.

Hardware lines the draft left without a price are priced from the price list's hardware section by name (the MBF form has
no hardware price list of its own; NI2 run 31 costed its 11 hardware lines at 0)."""
import datetime, json, os, re

HERE = os.path.dirname(os.path.abspath(__file__))
STD = os.path.normpath(os.path.join(HERE, '..', 'standards'))
MASTER = os.path.join('price_books', 'master.json')
FX_FILE = 'pricing_fx.json'


def _load(p):
    with open(p, encoding='utf-8') as f: return json.load(f)


def book_for(price_book, work, std=STD):
    """-> (path of the price book to apply or None, what was used: dict for the run summary)"""
    path = (price_book if os.path.isabs(price_book) else os.path.join(std, price_book)) if price_book else None
    if not path and os.path.exists(os.path.join(std, MASTER)): path = os.path.join(std, MASTER)
    fxp = os.path.join(std, FX_FILE)
    fx = _load(fxp) if os.path.exists(fxp) else None
    used = dict(price_book=os.path.relpath(path, std) if path else 'the form\'s own month', fx=None)
    if not fx: return path, used
    book = _load(path) if path else dict(name='exchange rate only', items={}, finishing={}, hardware={})
    month = str(fx.get('month') or '')[:7]
    if not path:                                         # no price list: the form's prices, in a new month with this rate
        book['month'] = book['costing_date'] = f'{month}-01' if re.match(r'^\d{4}-\d{2}$', month) else datetime.date.today().isoformat()
    book['fx'] = float(fx['fx'])
    book['name'] = f"{book.get('name', 'price book')} at {book['fx']:g} IDR/USD ({month or 'no month'})"
    out = os.path.join(work, 'price_book_used.json')
    os.makedirs(work, exist_ok=True)
    with open(out, 'w', encoding='utf-8') as f: json.dump(book, f, indent=1)
    used['fx'] = dict(idr_per_usd=book['fx'], month=month)
    return out, used


def _words(s):
    return [w for w in re.sub(r'[^a-z0-9.]+', ' ', str(s).lower()).split() if w not in ('x', 'pcs', 'pc', 'set', 'pair', 'the', 'of')]


def price_hardware(bom, book_path):
    """Price the hardware lines that have no price from the price book's 'hardware' section ({name: {value IDR, unit, src}}).
    A line matches an entry when every word of the entry's name is in the line's name (the longest such entry wins).
    Returns (priced [(line, entry, price)], still unpriced [line names])."""
    hw = (_load(book_path).get('hardware') or {}) if book_path and os.path.exists(book_path) else {}
    entries = sorted(((k, v, set(_words(k))) for k, v in hw.items() if _words(k) and isinstance((v or {}).get('value'), (int, float))),
                     key=lambda e: -len(e[2]))
    priced, unpriced = [], []
    for h in bom.get('hardware') or []:
        if not isinstance(h, list) or len(h) < 3: continue
        if h[2] not in (None, '', 0): continue
        line = set(_words(h[0]))
        hit = next(((k, v) for k, v, ws in entries if ws <= line), None)
        if hit:
            h[2] = hit[1]['value']
            note = f"price list: {hit[0]} = {hit[1]['value']:g} IDR"
            if len(h) > 3: h[3] = f"{h[3]}; {note}" if h[3] else note
            else: h.append(note)
            priced.append((h[0], hit[0], hit[1]['value']))
        elif h[1]: unpriced.append(h[0])
    return priced, unpriced
