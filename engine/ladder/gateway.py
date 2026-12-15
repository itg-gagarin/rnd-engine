"""LLM gateway (decision D-14): the ONLY place in the engine that calls Claude.

Every call goes through five controls, in this order (docs/ARCHITECTURE.md section 9.1):
  1. answer cache   same question about the same files and versions -> stored answer, no call
  2. prompt caching the rulebook and house rules are a frozen prefix with one cache breakpoint
  3. effort / model normal questions: llm.model at llm.effort; simple flags: llm.simple_model at llm.simple_effort
  4. schema check   every answer is checked against the prompt's JSON schema; bad answers are rejected, never used
  5. token / cost cap  above llm.max_tokens_per_run (or llm.budget_usd_per_run) the run is blocked for a person

Plus: a usage log for every call (tokens, cost, cache hit; never the prompt or the answer text, D-15), drawing content
only when llm.send_drawing_content is true (D-02 amendment), server-side fallback when Claude declines a request,
and a batch mode for regression runs (Batch API, 50% price): pass 1 collects the questions, they are sent as one batch,
pass 2 finds every answer in the cache.

Prompts are versioned files in standards/prompts/<task>.json ({version, system, schema}); the version is part of the cache key.
The API key is read only from the environment / .env (ladder.llm.load_env); this module never prints or stores it."""
import base64, hashlib, json, os, threading, time
from dataclasses import dataclass, field

from . import settings as ST

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
STD = os.path.join(ROOT, 'standards')
ENGINE_VERSION = '1.1'
EFFORTS = ('low', 'medium', 'high', 'xhigh', 'max')
FALLBACK_BETA = 'server-side-fallback-2026-07-01'
MAX_TOKENS_PER_CALL_FLOOR = 1024
MAX_TOKENS_NON_STREAMING = 21000   # above this the SDK asks for streaming: a prompt file asking for more is streamed
MAX_TOKENS_STREAMING = 64000
AGENT_RESERVE_USD = 0.6     # a tool-using agent is asked for its answer while this much of the run's USD cap is left (D-44)


class BudgetExceeded(Exception):
    """The run used its token or cost allowance: stop and hand the questions to a person."""


@dataclass
class Answer:
    status: str                      # answered | cached | queued | not_sent | refused | invalid | error
    data: dict | None = None
    note: str = ''
    key: str = ''

    @property
    def ok(self):
        return self.status in ('answered', 'cached')


# ------------------------------------------------------------------ prompts, prices, prefix
def load_prompt(task):
    p = os.path.join(STD, 'prompts', f'{task}.json')
    with open(p, encoding='utf-8') as f:
        d = json.load(f)
    for k in ('version', 'system', 'schema'):
        if k not in d: raise ValueError(f'{p}: missing "{k}"')
    return d


def drawing_allowed(dwg_sha=None):
    """May drawing content be sent to Claude? Yes when llm.send_drawing_content is on (D-02 amendment), or for a test
    drawing listed in standards/drawing_content_allow.json (D-21: public synthetic drawings only, never a buyer drawing)."""
    if ST.get('llm', 'send_drawing_content'): return True
    if not dwg_sha: return False
    try:
        with open(os.path.join(STD, 'drawing_content_allow.json'), encoding='utf-8') as f:
            return any(d.get('sha256') == dwg_sha for d in json.load(f).get('drawings', []))
    except FileNotFoundError:
        return False


def load_prices():
    with open(os.path.join(STD, 'llm_prices.json'), encoding='utf-8') as f:
        return json.load(f)


def _sha(text):
    return hashlib.sha256(text.encode('utf-8') if isinstance(text, str) else text).hexdigest()


def standards_prefix():
    """The frozen part of every prompt: the rulebook in use and the house rules, serialised deterministically
    (sorted keys, no dates, no run ids), so the cached prefix is byte-identical on every call."""
    from . import rulebook as RB
    with open(os.path.join(STD, 'house_rules.json'), encoding='utf-8') as f:
        house = json.load(f)
    text = ('Integra MBF costing engine. Rulebook (tiers: 1 apply, 2 buyer table only, 3 flag only) and house rules follow.\n'
            'RULEBOOK ' + json.dumps(RB.BOOK, sort_keys=True, separators=(',', ':'), ensure_ascii=False) + '\n'
            'HOUSE_RULES ' + json.dumps(house, sort_keys=True, separators=(',', ':'), ensure_ascii=False))
    return text


