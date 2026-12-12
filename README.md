# galago-kit

Small shared pieces for self-hosted bots that call language models. It holds the code that
[plex-ratingguard](https://github.com/KC3BZU/plex-ratingguard),
[telegram-network-doctor](https://github.com/KC3BZU/telegram-network-doctor) and a homelab
genome chat each used to keep a copy of.

- **`galago_kit.providers`**: one interface over Claude (the Claude API and Amazon Bedrock),
  OpenAI (Responses API) and any OpenAI-compatible server (Ollama, vLLM, LM Studio, llama.cpp,
  OpenRouter). A conversation is a list of plain dicts, a call returns a `Turn`, and every
  failure is a `ProviderError` with a `kind` of `auth`, `rate`, `unavailable` or `bad_request`.
  Tools, approval, budgets and policy stay in your app.
- **`galago_kit.pricing`**: what a model attempt cost, for daily budgets. Built-in rates for
  current Claude models (also under their Bedrock names), `MODEL_PRICES` for anything else,
  and a clear rule for unpriced models: they are counted at the highest known rate, so a budget
  is never under-counted.

A galago is a bush baby.

## Install

```
pip install "galago-kit[anthropic]==0.1.0"     # Claude API
pip install "galago-kit[bedrock]==0.1.0"       # Claude in Amazon Bedrock
pip install "galago-kit[openai]==0.1.0"        # OpenAI, Ollama and other compatible servers
pip install "galago-kit[all]==0.1.0"
```

The package itself has no dependencies. Each provider's SDK is imported only when that
provider is used. Pin an exact version: a release can change built-in rates, and your budgets
depend on them.

## Use

```python
from galago_kit import pricing, providers

def secret(name):            # env var, NAME_FILE or Docker secret; None when unset
    return os.environ.get(name)

llm = providers.make('anthropic', secret)          # or bedrock, openai, openai-compatible, ollama
prices = pricing.Prices(free={llm.name} if providers.free(llm) else ())

turn = llm.turn(model='claude-sonnet-5-5', system='Be brief.',
                messages=[{'role': 'user', 'text': 'Is the NAS up?'}], max_tokens=500)
for attempt in turn.attempts:                      # more than one after a server-side fallback
    usd, how = prices.cost(attempt)                # how: 'rate', 'ceiling' or 'free'
```

Messages:

```
{'role': 'user', 'text': str}
{'role': 'assistant', 'text': str, 'tool_calls': [ToolCall], 'replay': <adapter-owned>}
{'role': 'tool_results', 'results': [ToolResult]}
```

Append a model turn with `turn.message()`, so the adapter's own record (`replay`) goes back
unchanged on the next call.

`MODEL_PRICES` (an environment variable, or `Prices(spec=...)`):

```
MODEL_PRICES="some-model=1.25/10,other=0.5/2/0.05,odd-model=ceiling,lan-model=free"
```

Each entry is input/output[/cache read[/cache write]] in USD per million tokens, `ceiling` for
a model you knowingly leave unpriced, or `free` for a server of your own that can't be told
apart from a hosted one.

## Moving an app over from its own copy

The modules keep their names, so an app that did `import providers` and `import pricing`
switches like this:

1. Check that the app's copy still matches: `python tools/check_parity.py path/to/app`. It
   compares the code and ignores docstrings and comments.
2. Add `galago-kit==X.Y.Z` to the app's requirements.
3. Replace `import providers` with `from galago_kit import providers` (and the same for
   `pricing`, and `from providers import ...` with `from galago_kit.providers import ...`),
   then delete the app's `providers.py` and `pricing.py`.

Nothing else changes: the classes, functions and environment variables are the same.

## Releases

Pushing a tag such as `v0.1.0` runs `.github/workflows/release.yml`, which checks that the tag
matches the version in `pyproject.toml`, runs the tests and publishes to PyPI through a trusted
publisher. No API token is stored in the repository.

## Tests

```
pip install -e ".[test]"
pytest
```

The tests run offline with stand-ins for the SDKs, so they need neither SDK installed nor any
credentials.

## License

MIT
