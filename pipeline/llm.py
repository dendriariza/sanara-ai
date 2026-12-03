"""Thin wrapper around the Anthropic API for the pipeline.

- Structured output via a single forced tool call (the model must return JSON matching our schema).
- Prompt caching on the static instruction block (taxonomy definitions are identical across thousands of calls).
- Token accounting returned on every call so runs can log cost.

- Batch mode (default on; LLM_BATCH=0 turns it off): callers hand the requests of a run to `prefetch` (or record them
  under `collecting()`), they go to the Message Batches API at half price, and `structured_call` then answers from those
  results. Anything a batch did not answer (errored, expired, a retry with a changed prompt) falls back to a live call.
  Results and in-flight batch ids are kept in llm_batch_results / llm_batches (db/026) when DATABASE_URL is set, so a run
  that is stopped can be started again without paying twice.

Model ids are read from env so they can be changed without a code change:
  MODEL_TRIAGE   (default claude-haiku-5-5)
  MODEL_EXTRACT  (default claude-sonnet-5-5)
Check current ids and pricing at https://docs.claude.com before a large run.
"""
import os, sys, json, time, hashlib, threading
from contextlib import contextmanager
import anthropic

MODEL_TRIAGE = os.environ.get("MODEL_TRIAGE") or "claude-haiku-5-5"
MODEL_EXTRACT = os.environ.get("MODEL_EXTRACT") or "claude-sonnet-5-5"

# USD per million tokens: (input, output). Cache write = 125% of input; cache read = 10% of input (5% on the 5.5 Sonnet/Opus).
# Batch requests are billed at 50% of all of these. Check list prices at https://docs.claude.com before a large run.
# Override with PRICE_<model-id-with-dashes-as-underscores>="in,out" if list prices change.
PRICES = {"claude-haiku-5-5": (1.0, 5.0), "claude-sonnet-5-5": (3.0, 15.0), "claude-opus-5-5": (15.0, 75.0)}


def price_of(model: str):
    env = os.environ.get("PRICE_" + model.replace("-", "_").upper())
    if env:
        a, b = env.split(","); return float(a), float(b)
    for k, v in PRICES.items():
        if model.startswith(k): return v
    return (3.0, 15.0)


CACHE_READ = {"claude-sonnet-5-5": 0.05, "claude-opus-5-5": 0.05}


def usage_cost(model: str, usage: dict) -> float:
    i, o = price_of(model)
    read = next((v for k, v in CACHE_READ.items() if model.startswith(k)), 0.1)
    full = (usage.get("input", 0) * i + usage.get("cache_read", 0) * i * read + usage.get("cache_write", 0) * i * 1.25
            + usage.get("output", 0) * o) / 1e6
    return full * (0.5 if usage.get("batch") else 1.0)


def add_cost(cur, run_id: str, model: str, usage: dict):
    cur.execute("update extraction_runs set cost_usd_est = coalesce(cost_usd_est, 0) + %s where run_id=%s", (usage_cost(model, usage), run_id))


_client = None
def client():
    global _client
    if _client is None:
        if not os.environ.get("ANTHROPIC_API_KEY"):
            raise SystemExit("ANTHROPIC_API_KEY not set")
        _client = anthropic.Anthropic()
    return _client


def _extract_json(text: str):
    """Fallback: pull the first JSON object out of free text."""
    start = text.find("{")
    if start < 0: return None
    depth = 0
    for i, ch in enumerate(text[start:], start):
        if ch == "{": depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                try: return json.loads(text[start:i + 1])
                except json.JSONDecodeError: return None
    return None


# ------------------------------------------------------------------------------------------------ batch layer
BATCH = (os.environ.get("LLM_BATCH") or "1") not in ("0", "false", "no")
POLL_SECONDS = int(os.environ.get("LLM_BATCH_POLL") or 30)
MAX_WAIT = int(os.environ.get("LLM_BATCH_MAX_WAIT") or 4 * 3600)      # stop waiting; unanswered requests go live
CHUNK_BYTES, CHUNK_N = 150_000_000, 5_000                                # well under the API's 256 MB / 100k per batch

_results = {}            # key -> {"content": [...], "stop_reason": str, "usage": {...}}
_rec = threading.local()
_store_ok = None