def versions():
    """Everything that, when it changes, must make an old answer invalid (the cache key includes all of it)."""
    from . import rulebook as RB
    s = ST.snapshot(); s.pop('_path', None)
    return dict(engine=ENGINE_VERSION, rulebook=RB.BOOK.get('version'), rulebook_sha=_sha(json.dumps(RB.BOOK, sort_keys=True))[:12],
                settings_sha=_sha(json.dumps({k: v for k, v in s.items() if k != 'llm'}, sort_keys=True))[:12])


def cost_usd(model, usage, batch=False, prices=None):
    """Cost of one call from its usage, or None when the model is not in standards/llm_prices.json."""
    prices = prices or load_prices()
    p = prices['models'].get(model)
    if not p: return None
    c = (usage.get('input_tokens', 0) * p['input'] + usage.get('output_tokens', 0) * p['output']
         + usage.get('cache_read_tokens', 0) * p['cache_read'] + usage.get('cache_write_tokens', 0) * p['cache_write_5m']) / 1e6
    return round(c * (prices.get('batch_factor', 0.5) if batch else 1), 6)


def _json_part(text):
    """The JSON object in an answer: the whole text, or (prompts without structured outputs) the part between the first '{'
    and the last '}', so a ```json fence around it does not matter. The schema check still decides if it is used."""
    t = text.strip()
    if t.startswith('{'): return t
    a, b = t.find('{'), t.rfind('}')
    return t[a:b + 1] if 0 <= a < b else t


# ------------------------------------------------------------------ schema check
def check_schema(data, schema, path='$'):
    """The JSON-schema subset the prompts use (type, enum, anyOf, properties, required, additionalProperties false, items).
    Returns a list of problems; empty = the answer has the promised shape."""
    errs = []
    if 'anyOf' in schema:
        if not any(not check_schema(data, s, path) for s in schema['anyOf']):
            errs.append(f'{path}: matches none of the allowed shapes')
        return errs
    t = schema.get('type')
    kinds = {'object': dict, 'array': list, 'string': str, 'boolean': bool, 'null': type(None)}
    if t == 'number':
        ok = isinstance(data, (int, float)) and not isinstance(data, bool)
    elif t == 'integer':
        ok = isinstance(data, int) and not isinstance(data, bool)
    elif t in kinds:
        ok = isinstance(data, kinds[t])
    else:
        ok = True
    if not ok:
        return [f'{path}: expected {t}, got {type(data).__name__}']
    if 'enum' in schema and data not in schema['enum']:
        errs.append(f'{path}: {data!r} is not one of {schema["enum"]}')
    if t == 'object':
        props = schema.get('properties', {})
        for k in schema.get('required', []):
            if k not in data: errs.append(f'{path}: missing "{k}"')
        for k, v in data.items():
            if k in props: errs += check_schema(v, props[k], f'{path}.{k}')
            elif schema.get('additionalProperties') is False: errs.append(f'{path}: unexpected "{k}"')
    if t == 'array' and 'items' in schema:
        for i, v in enumerate(data): errs += check_schema(v, schema['items'], f'{path}[{i}]')
    return errs


# ------------------------------------------------------------------ stores (answer cache + usage log)
class MemoryStore:
    """For tests and for runs that should not keep anything."""
    def __init__(self):
        self.answers, self.calls = {}, []

    def get(self, key):
        return self.answers.get(key)

    def put(self, key, data, meta):
        self.answers.setdefault(key, data)

    def log(self, row):
        self.calls.append(row)


class FileStore(MemoryStore):
    """Command-line runs: the cache lives in one JSON file (engine/.llm_cache/answers.json, gitignored);
    the usage log goes to the run's out/llm_calls.json."""
    def __init__(self, cache_path, log_path=None):
        super().__init__()
        self.cache_path, self.log_path = cache_path, log_path
        if os.path.exists(cache_path):
            with open(cache_path, encoding='utf-8') as f: self.answers = json.load(f)

    def put(self, key, data, meta):
        super().put(key, data, meta)
        os.makedirs(os.path.dirname(self.cache_path), exist_ok=True)
        with open(self.cache_path, 'w', encoding='utf-8') as f: json.dump(self.answers, f)

    def log(self, row):
        super().log(row)
        if self.log_path:
            with open(self.log_path, 'w', encoding='utf-8') as f: json.dump(self.calls, f, indent=1, default=str)


