# How to run the engine

## 1. Set up once (about 20 minutes)
The engine runs on Ubuntu, or on Windows through WSL2 (Windows Subsystem for Linux), because it needs LibreDWG and LibreOffice (decision D-01).

On Windows:
1. Open PowerShell as administrator and run `wsl --install -d Ubuntu`. Restart, then open "Ubuntu" from the Start menu and create a user.
2. In Ubuntu, get the repository: `git clone <your private repository URL>` and `cd integra-costing-engine/engine`.
3. Run `bash setup_ubuntu.sh`. It installs LibreOffice Calc, builds LibreDWG 0.13.3 into `~/libredwg`, and installs the Python packages into `engine/.venv`.
4. Go back to the repository root, `cp .env.example .env`, and open `.env` in an editor (`nano .env`). Fill in:
   - `LIBREDWG_HOME=/home/<your user>/libredwg`
   - the Claude API key: from `engine/`, run `python -m ladder.setkey` and paste the key when asked. Nothing shows while you type; it is written into `.env` (readable by you only, ignored by git) and checked with one short call. Never put the key in chat or a commit; see `CLAUDE_API.md`.
5. Every new terminal: `cd integra-costing-engine/engine && source .venv/bin/activate`.
6. Check: `python -m ladder.tune check-all` (all OK) and `python -m ladder.llm ping` (`"ok": true`).
7. Optional: `python -m unittest discover -s tests` (all OK) checks the key command and the reviser's safety rules without calling Claude.

Windows files are under `/mnt/c/Users/<you>/...` inside Ubuntu.

## 2. Try the synthetic example (2 minutes)
```
python -m ladder.run_product products/_example_synthetic/product.json
```
It converts a synthetic DWG, runs every stage, builds the MBF, and scores it against a fake R&D sheet. Open `products/_example_synthetic/out/run_summary.md`. It proves the setup works; it says nothing about accuracy.

## 3. Run a real product
1. Make a folder `products/<short name>/` (e.g. `products/ch1_06261`) and put the buyer DWG in `products/<short name>/dwg/`.
2. Create the parts file and views file with a reader. Today that is a Claude Code session following `READER_GUIDE.md`.
3. Write `products/<short name>/product.json`; copy `products/dr1_06261/product.json` and change the names. Fields:

| Field | Required | Meaning |
|---|---|---|
| `name` | yes | product name for the reports |
| `dwg` | yes | the drawing, e.g. `dwg/CH1-06261 - CHEST.dwg` |
| `bom` | yes | the parts file |
| `views` | for stages 3-4 | the views file |
| `resolutions`, `conv_resolutions` | no | written reasons for unexplained clusters / sections |
| `plan_views` | no | views shown in the sections picture |
| `buyer_table` | no | e.g. `buyer_BJS.json`; without it Tier 2 rules only flag |
| `price_book` | no | e.g. `price_books/april_2025_bjs.json`; without it the form's month |
| `packing_rows`, `carton_rate` | no | packing set for this product, if it differs from the buyer table |
| `bolt_line_keyword` | no | hardware line raised to the drawn bolt count, e.g. `jcbc` |
| `rulebook` | no | pin a rulebook version for a test; default is the newest |
| `prediction` | for a test | `{"identified": 85, "mat": 90, "size": 70, "part": 75, "price_pct": 10}`, written BEFORE you open R&D's sheet |
| `rnd` | after the costing | `{"file": "rnd/<R&D workbook>.xlsx", "sheet": "<sheet name>"}` |
| `in_sample` | yes for reruns | `true` once you have seen this product's R&D sheet |

4. Run it: `python -m ladder.run_product products/<short name>/product.json`

## 4. When a run stops
The last line and `out/run_summary.md` say why.
- **Rung 0 - note not acknowledged:** a note, list or picture was not read. Read it in `out/work/inventory.json` (pictures in `out/work/img/`) and add it to `notes_ack` in the parts file with what you did with it.
- **Stage 4 - unexplained items:** open `out/stage4_clusters.png` and `out/hatch_sections.png`. For each item, either add the missing part to the parts file, or add a written reason to `resolutions.json` / `conv_resolutions.json`, e.g. `{"view": "front", "at": {"X": 259, "Z": 99}, "kind": "detail", "note": "drawer slide profile"}`. Never resolve a real missing part with a note.
- **DWG conversion failed:** check `LIBREDWG_HOME` in `.env`; open the DWG in CAD and save it as an older version (AutoCAD 2013) if LibreDWG cannot read it.

## 5. What you get (`out/`)
`run_summary.md`, `MBF_costing.xlsx` (with the "DWG net (as drawn)" sheet), `redraw_vs_dwg.png` and `redraw.dxf` (the parts over the drawing), `stage4_clusters.png`, `hatch_sections.png`, `ladder_report.xlsx` (every pass and change), `changes.json`, `bom_final.json`.

## 6. Ask Claude about the open flags
`python -m ladder.run_product products/<name>/product.json --llm`. Claude's answers go to `out/llm_proposals.json`: accepted proposals, rejected ones with the reason, and questions for R&D. Nothing is applied unless `llm.auto_apply` is true. See `CLAUDE_API.md`.

## 7. After R&D's costing arrives (blind test)
1. Make sure `prediction` is already in `product.json` and committed, so its date shows it came first.
2. Put the R&D workbook in `products/<name>/rnd/` (save it without its password first), add `rnd` to `product.json`, and rerun. `score.json` and the summary show the scores and the price difference.
3. `python -m ladder.learn causes products/<name>/out`, open `causes.csv` in Excel, and fill the cause of every line below 100%. For "R&D convention", write the rule R&D seems to follow.
4. `python -m ladder.learn collect products/<name>/out`, then set `"in_sample": true` in `product.json`.
5. Add the result to the blind test log in `docs/TEST.md`.
6. The engine owner reviews `python -m ladder.learn suggest`.

## 8. Before and after changing anything
`python -m ladder.tune check-all` and `python -m ladder.regress`; see `TUNING.md`.

## 9. Target engine commands (D-14)
- `python -m ladder.run_product products/<name>/product.json --llm` asks Claude through the gateway (needs the key; drawing content only with `llm.send_drawing_content`). Command-line answers are cached in `engine/.llm_cache/` (not committed); each call is listed in `out/llm_calls.json`.
- A product folder may give `"key_numbers": "key_numbers.json"` instead of `"bom"`: the parts are generated from `standards/templates/<product_type>.json` (see `engine/ladder/generate.py` for the format).
- Holdout gate (needs `DATABASE_URL` of the platform): `python -m ladder.holdout run --set development`, `python -m ladder.holdout run --set sealed --milestone "why now"`, `python -m ladder.holdout compare --variant llm.effort=low`, `python -m ladder.holdout list`.

## Routing knowledge base (Work centers tab, D-80)

Build it from the SAP routing exports (ST_UDROUTE, ';' separated; the files themselves stay off the repository and the platform):

```bash
cd engine && python -m ladder.routing_kb build routing_kb.json /path/to/2024 /path/to/2025
```

It prints the accuracy measured with each product left out, and writes routing_kb.json (about 0.6 MB). Upload it on the Standards page as
"Routing knowledge base"; the next costing of each product shows its Work centers tab. Rebuild and upload again when new routings are exported.
Do not commit routing_kb.json (it is gitignored): it is the factory's process data.
