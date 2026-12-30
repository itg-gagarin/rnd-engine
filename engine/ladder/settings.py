"""Engine settings: every threshold the team may tune, in one file.

Where the values live
  standards/engine_settings.json   the team's file (edit this one)
  DEFAULTS below                   the v0.9 values; a key missing from the file falls back to these
  ENGINE_SETTINGS=<path>           environment variable to run with another settings file (e.g. a trial copy)

Construction values (carcass +10, drawer box offsets, klos, prices ...) are NOT here: they stay in
standards/house_rules.json, standards/buyer_*.json and standards/rulebook_v1.json. This file holds the thresholds
that decide WHEN the engine trusts, blocks, flags or matches something.

Check a file before using it:   python -m ladder.tune check [path]
See what a change does:         python -m ladder.regress (compares every stored product with its baseline)"""
import copy, json, os

HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_PATH = os.path.join(HERE, '..', 'standards', 'engine_settings.json')

# (value, minimum, maximum, plain-language meaning). Values = engine v0.9 behaviour, so v1.0 with no file = v0.9.
MODELS = ('claude-opus-5-5', 'claude-sonnet-5-5', 'claude-haiku-5-5')   # the models an agent may use (priced in standards/llm_prices.json)

SPEC = {
    'ladder': {
        'max_passes_per_rung': (4, 1, 10, 'How many times a rung is re-run while rules still find fixes.'),
        'rules_off': ('none', None, None, 'Rules switched off by the owner (S5, 16 Dec 2026): codes separated by commas, e.g. "S07, B9"; "none" = every rule in use. A switched-off rule never changes a number: what it would have changed is listed as a flag.'),
    },
    'checks': {
        'drawer_box_confirm_tol_mm': (5, 0, 50, 'A drawn drawer-box size that differs from "face minus offset" by more than this is flagged.'),
        'top_core_tol_mm': (3, 0, 20, 'Top core rule (2 x 15) only runs when top minus skin is within this of the core thickness.'),
        'carton_tol_mm': (0.5, 0, 20, 'Carton size differences below this are ignored.'),
    },
    'reconcile': {
        'line_tol_mm': (1.0, 0.1, 10, 'A part edge "sits on" a DWG line when it is within this distance.'),
        'min_line_mm': (4.0, 0, 50, 'DWG lines shorter than this are ignored (hatch ticks, arrow heads).'),
        'sample_step_mm': (2.0, 0.5, 20, 'Edges are tested every this many mm.'),
        'cluster_cell_mm': (25.0, 5, 200, 'Unexplained lines are grouped into squares of this size.'),
        'cluster_report_min_mm': (40, 0, 1000, 'A square with less unexplained line length than this is not reported.'),
        'clusters_per_view': (15, 1, 200, 'At most this many clusters are reported per view (longest first).'),
        'part_support_flag_below': (0.30, 0, 1, 'A part whose outline is less than this share on DWG lines is flagged (R1).'),
        'r2_flag_min_mm': (80, 0, 1000, 'Unexplained clusters at least this long become an R2 flag.'),
        'r2_flags_per_view': (6, 1, 100, 'At most this many R2 flags per view.'),
        'cost_vs_net_tol_mm': (25, 0, 500, 'Costing size more than this above or below the drawn size is flagged (R3).'),
        'closure_block_min_mm': (80, 0, 1000, 'Stage-4 gate: an unexplained cluster at least this long BLOCKS costing until resolved.'),
        'closure_hardware_near_mm': (20, 0, 200, 'A cluster this close to a detected fastener counts as explained by hardware.'),
        'resolution_match_mm': (30, 0, 200, 'A written resolution covers a cluster within this distance.'),
        'crop_half_size_mm': (70, 10, 500, 'Half the width of each cluster picture.'),
        'round_part_words': ('bun, bubut, turned, bulat, round', None, None, 'A part whose name has one of these words (comma separated) is round or turned: its support is whether the drawing reaches the four sides of its box, not its outline.'),
        'round_extent_tol_mm': (3.0, 0.1, 20, 'A round part counts a side of its box as drawn when drawn lines inside the box reach within this of it.'),
        'dim_match_tol_mm': (0.6, 0, 5, "A written dimension matches a part's drawn length or width within this."),
        'dim_match_min_mm': (50, 0, 2000, 'Only drawn lengths and widths of at least this are matched to written dimensions (short ones match too many parts).'),
    },
    'register': {
        'on': (True, None, None, 'After the AI draft, shift a view the planner placed a little off so the drafted parts fall on its drawn lines.'),
        'max_shift_mm': (40.0, 0, 200, 'A view moves at most this far.'),
        'min_gain': (0.05, 0, 1, 'A view moves only when the shift explains at least this much more of its lines (0.05 = 5 points).'),
    },
    'snap': {
        'on': (False, None, None, 'Snap an AI draft\'s part edges to the drawing\'s dimensions (measured on two real drawings, 11 Dec 2026: no gain, so off).'),
        'tol_mm': (5.0, 0.5, 20, 'Both edges of a part must be within this of both ends of the same dimension.'),
        'beside_mm': (20.0, 0, 200, 'The dimension\'s measured points must be this close to the part across the view.'),
    },
    'hardware': {
        'slanted_max_mm': (14.0, 1, 100, 'Short slanted lines up to this length are read as thread marks.'),
        'cluster_eps_mm': (5.0, 0.5, 50, 'Thread marks closer than this belong to one fastener.'),
        'min_marks': (10, 1, 100, 'A fastener needs at least this many thread marks.'),
        'bolt_min_mm': (25, 1, 200, 'A threaded item at least this long is a bolt; shorter = small item (screw, dowel).'),
        'band_mm': (15, 1, 100, 'Fasteners at the same height within this band are one row when counting in 3-D.'),
        'gap_mm': (20, 1, 200, 'Gap used when counting fastener rows in 3-D.'),
        'suggest_band_mm': (12, 1, 100, 'Band used for the bolt-count suggestion.'),
    },
    'conventions': {
        'xbox_tol_mm': (1.0, 0.1, 10, 'Tolerance when finding X-boxes (rectangle + both diagonals).'),
        'xbox_min_mm': (6, 1, 100, 'Smallest X-box side.'),
        'section_min_cover': (0.6, 0, 1, 'Stage-4 R6: a hatched section or X-box must be covered this much by one part, else it BLOCKS.'),
        'resolution_match_mm': (6, 0, 100, 'A written section resolution covers a section within this distance.'),
    },
    'habits': {
        'min_products': (2, 1, 20, 'A buyer layout habit is applied only when seen on at least this many of the buyer\'s products.'),
        'min_agreement': (0.75, 0, 1, 'and when seen / (seen + contradicted) is at least this.'),
        'ignore_below_mm': (0.5, 0, 20, 'Habit sizes this close to the current size are not a change.'),
    },
    'score': {
        'T_tol_mm': (0.5, 0, 10, 'Thickness counts as right within this.'),
        'spare_max_mm': (25, 0, 60, 'Comparison: a size that is R&D\'s size minus 0 to this many mm (on both sides) counts as "differs by R&D\'s spare only", not as a reading error.'),
        'size_full_mm': (5, 0, 50, 'W / L count as right (1 point) within this.'),
        'size_half_pct': (0.10, 0, 1, 'W / L get half a point within this share of R&D\'s size.'),
        'qty_half_pct': (0.50, 0, 1, 'Quantity gets half a point within this share.'),
        'match_min': (0.45, 0, 1, 'An engine line and an R&D line are paired only above this similarity.'),
    },
    'measure': {
        'on': (False, None, None, 'Step 4b: move each AI-drafted part onto the lines the drawing draws, and size it from them (D-25). Off: on the live draft it moved right boxes to wrong lines.'),
        'search_mm': (30.0, 1, 200, 'A part face looks for a drawn line at most this far away.'),
        'max_share': (0.4, 0.05, 0.9, 'and less than this share of the part\'s own extent on that axis (a face never jumps across the board).'),
        'accept': (0.6, 0, 1, 'A drawn line must carry at least this share of the face\'s edge before the face moves to it.'),
        'min_gain': (0.25, 0, 1, 'and carry this much more of it than where the agent put the face.'),
        'board_tol_mm': (1.6, 0, 10, 'The agent\'s thickness is kept when within this of the drawn thickness (nominal board drawn with veneer).'),
        'groove_max_T_mm': (8, 0, 30, 'A board at most this thick whose edge lies inside another part is let into a groove: that edge keeps its place.'),
        'edge_trim': (0.25, 0, 0.45, 'A face is judged on its edge without this share at each end (the agent may have the ends wrong too).'),
        'passes': (3, 1, 10, 'Measuring looks again this many times (a moved face changes its neighbours\' edges).'),
        'skin_plus_mm': (10, 0, 50, 'The known spare a costing size may add to a drawn size (0, this, or twice this).'),
    },
    'draft_check': {
        'board_snap_mm': (1.5, 0, 5, 'An AI-drafted sheet board within this of a thickness the price book stocks is costed at that thickness (D-29).'),
        'size_margin_mm': (60, 0, 500, 'An AI-drafted part longer than the product plus this is not costed (asked to R&D).'),
        'max_qty': (200, 1, 10000, 'An AI-drafted quantity above this is not costed (asked to R&D).'),
    },
    'llm': {
        'model': ('claude-opus-5-5', None, None, 'Default Claude model: every agent set to "same" uses it. Opus 5.5 costs about twice Sonnet 5.5 per token (standards/llm_prices.json).'),
        'max_tokens': (4000, 256, 32000, 'Longest answer the reviser may return.'),
        'timeout_s': (120, 10, 900, 'Seconds to wait for Claude before giving up.'),
        'auto_apply': (False, None, None, 'false = Claude\'s answers are saved as proposals for a person to accept. true = applied (still logged).'),
        'effort': ('medium', None, None, 'Claude effort for normal questions: low, medium, high, xhigh or max (D-14 gateway).'),
        'simple_model': ('same', None, None, 'Model for simple flags; "same" = llm.model. Change only after a holdout run shows no drop (slice E6).'),
        'simple_effort': ('low', None, None, 'Effort for simple flags: low, medium, high, xhigh or max.'),
        'max_tokens_per_run': (200000, 1000, 5000000, 'Token cap per run (input + output). Above it the run is blocked and the questions go to a person.'),
        'budget_usd_per_run': (10, 0, 100, 'Cost cap per run in USD (owner, 15 Dec 2026: 10 USD per run); 0 = no cap, then max_tokens_per_run limits the run. No AI call starts above it.'),
        'send_drawing_content': (False, None, None, 'true = notes, embedded pictures and crops of the drawing may be sent to Claude (D-02 amendment; needs the DX lead).'),
        'cache_answers': (True, None, None, 'true = an answer is reused when the same question is asked about the same files and versions (no second call).'),
        'use_fallbacks': (True, None, None, 'true = if Claude declines a request, the API retries it on another model (server-side fallback).'),
        'agents': (True, None, None, 'true = a run with a DWG but no parts file asks the agents (readers, planner, drafter, resolver; D-20) to draft the breakdown. Needs send_drawing_content.'),
        'flow': ('crew', None, None, 'After the draft: "revise" = the owner\'s flow (D-28): redraw and reconcile, then ONE revision by the drafter over every mismatch; "resolve" = one resolver question per mismatch (D-20); "crew" = the multi-agent crew (D-44): code measures the drawing, a tool-using builder and inspector write and fix the breakdown, every size cites its source.'),
        'crew_turns': (20, 2, 80, 'Crew (flow "crew"): most turns one agent (builder or inspector) may take; each turn is one AI call that may run several tools.'),
        'crew_inspect_rounds': (1, 0, 5, 'Crew: inspector rounds after the builder: it works through what code found wrong (drawn lines no part explains, missing pieces, unsourced sizes) and a change is kept only when the check improves; a round whose fixes are all undone ends the loop. 1 since 17 Dec 2026 (owner: resolve, do not only doubt); it was 0 after NS 3 DRAWER, where it added 2 parts the team does not count.'),
        'crew_inspect_turns': (8, 1, 40, 'Crew: tool turns the inspector may take in one round (each turn re-reads the conversation, so turns are what an agent costs; the builder has crew_turns). 8 since 17 Dec 2026: one DR1 costing with a 20-turn inspector cost about 3 USD.'),
        'model_builder': ('same', None, None, 'Builder agent (crew flow, in use): names and assembles the measured pieces; the largest share of the AI cost. "same" = the default model.'),
        'model_inspector': ('same', None, None, 'Inspector agent (crew flow, in use): works what the drawing check finds missing. "same" = the default model.'),
        'revise_rounds': (1, 0, 3, 'Revision passes after the draft (each one AI call; a change is kept only when the drawing check improves).'),
        'revise_max_items': (30, 1, 200, 'At most this many mismatches (longest first) go into one revision.'),
        'checklist_min_support': (0.6, 0, 1, 'A part the revision adds from the checklist (part types the patterns have) is kept only when drawn lines carry this share of its outline.'),
        'revise_pictures': (4, 0, 12, 'Pictures of the largest mismatches sent with the revision.'),
        'draft_mode': ('as_drawn', None, None, "What the AI drafter writes: 'as_drawn' (sizes, pieces and parts exactly as drawn; R&D's rules only in code afterwards) or 'costing' (R&D costing sizes with the rulebook's spares, before 11 Dec 2026)."),
        'reviser_on_drafts': (False, None, None, 'Ask the reviser after costing an AI draft (it only suggests; R&D reviews every costing anyway).'),
        'model_reader': ('same', None, None, 'Reader agents (crew flow, in use): read the notes, material and hardware lists, one per sheet. "same" = the default model.'),
        'model_planner': ('same', None, None, 'Planner agent (crew flow, in use): which group is which view, overall size, key numbers. A Sonnet planner misplaced views in the 10 Dec 2026 trial (D-29). "same" = the default model.'),
        'model_drafter': ('same', None, None, 'Drafter agent (old flows only, not used by the crew flow). "same" = the default model.'),
        'model_revision': ('same', None, None, 'Revision pass (old flow "revise" only, not used by the crew flow). "same" = the default model.'),
        'model_resolver': ('same', None, None, 'Resolver (old flow "resolve" only, not used by the crew flow). "same" = the default model.'),
        'model_pdf_sheet': ('claude-sonnet-5-5', None, None, 'AI check of incomplete PDF sheets (D-77): counts a part in its assembly drawing and proposes name and material. "same" = the default model.'),
        'resolve_rounds': (2, 0, 5, 'Rounds of the resolve loop (D-20 step 5): each drawn item no part explains gets a proposal, kept only when the geometry check improves.'),
    },
    'proof': {
        'on': (True, None, None, 'Prove every size of an AI costing against the drawing (code, no AI; D-62): a dimension on both edges, edges drawn in two views, a line drawn edge to edge, or the part\'s own outline. The share proven is shown as "Proven 1:1".'),
        'snap_on': (True, None, None, 'Before proving, move each assembly copy (its touching boxes together) onto the drawn lines: sizes never change, a box never leaves the product, a move that loses a proven size is undone. Unlike D-25 (off), no single box is resized or moved far.'),
        'snap_reach_mm': (12.0, 0, 40, 'An assembly copy moves at most this far along one axis.'),
        'snap_step_mm': (0.5, 0.1, 5, 'Step of the snapping search.'),
        'snap_fine_mm': (1.5, 0, 5, 'Afterwards each box alone moves at most this far (drawing rounding).'),
        'dim_tol_mm': (1.0, 0.1, 5, 'A dimension\'s end point must be this close to a part\'s edge, and its number this close to the size.'),
        'edge_support': (0.8, 0.5, 1, 'An edge counts as drawn when at least this share of it lies on drawn lines.'),
        'joint_max_mm': (30.0, 0, 80, 'A longer dimension that covers a part\'s length by up to this much at the ends marks it "jointed?" (dovetail, tenon, groove) for the inspector.'),
        'inspector_list': (True, None, None, 'Give the AI inspector the sizes the drawing does not prove (one view only, not proven, jointed?, contradicted) as work items; it may settle them only with evidence, else they stay questions.'),
    },
    'pdf': {
        'on': (True, None, None, 'Cost an R&D working-drawing set from its vector PDF (code, no AI; D-67): each component sheet\'s title block gives the name, quantity and material, its bold numbers the finished sizes.'),
        'size': ('finished', None, None, 'Which size is costed when a sheet gives both: "finished" (the bold size) or "premilling" (the cut size written next to the word Premilling).'),
        'qty_is_total': (True, None, None, 'QTY / UNIT on a component sheet is the quantity for one whole product (on: as on the first R&D set read). Off: it is per assembly set, multiplied by the assembly sheet\'s SET quantity.'),
        'materials': ('MDF=m, MAHONI=M, MAHOGANY=M, MIXWOOD=MX, MIX WOOD=MX, LVL=l, PB=p, PARTICLE BOARD=p, PARTIKEL=p, PLYWOOD=y, PLY SENGON=y, PLY=y, MULTIPLEK=y', None, None, 'Material written on a sheet = the MBF code (M solid, MX mixwood, m MDF, p particle board, l LVL), separated by commas. A material not listed is not costed and becomes a question.'),
        'assembly_words': ('RAKITAN, ASSY, ASSEMBLY, PEMASANGAN, INSTALASI, INSTALLATION', None, None, 'A sheet whose name starts with one of these words (or whose unit is SET) is an assembly or installation sheet, not a part: its parts are on the component sheets (PEMASANGAN = how parts are fitted, e.g. a sink into the stone top).'),
        'check_drawn': (True, None, None, 'Check every bold size against its own dimension line on the sheet: the line\'s length at the sheet\'s scale must give the same number (a number typed over a dimension is flagged).'),
        'drawn_tol_mm': (1.0, 0.1, 10, 'A bold size agrees with its dimension line when they differ by at most this.'),
        'page_pictures': (True, None, None, 'Save a picture of every PDF page with the costing, shown on the Costing page.'),
        'dwg_sheets': (True, None, None, 'Read an R&D working-drawing DWG (AutoCAD Mechanical: one paper-space layout per sheet, D-78) sheet by sheet by code, as the PDF: title block, parts list, bold dimensions, notes. Off: a DWG always goes to the AI drawing flow.'),
        'dwg_size_style': ('bsr', None, None, 'In an R&D DWG, dimensions whose style name contains this are the sizes (the bold style "KD bsr", as the bold numbers of the PDF).'),
        'bought_words': ('SINK, WASTAFEL, TOP STONE, STONE, BATU, MARMER, MARBLE, KACA, GLASS, CERMIN, MIRROR, HANDLE, KNOB, ALUMUNIUM, ALUMINIUM, STAINLESS, BESI, STEEL, KERAMIK, CERAMIC', None, None, 'A component sheet whose name or material contains one of these words is a bought-in item (stone top, sink, glass, metal handle): read in full, listed with the hardware for a price, not costed as wood (Bellawyn, 30 Dec 2026).'),
        'ai_check': (True, None, None, 'When the costing asks for AI: the sheets code could not complete (empty title block, quantity or material missing) go to Claude with their page and assembly pictures; it proposes name, quantity and material with where it saw them, for a person to accept (D-77). Sheets read in full are never sent.'),
        'ai_max_sheets': (20, 0, 200, 'At most this many sheets per costing go to the AI check (cost: roughly 1-3 US cents each on Sonnet; the run\'s USD cap still applies).'),
    },
    'confidence': {
        'high_support': (0.95, 0.5, 1, 'Confidence "high" needs at least this share of the part\'s outline on drawn lines, in each counted view (strict since 17 Dec 2026).'),
        'high_views': (2, 1, 3, 'Confidence "high" needs the outline on drawn lines in at least this many views (2: the third size is confirmed by a second view).'),
    },
    'finishing': {
        'system': ('NC Stn 4-Stp High', None, None, 'Finishing system costed when the drawing names none (rulebook F04v: the most common system, 5 of 6 buyers). An AI costing asks R&D to confirm it.'),
        'visible_code': ('bc', None, None, 'Finishing code of a visible assembly (top, side, drawer, legs) when the AI gives none (rulebook F01).'),
        'inner_code': ('d', None, None, 'Finishing code of an inner frame or back assembly when the AI gives none (rulebook F02 / F03).'),
        'base_code': ('de', None, None, 'Finishing code of a hidden base or dust panel assembly when the AI gives none.'),
    },
    'gate': {
        'max_mean_drop_points': (2, 0, 20, 'Merge gate: the development set\'s mean part and size scores may fall at most this many points.'),
        'max_product_drop_points': (5, 0, 50, 'Merge gate: no single development product may fall more than this many points.'),
        'max_cost_usd_per_run': (0, 0, 100, 'Merge gate: median cost per run in USD; 0 = not set (cost is reported, not gated).'),
    },
}