class DbStore:
    """Platform runs: llm_answer (cache) and llm_call (usage log) in the platform database (migration 006)."""
    def __init__(self, conn, run_id=None, gate_run_id=None):
        self.conn, self.run_id, self.gate_run_id, self.calls = conn, run_id, gate_run_id, []

    def get(self, key):
        r = self.conn.execute('SELECT answer FROM llm_answer WHERE key = %s AND deleted_at IS NULL', (key,)).fetchone()
        return r[0] if r else None

    def put(self, key, data, meta):
        self.conn.execute('INSERT INTO llm_answer (key, task, prompt_version, model, answer) VALUES (%s, %s, %s, %s, %s) ON CONFLICT (key) DO NOTHING',
                          (key, meta.get('task'), meta.get('prompt_version'), meta.get('model'), json.dumps(data)))

    def log(self, row):
        self.calls.append(row)
        self.conn.execute(
            """INSERT INTO llm_call (run_id, gate_run_id, stage, task, prompt_version, model, status, cache_hit, batch, input_tokens, cache_read_tokens,
                                     cache_write_tokens, output_tokens, cost_usd, duration_ms, note)
               VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)""",
            (self.run_id, self.gate_run_id, row.get('stage'), row.get('task'), row.get('prompt_version'), row.get('model'), row.get('status'), bool(row.get('cache_hit')),
             bool(row.get('batch')), row.get('input_tokens', 0), row.get('cache_read_tokens', 0), row.get('cache_write_tokens', 0),
             row.get('output_tokens', 0), row.get('cost_usd'), row.get('duration_ms'), (row.get('note') or '')[:500]))


