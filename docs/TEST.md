# Test log: Integra MBF costing engine
Synthetic or company data only, never personal data. Accuracy tests follow the protocol in `docs/engine/RULEBOOK_AND_TEST_PROTOCOL.md`: prediction first, blind runs only.

## Engine v1.0 checks (slice 1)
| ID | Check (from SPEC.md section 5) | Result | Tested by | Date | Notes |
|---|---|---|---|---|---|
| T-01 | Same results as v0.9 with default settings | pass | Claude Code | 8 Dec 2026 | NI1 (bom_reader_p3) and DR1 (bom_reader_p2) through rungs 1-2, reconcile, hardware layer, closure, X-boxes, buyer habits, rungs 1+3; DR1 MBF built and recalculated. All outputs identical (DR1 DM 182.67, selling 292.27 in both). Only difference: 47 flag messages now say "the buyer table does not cover this rule". Drawing geometry was synthetic (each product's parts drawn back + an extra box + a thread run), because the real DWGs were not in the upload. |
| T-02 | Bad settings stop the run with plain messages | pass | Claude Code | 8 Dec 2026 | Out-of-range closure_block_min_mm 5000, text "two" for a number, unknown section: all three reported, exit code 1. `tune check-all` checks rulebooks (tier 1-3), buyer-table habit formulas and JSON syntax. |
| T-03 | Stage-4 block, then resolve, then MBF | pass | Claude Code | 8 Dec 2026 | `products/_example_synthetic`: synthetic DWG with 2 extra lines blocked at stage 4; with 2 written resolutions it ran to the MBF (0 formula errors, selling 88.08 USD at the April 2025 BJS price book) and scored against a fake R&D sheet. |
| T-04 | Claude reviser safety | pass (mock) | Claude Code | 8 Dec 2026 | No key: questions returned for a person. Fake Claude reply with 5 proposals: 1 accepted; rejected: locked size, unknown part, field "price", text for a number. auto_apply applies the safe one and logs it as LLM / Medium. Key read from `.env`, never written to any output. **Not yet tested with the real key** (slice 3). |
| T-05 | Regression shows the effect of a trial setting | pass | Claude Code | 8 Dec 2026 | `habits.min_products` 2 -> 3 on DR1: DM 187.45 -> 191.95 (+2.4%), 18 part changes and 1 removed habit part, listed one by one; baselines untouched. Same command with default settings: 0 differences. |
| T-07 | Fresh setup in a clean Linux workspace (Claude Code cloud, Python 3.13, LibreDWG 0.13.3 built from source, LibreOffice) runs the synthetic example end to end | pass | Claude Code | 8 Dec 2026 | All 6 stages, MBF recalculated with 0 formula errors, selling 88.08 USD (same as T-03), score part 93%. `tune check-all` OK; `regress`: 0 differences on all 3 products (NI1 / DR1 partial). |
| T-08 | API key entry: `python -m ladder.setkey` saves the key hidden, owner-only, gitignored, never printed; refuses bad input and an un-ignored `.env` | pass (unit tests) | Claude Code | 8 Dec 2026 | `python -m unittest discover -s tests`: 10 tests OK (6 key command, 4 reviser safety). Real key still untested (no key in this workspace). |
| T-06 | Colleague runs NI1 and DR1 with their DWGs from HOW_TO_RUN.md | not run | [name] | | slice 2 |

## Platform checks (SPEC section 7.5)
| ID | Check | Result | Tested by | Date | Notes |
|---|---|---|---|---|---|
| P-01 | A person without a login or without the role sees nothing (screen and API) | pass (automatic) | Claude Code | 8 Dec 2026 | `npm test`: every API answers 401 without login; a viewer gets 403 on people and activity; a role change applies on the next request. Test login refused in production. 18 tests. |
| P-02 | Every create, change, delete and login is in the activity log with who and when | pass (automatic + browser) | Claude Code | 8 Dec 2026 | Local dev server, browser run: login, wrong password message, add person, last-admin refusal, activity list, log out. |
| P-03 | A 20 MB DWG uploads and its sha256 matches the original | pass (automatic + browser) | Claude Code | 8 Dec 2026 | `npm test`: 20 MB file in 7 pieces, downloaded byte for byte. Browser: 7 MB DWG, parts and views files uploaded; download identical; a parts file the engine cannot read is refused with a plain message. |
| P-04 | A viewer cannot upload, create, change or delete (API refuses) | pass (automatic) | Claude Code | 8 Dec 2026 | Also: only R&D lead / admin upload R&D workbooks, an engineer cannot open them. 32 tests in total. |
| P-05 | Starting the synthetic example on the platform gives the same totals as `run_product` on a computer | pass (local) | Claude Code | 8 Dec 2026 | Browser: created product, uploaded the 4 synthetic files, Start run, poll worker took it: done in 41 s, selling 88.08 USD, DM 55.05, 0 formula errors, pictures and MBF download. Same in `tests/test_platform_worker.py` (real engine). Not yet run through GitHub Actions (needs the private repository and secrets). |
| P-06 | A blocked or failed run shows the stage and the reason in plain words | pass (automatic) | Claude Code | 8 Dec 2026 | Worker tests: blocked reason stored and shown, engine stop message stored, damaged input file reported. Nothing product-related printed to the (public) log. 38 API tests, 5 worker tests. |
| P-07 | After acknowledging notes and writing resolutions on screen, a rerun reaches the MBF | pass (browser + automatic) | Claude Code | 8 Dec 2026 | Parts file without one note acknowledgement and no resolutions file: run blocked at rung 0 -> acknowledged on screen -> rerun blocked at stage 4 (2 line clusters) -> 2 resolutions on screen -> rerun done, 88.08 USD, 0 formula errors. 44 API tests. |
| P-08 | The MBF downloaded from the platform opens with 0 formula errors | pass (local) | Claude Code | 8 Dec 2026 | Engine recalculates with LibreOffice before upload (formula_errors 0 in the run summary); the downloaded file is byte-identical to what the worker stored. Opening in Excel by a person: not done yet. |
| P-09 | Output files of runs older than the newest 3 are removed; summaries stay | pass (automatic) | Claude Code | 8 Dec 2026 | `tests/test_platform_worker.py`: 5 runs, files kept for the newest 3, 5 summaries kept. Admin screen: space per file kind, warning at 70% of `DB_STORAGE_LIMIT_MB`, runs waiting over 15 minutes, failures of the last 7 days. 47 API tests. |
| P1-preview | The same on the Vercel preview link (`/api/health` ok, login, add a person) | not run | [owner] | | needs the Vercel project and Neon branch (docs/platform/SETUP.md) |

## Blind tests against R&D (accuracy)
| Product | Rulebook / engine | Predicted part score / price | Actual | In range |
|---|---|---|---|---|
| NI1-06261-2 nightstand (BJS) | v1 + 6 stages | 68-78% / ±12% | 70% / +1.6% (in R&D's workbook: parts -0.9%, full -9.5%) | yes |
| DR1-06261-1 wide dresser (BJS) | v1 + engine v0.7 | 62-75% / R&D price 300-345 USD | 67.2% (identified 94%, material 94%, size 54%) / R&D 286.49 USD; in R&D's workbook +2.7% (parts), -8.4% (full, 4 lines unpriced) | part score yes; price no |

Later reruns of NI1 and DR1 (v0.8, v0.9, v1.0) are in-sample and not listed as tests.