def _params(model, system_static, system_dynamic, user, tool_name, schema, max_tokens):
    instr = (f"\n\nRESPONSE FORMAT: call the `{tool_name}` tool exactly once with your result. "
             f"Do not answer in prose. If you cannot call the tool, reply with ONLY a JSON object matching the tool's input schema.")
    # the cache breakpoint sits on the static block; the per-pass frame (system_dynamic) follows it uncached
    system = [{"type": "text", "text": system_static + instr, "cache_control": {"type": "ephemeral"}}]
    if system_dynamic:
        system.append({"type": "text", "text": system_dynamic})
    tool = {"name": tool_name, "description": "Return the structured result.", "input_schema": schema}
    return {"model": model, "max_tokens": max_tokens, "system": system, "tools": [tool], "tool_choice": {"type": "auto"},
            "messages": [{"role": "user", "content": user}]}


def _key(params) -> str:
    return "r" + hashlib.sha256(json.dumps(params, sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:48]


def _store():
    """psycopg connection when the results tables exist, else None (memory only)."""
    global _store_ok
    if _store_ok is False or not os.environ.get("DATABASE_URL"): return None
    try:
        import psycopg
        c = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
        if _store_ok is None:
            c.execute("select 1 from llm_batch_results limit 1"); _store_ok = True
        return c
    except Exception as e:
        if _store_ok is None: print(f"[llm] batch results kept in memory only ({type(e).__name__}); apply db/026_llm_batch.sql to keep them", file=sys.stderr)
        _store_ok = False; return None


def _load_stored(keys):
    c = _store()
    if not c or not keys: return
    with c:
        for k, r in c.execute("select key, result from llm_batch_results where key = any(%s)", (list(keys),)):
            _results[k] = r


def _save(c, key, model, res):
    if c: c.execute("insert into llm_batch_results (key, model, result) values (%s,%s,%s) on conflict (key) do nothing",
                    (key, model, json.dumps(res)))


def _collect_batch(batch_id, c):
    n = 0
    for e in client().messages.batches.results(batch_id):
        if e.result.type != "succeeded": continue
        m = e.result.message
        res = {"content": [b.model_dump() for b in m.content], "stop_reason": m.stop_reason, "usage": _usage(m.usage, batch=True)}
        _results[e.custom_id] = res; _save(c, e.custom_id, m.model, res); n += 1
    if c: c.execute("update llm_batches set status='collected', collected_at=now() where batch_id=%s", (batch_id,))
    return n


def _wait(batch_ids, label):
    t0 = time.time(); c = _store(); left = set(batch_ids)
    while left:
        for b in list(left):
            st = client().messages.batches.retrieve(b)
            if st.processing_status == "ended":
                n = _collect_batch(b, c); left.discard(b)
                rc = st.request_counts
                print(f"[llm] {label}: batch {b} done — {n} answered, {rc.errored} errored, {rc.expired} expired, {rc.canceled} canceled "
                      f"({(time.time() - t0) / 60:.1f} min)", flush=True)
        if not left: break
        if time.time() - t0 > MAX_WAIT:
            print(f"[llm] {label}: stopped waiting after {MAX_WAIT // 60} min on {', '.join(left)}; the rest of the run calls live. "
                  f"Their answers are kept when they arrive only if the run is started again.", flush=True)
            break
        time.sleep(POLL_SECONDS)
    if c: c.close()


def prefetch(requests, label="batch", wait=True):
    """requests: list of (model, system_static, system_dynamic, user, tool_name, schema, max_tokens).
    Sends the ones not already answered as Message Batches and waits for them. No-op when batch mode is off.
    wait=False: submit and return the batch ids without waiting, so several documents' batches run side by side;
    call wait_for(ids) once all are submitted."""
    if not BATCH or not requests: return []
    todo = {}
    for r in requests:
        p = _params(*r); todo.setdefault(_key(p), p)
    _load_stored([k for k in todo if k not in _results])
    todo = {k: p for k, p in todo.items() if k not in _results}
    if not todo: print(f"[llm] {label}: all {len(requests)} requests already answered", flush=True); return []
    c = _store(); waiting = []
    if c:   # a batch still running from an earlier attempt that holds these requests: wait for it instead of resending
        # no `with c:` here: leaving a psycopg connection block closes the connection, and it is used again below
        for b, keys in c.execute("select batch_id, keys from llm_batches where status='submitted' and keys && %s", (list(todo),)).fetchall():
            waiting.append(b); todo = {k: p for k, p in todo.items() if k not in set(keys)}
    chunk, size, chunks = [], 0, []
    for k, p in todo.items():
        n = len(json.dumps(p))
        if chunk and (size + n > CHUNK_BYTES or len(chunk) >= CHUNK_N): chunks.append(chunk); chunk, size = [], 0
        chunk.append((k, p)); size += n
    if chunk: chunks.append(chunk)
    for ch in chunks:
        b = client().messages.batches.create(requests=[{"custom_id": k, "params": p} for k, p in ch])
        waiting.append(b.id)
        if c: c.execute("insert into llm_batches (batch_id, label, keys) values (%s,%s,%s)", (b.id, label, [k for k, _ in ch]))
        print(f"[llm] {label}: batch {b.id} submitted with {len(ch)} requests", flush=True)
    if c: c.close()
    if wait: _wait(waiting, label)
    return waiting


def wait_for(batch_ids, label="batches"):
    """Wait for batches submitted with prefetch(..., wait=False) and keep their answers."""
    if BATCH and batch_ids: _wait(list(dict.fromkeys(batch_ids)), label)


@contextmanager
def collecting():
    """Within this block structured_call records its request and returns ({}, {}) without calling the API.
    Use it to dry-run a worker function and gather what it would send; then `prefetch(...)` the result."""
    _rec.items = []
    try: yield _rec.items
    finally: _rec.items = None


def _usage(u, batch=False):
    d = {"input": u.input_tokens, "output": u.output_tokens,
         "cache_read": getattr(u, "cache_read_input_tokens", 0) or 0, "cache_write": getattr(u, "cache_creation_input_tokens", 0) or 0}
    if batch: d["batch"] = True
    return d


def structured_call(model: str, system_static: str, system_dynamic: str, user: str, tool_name: str,
                    schema: dict, max_tokens: int = 1500, retries: int = 3):
    """Returns (parsed_json, usage_dict). Raises after retries.

    Structured output via a tool definition the model is instructed to call. Newer models reject a *forced*
    tool_choice, so we use tool_choice=auto plus an explicit instruction, and fall back to parsing a JSON
    object from the text if the model answers in prose. A batch answer for the identical request is used when there is one."""
    rec = getattr(_rec, "items", None)
    if rec is not None:
        rec.append((model, system_static, system_dynamic, user, tool_name, schema, max_tokens))
        return {}, {}
    last = None
    for attempt in range(retries):
        params = _params(model, system_static, system_dynamic, user, tool_name, schema, max_tokens)
        try:
            res = _results.get(_key(params)) if BATCH else None
            if res is None:
                resp = client().messages.create(**params)
                res = {"content": [b.model_dump() for b in resp.content], "stop_reason": resp.stop_reason, "usage": _usage(resp.usage)}
            usage = dict(res["usage"])
            text_parts = []
            for block in res["content"]:
                if block.get("type") == "tool_use" and block.get("name") == tool_name:
                    return block["input"], usage
                if block.get("type") == "text":
                    text_parts.append(block.get("text") or "")
            parsed = _extract_json("".join(text_parts))
            if parsed is not None:
                return parsed, usage
            kinds = [b.get("type") for b in res["content"]]
            print(f"[llm] empty structured response: stop_reason={res['stop_reason']} blocks={kinds} "
                  f"out_tokens={usage['output']} max_tokens={max_tokens} model={model}", file=sys.stderr)
            # retry once with a larger budget and a JSON-only user nudge (a new request, so it is called live)
            if attempt == 0:
                max_tokens = max_tokens * 4
                nudge = "\n\nReply with ONLY the JSON object. No prose."
                user = user + nudge if isinstance(user, str) else list(user) + [{"type": "text", "text": nudge}]
                continue
            last = RuntimeError(f"no tool_use block and no JSON in response (stop_reason={res['stop_reason']}, blocks={kinds})")
        except anthropic.RateLimitError as e:
            last = e; time.sleep(5 * (attempt + 1))
        except anthropic.APIStatusError as e:
            last = e
            if e.status_code >= 500: time.sleep(3 * (attempt + 1))
            else: raise
    raise last
