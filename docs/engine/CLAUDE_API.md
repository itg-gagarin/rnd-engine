# Claude API in the engine

## Where the key goes
- Only in the environment variable `ANTHROPIC_API_KEY`. On your computer: the `.env` file in the repository root (copied from `.env.example`). `.env` is in `.gitignore`.
- Never in chat (including Claude Code chat), a commit, `HANDOFF.md`, a product file, a screenshot or a log. If a key is ever exposed, revoke it in the Anthropic Console and make a new one.
- Put it there with `python -m ladder.setkey` (from `engine/`): you paste the key at a hidden prompt, it is written to `.env` with owner-only permissions, and a ping runs. `--remove` takes it out again. The command refuses to write if `.env` is not ignored by git.
- Check it: `python -m ladder.llm ping` prints `"ok": true` and the model name. The engine never prints the key.
- **Claude Code cloud session** (environment `rnd-engine`): there is no terminal to type into, and a Claude API key cannot be saved as a network secret (Anthropic's own hosts are excluded). The owner adds `ANTHROPIC_API_KEY` as an **environment variable** in the environment's settings (session title bar > environment menu > Edit), then starts a new session. The engine reads it from the environment. Anyone who uses that environment, and commands in its sessions, can read the variable: keep the environment personal.
- Decision D-02 (new paid vendor) needs the DX lead's approval before regular use.

## What is sent
## Hosted (GitHub) and the multi-agent trial (D-20)
- Hosted runs read the key from the GitHub secret `ANTHROPIC_API_KEY` (repository Settings > Secrets and variables > Actions). Check it: Actions > `claude-check` > Run workflow.
- Cost and effectiveness trial on the synthetic product: Actions > `agent-trial` > Run workflow (mode `live`), or on a computer `python -m ladder.agent_trial --live`. Without `--live` it is a free estimate with a scripted Claude. It prints calls, tokens and USD per step, minutes, and the draft's score against the synthetic R&D sheet beside the hand-written parts file's. Only the synthetic test drawing is sent.

Every call goes through one gateway, `engine/ladder/gateway.py` (D-14): answer cache, prompt caching, schema check, token and cost caps, usage log. Architecture: `docs/ARCHITECTURE.md` sections 9.1 and 9.7.

- **Always allowed (D-02):** the reviser's parts list and open flags.
- **Only when `llm.send_drawing_content` is true** (D-02 amendment: owner approved, **DX lead pending**, so it is false): the drawing's notes and embedded pictures (step 2), labelled sizes (key-number suggestion, step 3), small crops around unexplained drawing items (step 6).

The product name, overall size, layout numbers, the parts list (id, name, role, T / W / L, qty, material, evidence, which fields are locked) and the open flags. **No drawing files or pictures are sent**, and no price lists (a flag message may mention a price, e.g. "no price for a hardware item").

## What comes back, and what happens to it
Claude returns proposed changes (`{"id", "field", "value", "why"}`) and questions for R&D. Each proposal is checked:
- the part must exist and not be an assembly row;
- the field must be T, W, L, qty or mat;
- the value must be a number (text for mat) and above 0;
- a field locked by the drawing (A16, A19) is never changed.

Everything goes to `out/llm_proposals.json`: accepted proposals, rejected ones with the reason, questions, and token usage. With `llm.auto_apply = false` (default) nothing is applied: a person reads the proposals and edits the parts file. With `true`, the accepted proposals are applied and logged as code `LLM`, confidence Medium, in `changes.json` and the ladder report.

## Commands
```
python -m ladder.setkey
python -m ladder.llm ping
python -m ladder.run_product products/<name>/product.json --llm
python -m ladder.llm review products/<name>/out/bom_final.json products/<name>/out/changes.json [--apply]
```

## Prompts and prices
Prompts are versioned files in `engine/standards/prompts/` (reviser, notes, exceptions, key_numbers); prices per model in `engine/standards/llm_prices.json`. Both change only through a pull request and the holdout gate; the prompt version is part of the cache key.

## Settings (`engine_settings.json`, section `llm`)
Also: `effort` (medium), `simple_model` / `simple_effort` (for simple flags; change only after `ladder.holdout compare`), `max_tokens_per_run` (200,000), `budget_usd_per_run` (0 = not set), `send_drawing_content` (false), `cache_answers` (true), `use_fallbacks` (true).

`model` (default `claude-opus-5-5`; or set `MBF_MODEL` in `.env`), `max_tokens` (4000), `timeout_s` (120), `auto_apply` (false).

## Cost
Not measured yet (plan slice 3). Each run with `--llm` makes one call; `llm_proposals.json` records the input and output tokens so the cost per product can be worked out from the current Anthropic price list.
