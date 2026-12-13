# Changelog

All notable changes to galago-kit. Versions follow [semantic versioning](https://semver.org);
each release is a `vX.Y.Z` tag, published to [PyPI](https://pypi.org/project/galago-kit/).
A change to a built-in rate is listed here, since budgets depend on it.

## Unreleased

- Documentation and package metadata only; no code change. The README opens with what the
  package is for and when another tool fits better, and its usage example now runs as pasted
  (it was missing `import os`); a test keeps it that way. PyPI gets Python version and topic
  classifiers and links to the changelog and issues. CI tests every Python from 3.10 to 3.15.

## 0.1.0 (2026-12-13)

- First version. `galago_kit.providers` and `galago_kit.pricing` are the modules that
  plex-ratingguard (at f7b4f7e), telegram-network-doctor (at 6a4fbdd) and the genome chat in
  homelab (at 2a92922) each kept a copy of. The code is unchanged; only the module docstrings
  now name galago-kit. `tools/check_parity.py` checks that a copy still matches.
