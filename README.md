# galago-kit

[![PyPI](https://img.shields.io/pypi/v/galago-kit?style=flat-square)](https://pypi.org/project/galago-kit/)
[![Python](https://img.shields.io/pypi/pyversions/galago-kit?style=flat-square)](https://pypi.org/project/galago-kit/)
[![CI](https://img.shields.io/github/actions/workflow/status/KC3BZU/galago-kit/ci.yml?style=flat-square&label=tests)](https://github.com/KC3BZU/galago-kit/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/github/license/KC3BZU/galago-kit?style=flat-square)](https://github.com/KC3BZU/galago-kit/blob/main/LICENSE)

**A tiny, dependency-free Python layer for calling Claude, Amazon Bedrock, OpenAI and local
models (Ollama, vLLM, LM Studio) through one interface, with per-model cost estimates for
daily budgets.**

It is the shared code of two self-hosted Telegram bots,
[plex-ratingguard](https://github.com/KC3BZU/plex-ratingguard) and
[telegram-network-doctor](https://github.com/KC3BZU/telegram-network-doctor), and is built for
the same kind of app: a small service that calls a model with tools, keeps its own approval
and policy logic, and must never overspend.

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

## At a glance

| | |
|---|---|
| Install | `pip install "galago-kit[anthropic]==0.1.0"` (extras: `anthropic`, `bedrock`, `openai`, `all`) |
| Python | 3.10 or newer; tested on every version from 3.10 to 3.15 |
| Dependencies | None. A provider's SDK is imported only when that provider is used. |
| Providers | `anthropic`, `bedrock`, `openai`, `openai-compatible`, `ollama` |
| Tests | Run offline with stand-ins for the SDKs: no SDK, network or credentials needed |
| Releases | Published to PyPI from GitHub Actions by a trusted publisher, with PyPI attestations; no API token in the repository |
| License | MIT |

## Is it the right fit?

Use galago-kit when you want a small, readable adapter you can audit in one sitting, with
tool calls, server-side web search (Claude and OpenAI), and cost accounting that errs high
rather than low.

Look elsewhere when you need:

- **One provider only.** Its official SDK (`anthropic`, `openai`) is simpler.
- **Dozens of providers, streaming, embeddings or a proxy server.** A larger gateway library
  covers far more ground; galago-kit deliberately stays small.
- **Agent frameworks** (memory, planning, chains). galago-kit only carries requests and
  normalizes what comes back.

## Install

```sh
pip install "galago-kit[anthropic]==0.1.0"     # Claude API
pip install "galago-kit[bedrock]==0.1.0"       # Claude in Amazon Bedrock
pip install "galago-kit[openai]==0.1.0"        # OpenAI, Ollama and other compatible servers
pip install "galago-kit[all]==0.1.0"
```

The package itself has no dependencies. Pin an exact version: a release can change built-in
rates, and your budgets depend on them.

## Use

This runs as pasted with `ANTHROPIC_API_KEY` set (a test in `tests/test_readme.py` runs it
against a stand-in client, so it stays correct):

```python
import os

from galago_kit import pricing, providers


def secret(name):             # env var, NAME_FILE or Docker secret; None when unset
    return os.environ.get(name)


llm = providers.make('anthropic', secret)          # or bedrock, openai, openai-compatible, ollama
prices = pricing.Prices(free={llm.name} if providers.free(llm) else ())

turn = llm.turn(model='claude-sonnet-5-5', system='Be brief.',
                messages=[{'role': 'user', 'text': 'Is the NAS up?'}], max_tokens=500)
print(turn.text)
for attempt in turn.attempts:                      # more than one after a server-side fallback
    usd, how = prices.cost(attempt)                # how: 'rate', 'ceiling' or 'free'
    print(f'{attempt.model}: ${usd:.4f} ({how})')
```

Every failure raises `providers.ProviderError`; check its `kind` to decide whether to retry
(`rate`, `unavailable`) or stop (`auth`, `bad_request`).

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
