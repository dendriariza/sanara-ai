"""Thin wrapper around the Anthropic API for the pipeline.

- Structured output via a single forced tool call (the model must return JSON matching our schema).
- Prompt caching on the static instruction block (taxonomy definitions are identical across thousands of calls).
- Token accounting returned on every call so runs can log cost.

Model ids are read from env so they can be changed without a code change:
  MODEL_TRIAGE   (default claude-haiku-5-5)
  MODEL_EXTRACT  (default claude-sonnet-5-5)
Check current ids and pricing at https://docs.claude.com before a large run.
"""
import os, json, time
import anthropic

MODEL_TRIAGE = os.environ.get("MODEL_TRIAGE") or "claude-haiku-5-5"
MODEL_EXTRACT = os.environ.get("MODEL_EXTRACT") or "claude-sonnet-5-5"

_client = None
def client():
    global _client
    if _client is None:
        if not os.environ.get("ANTHROPIC_API_KEY"):
            raise SystemExit("ANTHROPIC_API_KEY not set")
        _client = anthropic.Anthropic()
    return _client


def structured_call(model: str, system_static: str, system_dynamic: str, user: str, tool_name: str,
                    schema: dict, max_tokens: int = 1500, retries: int = 3):
    """Returns (parsed_json, usage_dict). Raises after retries."""
    system = [
        {"type": "text", "text": system_static, "cache_control": {"type": "ephemeral"}},
    ]
    if system_dynamic:
        system.append({"type": "text", "text": system_dynamic})
    tool = {"name": tool_name, "description": "Return the structured result.", "input_schema": schema}
    last = None
    for attempt in range(retries):
        try:
            resp = client().messages.create(
                model=model, max_tokens=max_tokens, system=system,
                tools=[tool], tool_choice={"type": "tool", "name": tool_name},
                messages=[{"role": "user", "content": user}],
            )
            for block in resp.content:
                if block.type == "tool_use" and block.name == tool_name:
                    u = resp.usage
                    usage = {
                        "input": u.input_tokens, "output": u.output_tokens,
                        "cache_read": getattr(u, "cache_read_input_tokens", 0) or 0,
                        "cache_write": getattr(u, "cache_creation_input_tokens", 0) or 0,
                    }
                    return block.input, usage
            last = RuntimeError("no tool_use block in response")
        except anthropic.RateLimitError as e:
            last = e; time.sleep(5 * (attempt + 1))
        except anthropic.APIStatusError as e:
            last = e
            if e.status_code >= 500: time.sleep(3 * (attempt + 1))
            else: raise
    raise last
