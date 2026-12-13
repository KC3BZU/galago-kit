# AGENTS.md

Notes for coding agents (and people) working in this repository. Users of the package want
[README.md](README.md) instead.

## What this is

galago-kit is a small, dependency-free Python package: `galago_kit.providers` (one interface
over Claude, Amazon Bedrock, OpenAI and OpenAI-compatible servers) and `galago_kit.pricing`
(per-model cost estimates for daily budgets). plex-ratingguard and telegram-network-doctor
depend on it, pinned to an exact version.

## Layout

- `src/galago_kit/providers.py`, `src/galago_kit/pricing.py`: the whole library.
- `tests/`: offline tests. `tests/fakesdk.py` stands in for the `anthropic` and `openai` SDKs,
  so no SDK, network or credentials are needed. `tests/test_readme.py` runs the README's
  usage example.
- `tools/check_parity.py`: compares an app's old copy of the modules with the package.
- `.github/workflows/ci.yml` (tests, Python 3.10 to 3.15) and `release.yml` (PyPI publish on a
  `v*` tag, through a trusted publisher).

## Commands

```sh
python -m venv .venv && . .venv/bin/activate
pip install -e ".[test]"
pytest -q
python tools/check_parity.py path/to/app    # an app's copy against the package
```

## Rules

- **No runtime dependencies.** Provider SDKs stay optional extras and are imported lazily.
- **Keep the public names stable** (`make`, `free`, `Turn`, `ToolDef`, `ToolCall`,
  `ToolResult`, `ProviderError`, `Prices`, `Rate`, `parse`) and the `MODEL_PRICES` format. The
  apps rely on them.
- **A built-in rate is behaviour.** Changing one in `pricing.py` changes users' budgets: add a
  CHANGELOG entry and say where the new rate came from. Unknown models must stay counted at
  the highest known rate, never at zero.
- **Tests stay offline.** Never call a real API in a test, and keep the README example runnable.
- **Version** lives in both `pyproject.toml` and `src/galago_kit/__init__.py`; a test checks
  they match.
- **Releases are the maintainer's.** Don't create tags or GitHub releases, and don't publish
  to PyPI.