# ------------------------------------------------------------------ the gateway
@dataclass
class Gateway:
    store: object = field(default_factory=MemoryStore)
    client: object = None
    mode: str = 'live'                  # live | collect (pass 1 of a batch run) | off
    tokens: int = 0
    capped_tokens: int = 0                 # what the token cap counts: every token except cached re-reads (5% of the input price)
    cost: float = 0.0
    pending: dict = field(default_factory=dict)
    _client_err: str = ''
    by_stage: dict = field(default_factory=dict)        # tokens and USD per step, for the run page and the trial
    _lock: object = field(default_factory=threading.Lock, repr=False)   # readers run in parallel (D-20 step 2)

    def _get_client(self):
        if self.client is None and not self._client_err:
            from .llm import _client
            self.client, err = _client()
            self._client_err = err or ''
        return self.client

    def _model_effort(self, simple, task=None):
        model = os.environ.get('MBF_MODEL') or ST.get('llm', 'model')
        per = ST.S.get('llm', {}).get(f'model_{task}') if task else None      # one model per agent (owner, 10 Dec 2026)
        if per and per not in ('same', ''): model = per
        effort = ST.get('llm', 'effort')
        if simple:
            sm = ST.get('llm', 'simple_model')
            model = model if sm in ('same', '') else sm
            effort = ST.get('llm', 'simple_effort')
        if effort not in EFFORTS: raise ValueError(f'llm effort {effort!r} must be one of {EFFORTS}')
        return model, effort

    def key(self, task, prompt, model, effort, question, key_inputs, images):
        k = dict(task=task, prompt_version=prompt['version'], model=model, effort=effort, versions=versions(),
                 key_inputs=key_inputs, question=_sha(question), images=[_sha(b) for _, b in images])
        return _sha(json.dumps(k, sort_keys=True, default=str))

    def params(self, prompt, model, effort, question, images):
        content = [{'type': 'image', 'source': {'type': 'base64', 'media_type': mt, 'data': base64.standard_b64encode(b).decode()}}
                   for mt, b in images] + [{'type': 'text', 'text': question}]
        mt = prompt.get('max_tokens') or ST.get('llm', 'max_tokens')
        cap = MAX_TOKENS_STREAMING if mt > MAX_TOKENS_NON_STREAMING else MAX_TOKENS_NON_STREAMING
        return dict(model=model, max_tokens=min(cap, max(MAX_TOKENS_PER_CALL_FLOOR, mt)),
                    system=[{'type': 'text', 'text': standards_prefix(), 'cache_control': {'type': 'ephemeral'}},   # frozen, cached
                            {'type': 'text', 'text': prompt['system']}],                                         # per task, after the breakpoint
                    messages=[{'role': 'user', 'content': content}],
                    output_config=({'effort': effort, 'format': {'type': 'json_schema', 'schema': prompt['schema']}} if prompt.get('structured', True)
                                   else {'effort': effort}))   # a schema too large for structured outputs: JSON by instruction, checked below

    def _log(self, **row):
        row.setdefault('cost_usd', None)
        with self._lock:
            self.store.log(row)
            st = self.by_stage.setdefault(row.get('stage') or '-', dict(calls=0, tokens=0, cost_usd=0.0))
            st['calls'] += 1
            st['tokens'] += sum(int(row.get(k) or 0) for k in ('input_tokens', 'output_tokens', 'cache_read_tokens', 'cache_write_tokens'))
            st['cost_usd'] = round(st['cost_usd'] + (row.get('cost_usd') or 0), 6)

    def ask(self, task, question, key_inputs, images=(), stage='', simple=False, drawing_content=False, prompt_name=None):
        """Ask Claude one question. images: [(media_type, bytes)]. drawing_content=True when the question text itself quotes the
        drawing (notes, labels). prompt_name: another instruction file for the same task (e.g. drafter_asdrawn): same model and
        settings, its own version in the cache key. Returns an Answer; raises BudgetExceeded at the cap."""
        prompt = load_prompt(prompt_name or task)
        model, effort = self._model_effort(simple, task)
        base = dict(stage=stage, task=task, prompt_version=prompt['version'], model=model)
        if (images or drawing_content) and not drawing_allowed((key_inputs or {}).get('dwg') if isinstance(key_inputs, dict) else None):
            return Answer('not_sent', note='sending drawing content to Claude is off (setting llm.send_drawing_content): a person reads it')
        k = self.key(task, prompt, model, effort, question, key_inputs, images)
        if ST.get('llm', 'cache_answers'):
            hit = self.store.get(k)
            if hit is not None:
                self._log(**base, status='cached', cache_hit=True)
                return Answer('cached', hit, key=k)
        if self.mode == 'off':
            return Answer('not_sent', note='Claude is switched off for this run', key=k)
        if self.mode == 'collect':
            self.pending[k] = dict(params=self.params(prompt, model, effort, question, images), meta=dict(base), schema=prompt['schema'])
            return Answer('queued', note='waiting for the batch', key=k)
        client = self._get_client()
        if client is None:
            return Answer('not_sent', note=f'{self._client_err} - the question goes to a person', key=k)
        cap, usd = ST.get('llm', 'max_tokens_per_run'), ST.get('llm', 'budget_usd_per_run')
        if (usd and self.cost >= usd) or (not usd and self.capped_tokens >= cap):     # with a USD cap, the USD cap alone (15 Dec 2026)
            raise BudgetExceeded(f'spend cap reached ({self.cost:.2f} of {usd} USD) - the remaining questions go to a person' if usd
                                 else f'token budget reached ({self.capped_tokens} of {cap} tokens) - the remaining questions go to a person')
        p = self.params(prompt, model, effort, question, images)
        if prompt.get('timeout_s') and hasattr(client, 'with_options'):     # long answers (the drafter) get more time
            client = client.with_options(timeout=float(prompt['timeout_s']))
        t0 = time.time()
        try:
            extra = dict(betas=[FALLBACK_BETA], fallbacks='default') if ST.get('llm', 'use_fallbacks') else {}
            api = client.beta.messages if extra else client.messages
            if p['max_tokens'] > MAX_TOKENS_NON_STREAMING:          # long answers (the drafter): streamed, so no HTTP timeout
                with api.stream(**p, **extra) as st:
                    msg = st.get_final_message()
            else:
                msg = api.create(**p, **extra)
        except Exception as e:           # SDK errors never contain the key
            self._log(**base, status='error', duration_ms=int(1000 * (time.time() - t0)), note=f'{type(e).__name__}: {str(e)[:200]}')
            return Answer('error', note=f'{type(e).__name__}: {str(e)[:300]}', key=k)
        return self._finish(k, base, prompt['schema'], msg, int(1000 * (time.time() - t0)), batch=False)

    # ---------------- tool-using agents (D-44, the crew): one conversation, many tool calls, one checked answer
    def agent(self, task, question, key_inputs, tools, run_tool, finish, stage='', max_turns=20, prompt_name=None, drawing_content=True):
        """Run one agent that may call tools before it answers (a manual tool loop on the Messages API).

        tools     the tool definitions the agent may call (name, description, input_schema); `finish` is the one that ends the
                  conversation: its input is the answer, checked against the prompt's schema AND by run_tool(finish, input),
                  which returns '' when the answer is acceptable or a plain-language list of problems (sent back to the agent,
                  which must fix them: a size it cannot source is refused here, not later)
        run_tool  run_tool(name, input) -> text (JSON) for the agent; it runs in this process on the drawing already read,
                  never on the network or the disk outside the run
        Every turn is one API call, logged and capped like ask(): the token and USD caps stop a long loop. The whole answer is
        cached under the question, the tools and key_inputs (the tools are deterministic on the same drawing), so a rerun of
        the same drawing costs nothing. Batch mode cannot run a loop: in 'collect' mode the agent is reported not sent."""
        prompt = load_prompt(prompt_name or task)
        model, effort = self._model_effort(False, task)
        base = dict(stage=stage, task=task, prompt_version=prompt['version'], model=model)
        if drawing_content and not drawing_allowed((key_inputs or {}).get('dwg') if isinstance(key_inputs, dict) else None):
            return Answer('not_sent', note='sending drawing content to Claude is off (setting llm.send_drawing_content): a person reads it')
        tool_sha = _sha(json.dumps(tools, sort_keys=True))[:16]
        k = self.key(task, prompt, model, effort, question, dict(key_inputs or {}, tools=tool_sha), ())
        if ST.get('llm', 'cache_answers'):
            hit = self.store.get(k)
            if hit is not None:
                self._log(**base, status='cached', cache_hit=True)
                return Answer('cached', hit, key=k)
        if self.mode != 'live':
            return Answer('not_sent', note='a tool-using agent needs live calls (not batch or off mode)', key=k)
        client = self._get_client()
        if client is None:
            return Answer('not_sent', note=f'{self._client_err} - the question goes to a person', key=k)
        p = self.params(prompt, model, effort, question, ())
        p['output_config'] = {'effort': effort}          # the answer comes through the finish tool, not a JSON response
        p['tools'] = tools
        p['cache_control'] = {'type': 'ephemeral'}       # automatic caching: each turn re-reads the conversation from cache
        if p['max_tokens'] > MAX_TOKENS_NON_STREAMING: p['max_tokens'] = MAX_TOKENS_NON_STREAMING
        if prompt.get('timeout_s') and hasattr(client, 'with_options'):
            client = client.with_options(timeout=float(prompt['timeout_s']))
        messages = p.pop('messages')
        trace = dict(turns=0, tools={}, refused_answers=0)
        nudged = 0
        candidate = None

        def last_resort(why):
            """turns used up: the last well-formed answer is taken (not cached); its problems are the caller's to mark"""
            if candidate is None: return Answer('invalid', note=why, key=k)
            trace['taken_at_limit'] = True
            return Answer('answered', dict(candidate, _trace=trace), note=f'taken at the turn limit: {why}', key=k)
        for turn in range(1, max_turns + 1):
            cap, usd = ST.get('llm', 'max_tokens_per_run'), ST.get('llm', 'budget_usd_per_run')
            # with a USD cap, the USD cap alone limits an agent (owner, 15 Dec 2026: DR1 stopped at 205k tokens with 1.53 of 2.40 USD
            # spent - a token count says nothing about the bill once most tokens are cached re-reads)
            if (usd and self.cost >= usd) or (not usd and self.capped_tokens >= cap):
                raise BudgetExceeded(f'spend cap reached ({self.cost:.2f} of {usd} USD, {self.capped_tokens} tokens) during {task} - the remaining questions go to a person'
                                     if usd else f'token budget reached ({self.capped_tokens} of {cap} tokens) during {task} - the remaining questions go to a person')
            t0 = time.time()
            try:
                extra = dict(betas=[FALLBACK_BETA], fallbacks='default') if ST.get('llm', 'use_fallbacks') else {}
                api = client.beta.messages if extra else client.messages
                msg = api.create(**p, messages=messages, **extra)
            except Exception as e:           # SDK errors never contain the key
                self._log(**base, status='error', duration_ms=int(1000 * (time.time() - t0)), note=f'turn {turn}: {type(e).__name__}: {str(e)[:200]}')
                return Answer('error', note=f'{type(e).__name__}: {str(e)[:300]}', key=k)
            ms = int(1000 * (time.time() - t0))
            usage = self._usage(msg); served = getattr(msg, 'model', None) or model
            cost = cost_usd(served, usage)
            with self._lock:
                self.tokens += sum(usage.values()); self.cost += cost or 0
                self.capped_tokens += sum(usage.values()) - usage['cache_read_tokens']
            trace['turns'] = turn
            stop = getattr(msg, 'stop_reason', None)
            row = dict(base, model=served, batch=False, duration_ms=ms, cost_usd=cost, **usage)
            if stop == 'refusal':
                det = getattr(msg, 'stop_details', None)
                self._log(**row, status='refused', note=str(getattr(det, 'category', '') or ''))
                return Answer('refused', note=f'Claude declined ({getattr(det, "category", None)}) - the question goes to a person', key=k)
            if stop == 'max_tokens':
                self._log(**row, status='invalid', note=f'turn {turn}: cut off at max_tokens')
                return Answer('invalid', note='the agent\'s turn was cut off (max_tokens)', key=k)
            content = list(getattr(msg, 'content', []) or [])
            messages.append({'role': 'assistant', 'content': content})       # the whole turn, thinking blocks included
            uses = [b for b in content if getattr(b, 'type', '') == 'tool_use']
            if not uses:
                self._log(**row, status='answered', note=f'turn {turn}: no tool call')
                if nudged >= 2: return last_resort(f'the agent stopped without calling {finish}')
                nudged += 1
                messages.append({'role': 'user', 'content': f'Give your answer by calling the {finish} tool.'})
                continue
            results, done = [], None
            for b in uses:
                name, inp = b.name, (b.input if isinstance(b.input, dict) else {})
                trace['tools'][name] = trace['tools'].get(name, 0) + 1
                if name == finish:
                    errs = check_schema(inp, prompt['schema'])
                    problems = ('the answer does not have the agreed shape: ' + '; '.join(errs[:8])) if errs else run_tool(name, inp)
                    if not errs: candidate = inp               # a well-formed answer is never lost (DR1 run 25, 15 Dec 2026)
                    if problems:
                        trace['refused_answers'] += 1
                        results.append({'type': 'tool_result', 'tool_use_id': b.id, 'content': str(problems)[:6000], 'is_error': True})
                    else:
                        done = inp
                        results.append({'type': 'tool_result', 'tool_use_id': b.id, 'content': 'accepted'})
                    continue
                try:
                    out = run_tool(name, inp)
                    results.append({'type': 'tool_result', 'tool_use_id': b.id, 'content': str(out)[:20000]})
                except Exception as e:        # a bad tool input is the agent's to fix, never a crash of the run
                    results.append({'type': 'tool_result', 'tool_use_id': b.id, 'content': f'Error: {type(e).__name__}: {str(e)[:300]}', 'is_error': True})
            self._log(**row, status='answered', note=f"turn {turn}: {', '.join(b.name for b in uses)[:200]}")   # each turn is one answered API call (the platform log accepts only its own status words)
            if done is not None:
                done = dict(done, _trace=trace)
                with self._lock:
                    self.store.put(k, done, dict(base, model=served))
                return Answer('answered', done, key=k)
            usd = ST.get('llm', 'budget_usd_per_run')
            if not trace.get('wrap_up') and (turn >= max_turns - 2 or (usd and self.cost + AGENT_RESERVE_USD >= usd)):
                trace['wrap_up'] = turn                  # the last call must still fit: ask for the answer now, not one more look
                results.append({'type': 'text', 'text': f'The turn or spend allowance is nearly used: call {finish} NOW with your best complete answer '
                                                        f'(sizes you could not source: "none" and a question). No more looking.'})
            messages.append({'role': 'user', 'content': results})
        return last_resort(f'no accepted answer after {max_turns} turns ({trace["refused_answers"]} answers refused by the checks)')

    def _usage(self, msg):
        u = getattr(msg, 'usage', None)
        g = lambda n: int(getattr(u, n, 0) or 0)
        return dict(input_tokens=g('input_tokens'), output_tokens=g('output_tokens'),
                    cache_read_tokens=g('cache_read_input_tokens'), cache_write_tokens=g('cache_creation_input_tokens'))

    def _finish(self, k, base, schema, msg, ms, batch):
        usage = self._usage(msg)
        served = getattr(msg, 'model', None) or base['model']
        cost = cost_usd(served, usage, batch=batch)
        with self._lock:
            self.tokens += sum(usage.values()); self.cost += cost or 0
            self.capped_tokens += sum(usage.values()) - usage['cache_read_tokens']
        row = dict(base, model=served, batch=batch, duration_ms=ms, cost_usd=cost, **usage)
        stop = getattr(msg, 'stop_reason', None)
        if stop == 'refusal':
            det = getattr(msg, 'stop_details', None)
            self._log(**row, status='refused', note=str(getattr(det, 'category', '') or ''))
            return Answer('refused', note=f'Claude declined ({getattr(det, "category", None)}) - the question goes to a person', key=k)
        if stop == 'max_tokens':
            self._log(**row, status='invalid', note='answer cut off at max_tokens')
            return Answer('invalid', note='the answer was cut off (llm.max_tokens too low)', key=k)
        text = ''.join(getattr(b, 'text', '') for b in getattr(msg, 'content', []) if getattr(b, 'type', '') == 'text')
        try:
            data = json.loads(_json_part(text))
        except json.JSONDecodeError:
            self._log(**row, status='invalid', note='not JSON')
            return Answer('invalid', note='the answer was not JSON', key=k)
        errs = check_schema(data, schema)
        if errs:
            self._log(**row, status='invalid', note='; '.join(errs)[:300])
            return Answer('invalid', note='the answer did not have the agreed shape: ' + '; '.join(errs[:3]), key=k)
        with self._lock:
            self.store.put(k, data, dict(base, model=served))
        self._log(**row, status='answered')
        return Answer('answered', data, key=k)

    # ---------------- batch mode (regression runs, D-14): pass 1 collect -> submit -> wait -> pass 2 hits the cache
    def submit_batch(self):
        if not self.pending: return None
        client = self._get_client()
        if client is None: raise RuntimeError(self._client_err or 'no Claude client')
        reqs = [{'custom_id': k, 'params': v['params']} for k, v in self.pending.items()]
        return client.messages.batches.create(requests=reqs).id

    def collect_batch(self, batch_id, poll_s=60, timeout_s=24 * 3600):
        client = self._get_client()
        t0 = time.time()
        while True:
            b = client.messages.batches.retrieve(batch_id)
            if b.processing_status == 'ended': break
            if time.time() - t0 > timeout_s: raise TimeoutError(f'batch {batch_id} not finished after {timeout_s} s')
            time.sleep(poll_s)
        done = {}
        for r in client.messages.batches.results(batch_id):
            item = self.pending.get(r.custom_id)
            if not item: continue
            if r.result.type == 'succeeded':
                done[r.custom_id] = self._finish(r.custom_id, item['meta'], item['schema'], r.result.message, 0, batch=True)
            else:
                self._log(**item['meta'], status='error', batch=True, note=f'batch result {r.result.type}')
                done[r.custom_id] = Answer('error', note=f'batch result {r.result.type}', key=r.custom_id)
        self.pending = {k: v for k, v in self.pending.items() if k not in done}
        return done

    def summary(self):
        calls = getattr(self.store, 'calls', [])
        return dict(calls=len(calls), answered=sum(c.get('status') == 'answered' for c in calls),
                    cache_hits=sum(bool(c.get('cache_hit')) for c in calls), refused=sum(c.get('status') == 'refused' for c in calls),
                    invalid=sum(c.get('status') == 'invalid' for c in calls), errors=sum(c.get('status') == 'error' for c in calls),
                    tokens=self.tokens, cost_usd=round(self.cost, 4), pending=len(self.pending), by_stage=self.by_stage)
