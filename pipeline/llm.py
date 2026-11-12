"""Thin wrapper around the Anthropic API for the pipeline.

- Structured output via a single forced tool call (the model must return JSON matching our schema).
- Prompt caching on the static instruction block (taxonomy definitions are identical across thousands of calls).
- Token accounting returned on every call so runs can log cost.

Model ids are read from env so they can be changed without a code change:
  MODEL_TRIAGE   (default claude-haiku-5-5)
  MODEL_EXTRACT  (default claude-sonnet-5-5)
Check current ids and pricing at https://docs.claude.com before a large run.
"""
import os, sys, json, time
import anthropic

MODEL_TRIAGE = os.environ.get("MODEL_TRIAGE") or "claude-haiku-5-5"
MODEL_EXTRACT = os.environ.get("MODEL_EXTRACT") or "claude-sonnet-5-5"

# USD per million tokens: (input, output). Cache read = 10% of input, cache write = 125% of input.
# Override with PRICE_<model-id-with-dashes-as-underscores>="in,out" if list prices change.
PRICES = {"claude-haiku-5-5": (1.0, 5.0), "claude-sonnet-5-5": (3.0, 15.0), "claude-opus-5-5": (15.0, 75.0)}


def price_of(model: str):
    env = os.environ.get("PRICE_" + model.replace("-", "_").upper())
    if env:
        a, b = env.split(","); return float(a), float(b)
    for k, v in PRICES.items():
        if model.startswith(k): return v
    return (3.0, 15.0)


def usage_cost(model: str, usage: dict) -> float:
    i, o = price_of(model)
    return (usage.get("input", 0) * i + usage.get("cache_read", 0) * i * 0.1 + usage.get("cache_write", 0) * i * 1.25
            + usage.get("output", 0) * o) / 1e6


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


def structured_call(model: str, system_static: str, system_dynamic: str, user: str, tool_name: str,
                    schema: dict, max_tokens: int = 1500, retries: int = 3):
    """Returns (parsed_json, usage_dict). Raises after retries.

    Structured output via a tool definition the model is instructed to call. Newer models reject a *forced*
    tool_choice, so we use tool_choice=auto plus an explicit instruction, and fall back to parsing a JSON
    object from the text if the model answers in prose."""
    instr = (f"\n\nRESPONSE FORMAT: call the `{tool_name}` tool exactly once with your result. "
             f"Do not answer in prose. If you cannot call the tool, reply with ONLY a JSON object matching the tool's input schema.")
    system = [
        {"type": "text", "text": system_static + instr, "cache_control": {"type": "ephemeral"}},
    ]
    if system_dynamic:
        system.append({"type": "text", "text": system_dynamic})
    tool = {"name": tool_name, "description": "Return the structured result.", "input_schema": schema}
    last = None
    for attempt in range(retries):
        try:
            resp = client().messages.create(
                model=model, max_tokens=max_tokens, system=system,
                tools=[tool], tool_choice={"type": "auto"},
                messages=[{"role": "user", "content": user}],
            )
            u = resp.usage
            usage = {
                "input": u.input_tokens, "output": u.output_tokens,
                "cache_read": getattr(u, "cache_read_input_tokens", 0) or 0,
                "cache_write": getattr(u, "cache_creation_input_tokens", 0) or 0,
            }
            text_parts = []
            for block in resp.content:
                if block.type == "tool_use" and block.name == tool_name:
                    return block.input, usage
                if block.type == "text":
                    text_parts.append(block.text)
            parsed = _extract_json("".join(text_parts))
            if parsed is not None:
                return parsed, usage
            kinds = [b.type for b in resp.content]
            print(f"[llm] empty structured response: stop_reason={resp.stop_reason} blocks={kinds} "
                  f"out_tokens={u.output_tokens} max_tokens={max_tokens} model={model}", file=sys.stderr)
            # retry once with a larger budget and a JSON-only user nudge
            if attempt == 0:
                max_tokens = max_tokens * 4
                nudge = "\n\nReply with ONLY the JSON object. No prose."
                user = user + nudge if isinstance(user, str) else list(user) + [{"type": "text", "text": nudge}]
                continue
            last = RuntimeError(f"no tool_use block and no JSON in response (stop_reason={resp.stop_reason}, blocks={kinds})")
        except anthropic.RateLimitError as e:
            last = e; time.sleep(5 * (attempt + 1))
        except anthropic.APIStatusError as e:
            last = e
            if e.status_code >= 500: time.sleep(3 * (attempt + 1))
            else: raise
    raise last
