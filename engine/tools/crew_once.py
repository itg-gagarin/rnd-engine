"""One live run of the crew (D-44) on a drawing already stored on the platform (owner, 11 Dec 2026: "run it once").

The drawing is fetched from the platform database by its sha256 (it is never committed); the run uses the branch's engine
with llm.flow = "crew", R&D sizing off (sizes as drawn), and a hard spend cap. The log shows only steps, counts and spend;
the parts file goes into the workflow artifact (kept 1 day) to be scored against the team's hand check.

  python tools/crew_once.py --sha <sha256> --out <folder> [--budget 6]
  python tools/crew_once.py --dwg <file> --out <folder> --offline   (local rehearsal: no database, Claude off)"""
import argparse, json, os, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)


def fetch(sha):
    import psycopg
    from ladder.platform_worker import fetch_file
    with psycopg.connect(os.environ['DATABASE_URL']) as conn:
        r = conn.execute("""SELECT f.id, p.buyer_table, p.price_book, p.buyer FROM product_file f JOIN product p ON p.id = f.product_id
                            WHERE f.sha256 = %s AND f.kind = 'dwg' AND f.status = 'ready' AND f.deleted_at IS NULL ORDER BY f.id DESC LIMIT 1""", (sha,)).fetchone()
        if not r: raise SystemExit('the drawing with that checksum is not stored on the platform')
        name, data = fetch_file(conn, r[0])
        return data, dict(buyer_table=r[1], price_book=r[2], buyer=r[3])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--sha'); ap.add_argument('--dwg'); ap.add_argument('--out', required=True)
    ap.add_argument('--budget', type=float, default=6.0); ap.add_argument('--offline', action='store_true')
    a = ap.parse_args()
    from ladder import settings as ST, run_product as RP
    from ladder.gateway import FileStore, Gateway
    os.makedirs(a.out, exist_ok=True)
    if a.sha:
        data, prod = fetch(a.sha)
    else:
        data, prod = open(a.dwg, 'rb').read(), dict(buyer_table=None, price_book=None, buyer=None)
    dwg = os.path.join(a.out, 'drawing.dwg'); open(dwg, 'wb').write(data)
    job = dict(name='NS 3 DRAWER (crew, one live run)', dwg='drawing.dwg', out='out', rnd_sizing=False, buyer=prod['buyer'],
               **{k: prod[k] for k in ('buyer_table', 'price_book') if prod[k]})
    jp = os.path.join(a.out, 'product.json'); json.dump(job, open(jp, 'w'), indent=1)
    s = json.load(open(ST.DEFAULT_PATH, encoding='utf-8'))
    s.setdefault('llm', {}).update(flow='crew', agents=True, send_drawing_content=True, cache_answers=False,
                                   budget_usd_per_run=a.budget, max_tokens_per_run=3000000)
    sp = os.path.join(a.out, 'settings.json'); json.dump(s, open(sp, 'w'), indent=1)
    gw = Gateway(store=FileStore(os.path.join(a.out, 'answers.json'), os.path.join(a.out, 'llm_calls.json')), mode='off' if a.offline else 'live')
    S = RP.run(jp, settings=sp, use_llm=True, gateway=gw)
    u = gw.summary()
    print('blocked:', S.get('blocked'))
    for k, v in (S.get('stages') or {}).items():
        if k.startswith(('1 ', '2 ', '3', '4', '5')): print(f'  {k}: {json.dumps(v, default=str)[:300]}')
    print(f"AI: {u['calls']} calls, {u['tokens']:,} tokens, {u['cost_usd']} USD")
    for k, v in u['by_stage'].items(): print(f"   {k:34s} {v['calls']:3d} calls {v['tokens']:>9,} tokens {v['cost_usd']:.4f} USD")
    print('timing (s):', json.dumps(S.get('timing'), default=str))
    for name in ('parts_draft.json', 'parts_resolved.json'):          # the breakdown, one line per part, to score against the team's check
        f = os.path.join(a.out, 'out', name)
        if not os.path.exists(f): continue
        print(f'=== {name}')
        for p in json.load(open(f)).get('parts', []):
            print('PART ' + json.dumps({k: p.get(k) for k in ('id', 'asm', 'name', 'role', 'T', 'W', 'L', 'qty', 'mat', 'src', 'pieces', 'geo')}, separators=(',', ':'), default=str))
    f = os.path.join(a.out, 'out', 'inspector_log.json')
    if os.path.exists(f): print('INSPECTOR ' + json.dumps(json.load(open(f)).get('rounds'), default=str)[:3000])


if __name__ == '__main__':
    main()