def defaults():
    return {sec: {k: v[0] for k, v in keys.items()} for sec, keys in SPEC.items()}


def validate(data):
    """Plain-language problems in a settings dict (empty list = fine)."""
    errs = []
    if not isinstance(data, dict): return ['The file must hold one JSON object { ... }.']
    for sec, keys in data.items():
        if sec.startswith('_'): continue
        if sec not in SPEC: errs.append(f'Unknown section "{sec}" (known: {", ".join(SPEC)})'); continue
        if not isinstance(keys, dict): errs.append(f'Section "{sec}" must be an object {{ ... }}'); continue
        for k, v in keys.items():
            if k.startswith('_'): continue
            if k not in SPEC[sec]: errs.append(f'Unknown setting "{sec}.{k}"'); continue
            d, lo, hi, _ = SPEC[sec][k]
            if isinstance(d, bool):
                if not isinstance(v, bool): errs.append(f'"{sec}.{k}" must be true or false (got {v!r})')
            elif isinstance(d, str):
                if not isinstance(v, str) or not v.strip(): errs.append(f'"{sec}.{k}" must be text (got {v!r})')
                elif (sec, k) == ('llm', 'draft_mode') and v not in ('as_drawn', 'costing'): errs.append('"llm.draft_mode" must be as_drawn or costing')
                elif sec == 'llm' and (k == 'model' or k.startswith('model_')) and v not in MODELS + (() if k == 'model' else ('same',)):
                    errs.append(f'"llm.{k}" must be one of {", ".join(MODELS + (() if k == "model" else ("same",)))}')
                elif (sec, k) == ('llm', 'flow') and v not in ('revise', 'resolve', 'crew'): errs.append('"llm.flow" must be revise, resolve or crew')
                elif (sec, k) == ('pdf', 'size') and v not in ('finished', 'premilling'): errs.append('"pdf.size" must be finished or premilling')
            elif not isinstance(v, (int, float)) or isinstance(v, bool):
                errs.append(f'"{sec}.{k}" must be a number (got {v!r})')
            elif (lo is not None and v < lo) or (hi is not None and v > hi):
                errs.append(f'"{sec}.{k}" = {v} is outside the safe range {lo} to {hi}')
    return errs


def load(path=None):
    """Defaults overlaid with the settings file. Raises ValueError with every problem if the file is invalid."""
    path = path or os.environ.get('ENGINE_SETTINGS') or DEFAULT_PATH
    s = defaults()
    if path and os.path.exists(path):
        with open(path, encoding='utf-8') as f:
            try:
                data = json.load(f)
            except json.JSONDecodeError as e:
                raise ValueError(f'{path}: not valid JSON at line {e.lineno}, column {e.colno}: {e.msg}')
        errs = validate(data)
        if errs: raise ValueError(f'{path}:\n  - ' + '\n  - '.join(errs))
        for sec, keys in data.items():
            if sec.startswith('_'): continue
            s[sec].update({k: v for k, v in keys.items() if not k.startswith('_')})
    s['_path'] = os.path.abspath(path) if path and os.path.exists(path) else None
    return s


S = load()


def use(path):
    """Switch the whole engine to another settings file (used by run_product and regress)."""
    global S
    S = load(path)
    return S


def get(section, key, override=None):
    """The setting, unless the caller passed an explicit value."""
    return S[section][key] if override is None else override


def snapshot():
    return copy.deepcopy(S)
