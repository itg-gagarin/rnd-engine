// GENERATED from engine/ladder/settings.py by engine/tools/platform/export_settings_schema.py - do not edit by hand.
const schema = {
  "ladder": {
    "max_passes_per_rung": {
      "type": "number",
      "default": 4,
      "min": 1,
      "max": 10,
      "meaning": "How many times a rung is re-run while rules still find fixes."
    },
    "rules_off": {
      "type": "text",
      "default": "none",
      "min": null,
      "max": null,
      "meaning": "Rules switched off by the owner (S5, 16 Dec 2026): codes separated by commas, e.g. \"S07, B9\"; \"none\" = every rule in use. A switched-off rule never changes a number: what it would have changed is listed as a flag."
    }
  },
  "checks": {
    "drawer_box_confirm_tol_mm": {
      "type": "number",
      "default": 5,
      "min": 0,
      "max": 50,
      "meaning": "A drawn drawer-box size that differs from \"face minus offset\" by more than this is flagged."
    },
    "top_core_tol_mm": {
      "type": "number",
      "default": 3,
      "min": 0,
      "max": 20,
      "meaning": "Top core rule (2 x 15) only runs when top minus skin is within this of the core thickness."
    },
    "carton_tol_mm": {
      "type": "number",
      "default": 0.5,
      "min": 0,
      "max": 20,
      "meaning": "Carton size differences below this are ignored."
    }
  },
  "reconcile": {
    "line_tol_mm": {
      "type": "number",
      "default": 1.0,
      "min": 0.1,
      "max": 10,
      "meaning": "A part edge \"sits on\" a DWG line when it is within this distance."
    },
    "min_line_mm": {
      "type": "number",
      "default": 4.0,
      "min": 0,
      "max": 50,
      "meaning": "DWG lines shorter than this are ignored (hatch ticks, arrow heads)."
    },
    "sample_step_mm": {
      "type": "number",
      "default": 2.0,
      "min": 0.5,
      "max": 20,
      "meaning": "Edges are tested every this many mm."
    },
    "cluster_cell_mm": {
      "type": "number",
      "default": 25.0,
      "min": 5,
      "max": 200,
      "meaning": "Unexplained lines are grouped into squares of this size."
    },
    "cluster_report_min_mm": {
      "type": "number",
      "default": 40,
      "min": 0,
      "max": 1000,
      "meaning": "A square with less unexplained line length than this is not reported."
    },
    "clusters_per_view": {
      "type": "number",
      "default": 15,
      "min": 1,
      "max": 200,
      "meaning": "At most this many clusters are reported per view (longest first)."
    },
    "part_support_flag_below": {
      "type": "number",
      "default": 0.3,
      "min": 0,
      "max": 1,
      "meaning": "A part whose outline is less than this share on DWG lines is flagged (R1)."
    },
    "r2_flag_min_mm": {
      "type": "number",
      "default": 80,
      "min": 0,
      "max": 1000,
      "meaning": "Unexplained clusters at least this long become an R2 flag."
    },
    "r2_flags_per_view": {
      "type": "number",
      "default": 6,
      "min": 1,
      "max": 100,
      "meaning": "At most this many R2 flags per view."
    },
    "cost_vs_net_tol_mm": {
      "type": "number",
      "default": 25,
      "min": 0,
      "max": 500,
      "meaning": "Costing size more than this above or below the drawn size is flagged (R3)."
    },
    "closure_block_min_mm": {
      "type": "number",
      "default": 80,
      "min": 0,
      "max": 1000,
      "meaning": "Stage-4 gate: an unexplained cluster at least this long BLOCKS costing until resolved."
    },
    "closure_hardware_near_mm": {
      "type": "number",
      "default": 20,
      "min": 0,
      "max": 200,
      "meaning": "A cluster this close to a detected fastener counts as explained by hardware."
    },
    "resolution_match_mm": {
      "type": "number",
      "default": 30,
      "min": 0,
      "max": 200,
      "meaning": "A written resolution covers a cluster within this distance."
    },
    "crop_half_size_mm": {
      "type": "number",
      "default": 70,
      "min": 10,
      "max": 500,
      "meaning": "Half the width of each cluster picture."
    },
    "round_part_words": {
      "type": "text",
      "default": "bun, bubut, turned, bulat, round",
      "min": null,
      "max": null,
      "meaning": "A part whose name has one of these words (comma separated) is round or turned: its support is whether the drawing reaches the four sides of its box, not its outline."
    },
    "round_extent_tol_mm": {
      "type": "number",
      "default": 3.0,
      "min": 0.1,
      "max": 20,
      "meaning": "A round part counts a side of its box as drawn when drawn lines inside the box reach within this of it."
    },
    "dim_match_tol_mm": {
      "type": "number",
      "default": 0.6,
      "min": 0,
      "max": 5,
      "meaning": "A written dimension matches a part's drawn length or width within this."
    },
    "dim_match_min_mm": {
      "type": "number",
      "default": 50,
      "min": 0,
      "max": 2000,
      "meaning": "Only drawn lengths and widths of at least this are matched to written dimensions (short ones match too many parts)."
    }
  },
  "register": {
    "on": {
      "type": "boolean",
      "default": true,
      "min": null,
      "max": null,
      "meaning": "After the AI draft, shift a view the planner placed a little off so the drafted parts fall on its drawn lines."
    },
    "max_shift_mm": {
      "type": "number",
      "default": 40.0,
      "min": 0,
      "max": 200,
      "meaning": "A view moves at most this far."
    },
    "min_gain": {
      "type": "number",
      "default": 0.05,
      "min": 0,
      "max": 1,
      "meaning": "A view moves only when the shift explains at least this much more of its lines (0.05 = 5 points)."
    }
  },
  "snap": {
    "on": {
      "type": "boolean",
      "default": false,
      "min": null,
      "max": null,
      "meaning": "Snap an AI draft's part edges to the drawing's dimensions (measured on two real drawings, 11 Dec 2026: no gain, so off)."
    },
    "tol_mm": {
      "type": "number",
      "default": 5.0,
      "min": 0.5,
      "max": 20,
      "meaning": "Both edges of a part must be within this of both ends of the same dimension."
    },
    "beside_mm": {
      "type": "number",
      "default": 20.0,
      "min": 0,
      "max": 200,
      "meaning": "The dimension's measured points must be this close to the part across the view."
    }
  },
  "hardware": {
    "slanted_max_mm": {
      "type": "number",
      "default": 14.0,
      "min": 1,
      "max": 100,
      "meaning": "Short slanted lines up to this length are read as thread marks."
    },
    "cluster_eps_mm": {
      "type": "number",
      "default": 5.0,
      "min": 0.5,
      "max": 50,
      "meaning": "Thread marks closer than this belong to one fastener."
    },
    "min_marks": {
      "type": "number",
      "default": 10,
      "min": 1,
      "max": 100,
      "meaning": "A fastener needs at least this many thread marks."
    },
    "bolt_min_mm": {
      "type": "number",
      "default": 25,
      "min": 1,
      "max": 200,
      "meaning": "A threaded item at least this long is a bolt; shorter = small item (screw, dowel)."
    },
    "band_mm": {
      "type": "number",
      "default": 15,
      "min": 1,
      "max": 100,
      "meaning": "Fasteners at the same height within this band are one row when counting in 3-D."
    },
    "gap_mm": {
      "type": "number",
      "default": 20,
      "min": 1,
      "max": 200,
      "meaning": "Gap used when counting fastener rows in 3-D."
    },
    "suggest_band_mm": {
      "type": "number",
      "default": 12,
      "min": 1,
      "max": 100,
      "meaning": "Band used for the bolt-count suggestion."
    }
  },
  "conventions": {
    "xbox_tol_mm": {
      "type": "number",
      "default": 1.0,
      "min": 0.1,
      "max": 10,
      "meaning": "Tolerance when finding X-boxes (rectangle + both diagonals)."
    },
    "xbox_min_mm": {
      "type": "number",
      "default": 6,
      "min": 1,
      "max": 100,
      "meaning": "Smallest X-box side."
    },
    "section_min_cover": {
      "type": "number",
      "default": 0.6,
      "min": 0,
      "max": 1,
      "meaning": "Stage-4 R6: a hatched section or X-box must be covered this much by one part, else it BLOCKS."
    },
    "resolution_match_mm": {
      "type": "number",
      "default": 6,
      "min": 0,
      "max": 100,
      "meaning": "A written section resolution covers a section within this distance."
    }
  },
  "habits": {
    "min_products": {
      "type": "number",
      "default": 2,
      "min": 1,
      "max": 20,
      "meaning": "A buyer layout habit is applied only when seen on at least this many of the buyer's products."
    },
    "min_agreement": {
      "type": "number",
      "default": 0.75,
      "min": 0,
      "max": 1,
      "meaning": "and when seen / (seen + contradicted) is at least this."
    },
    "ignore_below_mm": {
      "type": "number",
      "default": 0.5,
      "min": 0,
      "max": 20,
      "meaning": "Habit sizes this close to the current size are not a change."
    }
  },
  "score": {
    "T_tol_mm": {
      "type": "number",
      "default": 0.5,
      "min": 0,
      "max": 10,
      "meaning": "Thickness counts as right within this."
    },
    "spare_max_mm": {
      "type": "number",
      "default": 25,
      "min": 0,
      "max": 60,
      "meaning": "Comparison: a size that is R&D's size minus 0 to this many mm (on both sides) counts as \"differs by R&D's spare only\", not as a reading error."
    },
    "size_full_mm": {
      "type": "number",
      "default": 5,
      "min": 0,
      "max": 50,
      "meaning": "W / L count as right (1 point) within this."
    },
    "size_half_pct": {
      "type": "number",
      "default": 0.1,
      "min": 0,
      "max": 1,
      "meaning": "W / L get half a point within this share of R&D's size."
    },
    "qty_half_pct": {
      "type": "number",
      "default": 0.5,
      "min": 0,
      "max": 1,
      "meaning": "Quantity gets half a point within this share."
    },
    "match_min": {
      "type": "number",
      "default": 0.45,
      "min": 0,
      "max": 1,
      "meaning": "An engine line and an R&D line are paired only above this similarity."
    }
  },
  "measure": {
    "on": {
      "type": "boolean",
      "default": false,
      "min": null,
      "max": null,
      "meaning": "Step 4b: move each AI-drafted part onto the lines the drawing draws, and size it from them (D-25). Off: on the live draft it moved right boxes to wrong lines."
    },
    "search_mm": {
      "type": "number",
      "default": 30.0,
      "min": 1,
      "max": 200,
      "meaning": "A part face looks for a drawn line at most this far away."
    },
    "max_share": {
      "type": "number",
      "default": 0.4,
      "min": 0.05,
      "max": 0.9,
      "meaning": "and less than this share of the part's own extent on that axis (a face never jumps across the board)."
    },
    "accept": {
      "type": "number",
      "default": 0.6,
      "min": 0,
      "max": 1,
      "meaning": "A drawn line must carry at least this share of the face's edge before the face moves to it."
    },
    "min_gain": {
      "type": "number",
      "default": 0.25,
      "min": 0,
      "max": 1,
      "meaning": "and carry this much more of it than where the agent put the face."
    },
    "board_tol_mm": {
      "type": "number",
      "default": 1.6,
      "min": 0,
      "max": 10,
      "meaning": "The agent's thickness is kept when within this of the drawn thickness (nominal board drawn with veneer)."
    },
    "groove_max_T_mm": {
      "type": "number",
      "default": 8,
      "min": 0,
      "max": 30,
      "meaning": "A board at most this thick whose edge lies inside another part is let into a groove: that edge keeps its place."
    },
    "edge_trim": {
      "type": "number",
      "default": 0.25,
      "min": 0,
      "max": 0.45,
      "meaning": "A face is judged on its edge without this share at each end (the agent may have the ends wrong too)."
    },
    "passes": {
      "type": "number",
      "default": 3,
      "min": 1,
      "max": 10,
      "meaning": "Measuring looks again this many times (a moved face changes its neighbours' edges)."
    },
    "skin_plus_mm": {
      "type": "number",
      "default": 10,
      "min": 0,
      "max": 50,
      "meaning": "The known spare a costing size may add to a drawn size (0, this, or twice this)."
    }
  },
  "draft_check": {
    "board_snap_mm": {
      "type": "number",
      "default": 1.5,
      "min": 0,
      "max": 5,
      "meaning": "An AI-drafted sheet board within this of a thickness the price book stocks is costed at that thickness (D-29)."
    },
    "size_margin_mm": {
      "type": "number",
      "default": 60,
      "min": 0,
      "max": 500,
      "meaning": "An AI-drafted part longer than the product plus this is not costed (asked to R&D)."
    },
    "max_qty": {
      "type": "number",
      "default": 200,
      "min": 1,
      "max": 10000,
      "meaning": "An AI-drafted quantity above this is not costed (asked to R&D)."
    }
  },
  "llm": {
    "model": {
      "type": "text",
      "default": "claude-opus-5-5",
      "min": null,
      "max": null,
      "meaning": "Default Claude model: every agent set to \"same\" uses it. Opus 5.5 costs about twice Sonnet 5.5 per token (standards/llm_prices.json)."
    },
    "max_tokens": {
      "type": "number",
      "default": 4000,
      "min": 256,
      "max": 32000,
      "meaning": "Longest answer the reviser may return."
    },
    "timeout_s": {
      "type": "number",
      "default": 120,
      "min": 10,
      "max": 900,
      "meaning": "Seconds to wait for Claude before giving up."
    },
    "auto_apply": {
      "type": "boolean",
      "default": false,
      "min": null,
      "max": null,
      "meaning": "false = Claude's answers are saved as proposals for a person to accept. true = applied (still logged)."
    },
    "effort": {
      "type": "text",
      "default": "medium",
      "min": null,
      "max": null,
      "meaning": "Claude effort for normal questions: low, medium, high, xhigh or max (D-14 gateway)."
    },
    "simple_model": {
      "type": "text",
      "default": "same",
      "min": null,
      "max": null,
      "meaning": "Model for simple flags; \"same\" = llm.model. Change only after a holdout run shows no drop (slice E6)."
    },
    "simple_effort": {
      "type": "text",
      "default": "low",
      "min": null,
      "max": null,
      "meaning": "Effort for simple flags: low, medium, high, xhigh or max."
    },
    "max_tokens_per_run": {
      "type": "number",
      "default": 200000,
      "min": 1000,
      "max": 5000000,
      "meaning": "Token cap per run (input + output). Above it the run is blocked and the questions go to a person."
    },
    "budget_usd_per_run": {
      "type": "number",
      "default": 10,
      "min": 0,
      "max": 100,
      "meaning": "Cost cap per run in USD (owner, 15 Dec 2026: 10 USD per run); 0 = no cap, then max_tokens_per_run limits the run. No AI call starts above it."
    },
    "send_drawing_content": {
      "type": "boolean",
      "default": false,
      "min": null,
      "max": null,
      "meaning": "true = notes, embedded pictures and crops of the drawing may be sent to Claude (D-02 amendment; needs the DX lead)."
    },
    "cache_answers": {
      "type": "boolean",
      "default": true,
      "min": null,
      "max": null,
      "meaning": "true = an answer is reused when the same question is asked about the same files and versions (no second call)."
    },
    "use_fallbacks": {
      "type": "boolean",
      "default": true,
      "min": null,
      "max": null,
      "meaning": "true = if Claude declines a request, the API retries it on another model (server-side fallback)."
    },
    "agents": {
      "type": "boolean",
      "default": true,
      "min": null,
      "max": null,
      "meaning": "true = a run with a DWG but no parts file asks the agents (readers, planner, drafter, resolver; D-20) to draft the breakdown. Needs send_drawing_content."
    },
    "flow": {
      "type": "text",
      "default": "crew",
      "min": null,
      "max": null,
      "meaning": "After the draft: \"revise\" = the owner's flow (D-28): redraw and reconcile, then ONE revision by the drafter over every mismatch; \"resolve\" = one resolver question per mismatch (D-20); \"crew\" = the multi-agent crew (D-44): code measures the drawing, a tool-using builder and inspector write and fix the breakdown, every size cites its source."
    },
    "crew_turns": {
      "type": "number",
      "default": 20,
      "min": 2,
      "max": 80,
      "meaning": "Crew (flow \"crew\"): most turns one agent (builder or inspector) may take; each turn is one AI call that may run several tools."
    },
    "crew_inspect_rounds": {
      "type": "number",
      "default": 1,
      "min": 0,
      "max": 5,
      "meaning": "Crew: inspector rounds after the builder: it works through what code found wrong (drawn lines no part explains, missing pieces, unsourced sizes) and a change is kept only when the check improves; a round whose fixes are all undone ends the loop. 1 since 17 Dec 2026 (owner: resolve, do not only doubt); it was 0 after NS 3 DRAWER, where it added 2 parts the team does not count."
    },
    "crew_inspect_turns": {
      "type": "number",
      "default": 8,
      "min": 1,
      "max": 40,
      "meaning": "Crew: tool turns the inspector may take in one round (each turn re-reads the conversation, so turns are what an agent costs; the builder has crew_turns). 8 since 17 Dec 2026: one DR1 costing with a 20-turn inspector cost about 3 USD."
    },
    "model_builder": {
      "type": "text",
      "default": "same",
      "min": null,
      "max": null,
      "meaning": "Builder agent (crew flow, in use): names and assembles the measured pieces; the largest share of the AI cost. \"same\" = the default model."
    },
    "model_inspector": {
      "type": "text",
      "default": "same",
      "min": null,
      "max": null,
      "meaning": "Inspector agent (crew flow, in use): works what the drawing check finds missing. \"same\" = the default model."
    },
    "revise_rounds": {
      "type": "number",
      "default": 1,
      "min": 0,
      "max": 3,
      "meaning": "Revision passes after the draft (each one AI call; a change is kept only when the drawing check improves)."
    },
    "revise_max_items": {
      "type": "number",
      "default": 30,
      "min": 1,
      "max": 200,
      "meaning": "At most this many mismatches (longest first) go into one revision."
    },
    "checklist_min_support": {
      "type": "number",
      "default": 0.6,
      "min": 0,
      "max": 1,
      "meaning": "A part the revision adds from the checklist (part types the patterns have) is kept only when drawn lines carry this share of its outline."
    },
    "revise_pictures": {
      "type": "number",
      "default": 4,
      "min": 0,
      "max": 12,
      "meaning": "Pictures of the largest mismatches sent with the revision."
    },
    "draft_mode": {
      "type": "text",
      "default": "as_drawn",
      "min": null,
      "max": null,
      "meaning": "What the AI drafter writes: 'as_drawn' (sizes, pieces and parts exactly as drawn; R&D's rules only in code afterwards) or 'costing' (R&D costing sizes with the rulebook's spares, before 11 Dec 2026)."
    },
    "reviser_on_drafts": {
      "type": "boolean",
      "default": false,
      "min": null,
      "max": null,
      "meaning": "Ask the reviser after costing an AI draft (it only suggests; R&D reviews every costing anyway)."
    },
    "model_reader": {
      "type": "text",
      "default": "same",
      "min": null,
      "max": null,
      "meaning": "Reader agents (crew flow, in use): read the notes, material and hardware lists, one per sheet. \"same\" = the default model."
    },
    "model_planner": {
      "type": "text",
      "default": "same",
      "min": null,
      "max": null,
      "meaning": "Planner agent (crew flow, in use): which group is which view, overall size, key numbers. A Sonnet planner misplaced views in the 10 Dec 2026 trial (D-29). \"same\" = the default model."
    },
    "model_drafter": {
      "type": "text",
      "default": "same",
      "min": null,
      "max": null,
      "meaning": "Drafter agent (old flows only, not used by the crew flow). \"same\" = the default model."
    },
    "model_revision": {
      "type": "text",
      "default": "same",
      "min": null,
      "max": null,
      "meaning": "Revision pass (old flow \"revise\" only, not used by the crew flow). \"same\" = the default model."
    },
    "model_resolver": {
      "type": "text",
      "default": "same",
      "min": null,
      "max": null,
      "meaning": "Resolver (old flow \"resolve\" only, not used by the crew flow). \"same\" = the default model."
    },
    "model_pdf_sheet": {
      "type": "text",
      "default": "claude-sonnet-5-5",
      "min": null,
      "max": null,
      "meaning": "AI check of incomplete PDF sheets (D-77): counts a part in its assembly drawing and proposes name and material. \"same\" = the default model."
    },
    "resolve_rounds": {
      "type": "number",
      "default": 2,
      "min": 0,
      "max": 5,
      "meaning": "Rounds of the resolve loop (D-20 step 5): each drawn item no part explains gets a proposal, kept only when the geometry check improves."
    }
  },
  "proof": {
    "on": {
      "type": "boolean",
      "default": true,
      "min": null,
      "max": null,
      "meaning": "Prove every size of an AI costing against the drawing (code, no AI; D-62): a dimension on both edges, edges drawn in two views, a line drawn edge to edge, or the part's own outline. The share proven is shown as \"Proven 1:1\"."
    },
    "snap_on": {
      "type": "boolean",
      "default": true,
      "min": null,
      "max": null,
      "meaning": "Before proving, move each assembly copy (its touching boxes together) onto the drawn lines: sizes never change, a box never leaves the product, a move that loses a proven size is undone. Unlike D-25 (off), no single box is resized or moved far."
    },
    "snap_reach_mm": {
      "type": "number",
      "default": 12.0,
      "min": 0,
      "max": 40,
      "meaning": "An assembly copy moves at most this far along one axis."
    },
    "snap_step_mm": {
      "type": "number",
      "default": 0.5,
      "min": 0.1,
      "max": 5,
      "meaning": "Step of the snapping search."
    },
    "snap_fine_mm": {
      "type": "number",
      "default": 1.5,
      "min": 0,
      "max": 5,
      "meaning": "Afterwards each box alone moves at most this far (drawing rounding)."
    },
    "dim_tol_mm": {
      "type": "number",
      "default": 1.0,
      "min": 0.1,
      "max": 5,
      "meaning": "A dimension's end point must be this close to a part's edge, and its number this close to the size."
    },
    "edge_support": {
      "type": "number",
      "default": 0.8,
      "min": 0.5,
      "max": 1,
      "meaning": "An edge counts as drawn when at least this share of it lies on drawn lines."
    },
    "joint_max_mm": {
      "type": "number",
      "default": 30.0,
      "min": 0,
      "max": 80,
      "meaning": "A longer dimension that covers a part's length by up to this much at the ends marks it \"jointed?\" (dovetail, tenon, groove) for the inspector."
    },
    "inspector_list": {
      "type": "boolean",
      "default": true,
      "min": null,
      "max": null,
      "meaning": "Give the AI inspector the sizes the drawing does not prove (one view only, not proven, jointed?, contradicted) as work items; it may settle them only with evidence, else they stay questions."
    }
  },
  "pdf": {
    "on": {
      "type": "boolean",
      "default": true,
      "min": null,
      "max": null,
      "meaning": "Cost an R&D working-drawing set from its vector PDF (code, no AI; D-67): each component sheet's title block gives the name, quantity and material, its bold numbers the finished sizes."
    },
    "size": {
      "type": "text",
      "default": "finished",
      "min": null,
      "max": null,
      "meaning": "Which size is costed when a sheet gives both: \"finished\" (the bold size) or \"premilling\" (the cut size written next to the word Premilling)."
    },
    "qty_is_total": {
      "type": "boolean",
      "default": true,
      "min": null,
      "max": null,
      "meaning": "QTY / UNIT on a component sheet is the quantity for one whole product (on: as on the first R&D set read). Off: it is per assembly set, multiplied by the assembly sheet's SET quantity."
    },
    "materials": {
      "type": "text",
      "default": "MDF=m, MAHONI=M, MAHOGANY=M, MIXWOOD=MX, MIX WOOD=MX, LVL=l, PB=p, PARTICLE BOARD=p, PARTIKEL=p, PLYWOOD=y, PLY SENGON=y, PLY=y, MULTIPLEK=y",
      "min": null,
      "max": null,
      "meaning": "Material written on a sheet = the MBF code (M solid, MX mixwood, m MDF, p particle board, l LVL), separated by commas. A material not listed is not costed and becomes a question."
    },
    "assembly_words": {
      "type": "text",
      "default": "RAKITAN, ASSY, ASSEMBLY, PEMASANGAN, INSTALASI, INSTALLATION",
      "min": null,
      "max": null,
      "meaning": "A sheet whose name starts with one of these words (or whose unit is SET) is an assembly or installation sheet, not a part: its parts are on the component sheets (PEMASANGAN = how parts are fitted, e.g. a sink into the stone top)."
    },
    "check_drawn": {
      "type": "boolean",
      "default": true,
      "min": null,
      "max": null,
      "meaning": "Check every bold size against its own dimension line on the sheet: the line's length at the sheet's scale must give the same number (a number typed over a dimension is flagged)."
    },
    "drawn_tol_mm": {
      "type": "number",
      "default": 1.0,
      "min": 0.1,
      "max": 10,
      "meaning": "A bold size agrees with its dimension line when they differ by at most this."
    },
    "page_pictures": {
      "type": "boolean",
      "default": true,
      "min": null,
      "max": null,
      "meaning": "Save a picture of every PDF page with the costing, shown on the Costing page."
    },
    "dwg_sheets": {
      "type": "boolean",
      "default": true,
      "min": null,
      "max": null,
      "meaning": "Read an R&D working-drawing DWG (AutoCAD Mechanical: one paper-space layout per sheet, D-78) sheet by sheet by code, as the PDF: title block, parts list, bold dimensions, notes. Off: a DWG always goes to the AI drawing flow."
    },
    "dwg_size_style": {
      "type": "text",
      "default": "bsr",
      "min": null,
      "max": null,
      "meaning": "In an R&D DWG, dimensions whose style name contains this are the sizes (the bold style \"KD bsr\", as the bold numbers of the PDF)."
    },
    "bought_words": {
      "type": "text",
      "default": "SINK, WASTAFEL, TOP STONE, STONE, BATU, MARMER, MARBLE, KACA, GLASS, CERMIN, MIRROR, HANDLE, KNOB, ALUMUNIUM, ALUMINIUM, STAINLESS, BESI, STEEL, KERAMIK, CERAMIC",
      "min": null,
      "max": null,
      "meaning": "A component sheet whose name or material contains one of these words is a bought-in item (stone top, sink, glass, metal handle): read in full, listed with the hardware for a price, not costed as wood (Bellawyn, 30 Dec 2026)."
    },
    "ai_check": {
      "type": "boolean",
      "default": true,
      "min": null,
      "max": null,
      "meaning": "When the costing asks for AI: the sheets code could not complete (empty title block, quantity or material missing) go to Claude with their page and assembly pictures; it proposes name, quantity and material with where it saw them, for a person to accept (D-77). Sheets read in full are never sent."
    },
    "ai_max_sheets": {
      "type": "number",
      "default": 20,
      "min": 0,
      "max": 200,
      "meaning": "At most this many sheets per costing go to the AI check (cost: roughly 1-3 US cents each on Sonnet; the run's USD cap still applies)."
    }
  },
  "confidence": {
    "high_support": {
      "type": "number",
      "default": 0.95,
      "min": 0.5,
      "max": 1,
      "meaning": "Confidence \"high\" needs at least this share of the part's outline on drawn lines, in each counted view (strict since 17 Dec 2026)."
    },
    "high_views": {
      "type": "number",
      "default": 2,
      "min": 1,
      "max": 3,
      "meaning": "Confidence \"high\" needs the outline on drawn lines in at least this many views (2: the third size is confirmed by a second view)."
    }
  },
  "finishing": {
    "system": {
      "type": "text",
      "default": "NC Stn 4-Stp High",
      "min": null,
      "max": null,
      "meaning": "Finishing system costed when the drawing names none (rulebook F04v: the most common system, 5 of 6 buyers). An AI costing asks R&D to confirm it."
    },
    "visible_code": {
      "type": "text",
      "default": "bc",
      "min": null,
      "max": null,
      "meaning": "Finishing code of a visible assembly (top, side, drawer, legs) when the AI gives none (rulebook F01)."
    },
    "inner_code": {
      "type": "text",
      "default": "d",
      "min": null,
      "max": null,
      "meaning": "Finishing code of an inner frame or back assembly when the AI gives none (rulebook F02 / F03)."
    },
    "base_code": {
      "type": "text",
      "default": "de",
      "min": null,
      "max": null,
      "meaning": "Finishing code of a hidden base or dust panel assembly when the AI gives none."
    }
  },
  "gate": {
    "max_mean_drop_points": {
      "type": "number",
      "default": 2,
      "min": 0,
      "max": 20,
      "meaning": "Merge gate: the development set's mean part and size scores may fall at most this many points."
    },
    "max_product_drop_points": {
      "type": "number",
      "default": 5,
      "min": 0,
      "max": 50,
      "meaning": "Merge gate: no single development product may fall more than this many points."
    },
    "max_cost_usd_per_run": {
      "type": "number",
      "default": 0,
      "min": 0,
      "max": 100,
      "meaning": "Merge gate: median cost per run in USD; 0 = not set (cost is reported, not gated)."
    }
  }
} as const;
export default schema;
// the repository file engine/standards/engine_settings.json (values saved on the Engine settings page go on top)
export const REPO_SETTINGS: Record<string, Record<string, unknown>> = {
  "ladder": {
    "max_passes_per_rung": 4
  },
  "checks": {
    "drawer_box_confirm_tol_mm": 5,
    "top_core_tol_mm": 3,
    "carton_tol_mm": 0.5
  },
  "reconcile": {
    "line_tol_mm": 1.0,
    "min_line_mm": 4.0,
    "sample_step_mm": 2.0,
    "cluster_cell_mm": 25.0,
    "cluster_report_min_mm": 40,
    "clusters_per_view": 15,
    "part_support_flag_below": 0.3,
    "r2_flag_min_mm": 80,
    "r2_flags_per_view": 6,
    "cost_vs_net_tol_mm": 25,
    "closure_block_min_mm": 80,
    "closure_hardware_near_mm": 20,
    "round_part_words": "bun, bubut, turned, bulat, round",
    "round_extent_tol_mm": 3.0,
    "dim_match_tol_mm": 0.6,
    "dim_match_min_mm": 50,
    "resolution_match_mm": 30,
    "crop_half_size_mm": 70
  },
  "register": {
    "on": true,
    "max_shift_mm": 40.0,
    "min_gain": 0.05
  },
  "snap": {
    "on": false,
    "tol_mm": 5.0,
    "beside_mm": 20.0
  },
  "hardware": {
    "slanted_max_mm": 14.0,
    "cluster_eps_mm": 5.0,
    "min_marks": 10,
    "bolt_min_mm": 25,
    "band_mm": 15,
    "gap_mm": 20,
    "suggest_band_mm": 12
  },
  "conventions": {
    "xbox_tol_mm": 1.0,
    "xbox_min_mm": 6,
    "section_min_cover": 0.6,
    "resolution_match_mm": 6
  },
  "habits": {
    "min_products": 2,
    "min_agreement": 0.75,
    "ignore_below_mm": 0.5
  },
  "score": {
    "T_tol_mm": 0.5,
    "size_full_mm": 5,
    "size_half_pct": 0.1,
    "qty_half_pct": 0.5,
    "match_min": 0.45
  },
  "llm": {
    "draft_mode": "as_drawn",
    "model": "claude-opus-5-5",
    "max_tokens": 4000,
    "timeout_s": 120,
    "auto_apply": false,
    "send_drawing_content": true,
    "flow": "crew",
    "budget_usd_per_run": 10,
    "crew_turns": 20,
    "max_tokens_per_run": 5000000
  }
};
