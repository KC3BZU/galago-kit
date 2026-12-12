"""The package itself: version, and the parity check the bots use while they switch."""
import os
import re
import subprocess
import sys

import galago_kit

ROOT = os.path.join(os.path.dirname(__file__), '..')
CHECK = os.path.join(ROOT, 'tools', 'check_parity.py')
SRC = os.path.join(ROOT, 'src', 'galago_kit')


def test_version_matches_pyproject():
    with open(os.path.join(ROOT, 'pyproject.toml')) as f:
        assert re.search(r'^version = "([^"]+)"', f.read(), re.M).group(1) == galago_kit.__version__


def run(*dirs):
    return subprocess.run([sys.executable, '-I', CHECK, *dirs], capture_output=True, text=True)


def copy_app(tmp_path, docstring='"""An app\'s own copy."""\n'):
    app = tmp_path / 'app'
    app.mkdir()
    for name in ('providers.py', 'pricing.py'):
        body = open(os.path.join(SRC, name)).read()
        body = re.sub(r'\A""".*?"""\n', docstring.replace('\\', r'\\'), body, flags=re.S)
        (app / name).write_text('# Vendored copy\n' + body)
    return app


def test_parity_ignores_docstrings_and_comments(tmp_path):
    r = run(str(copy_app(tmp_path)))
    assert r.returncode == 0 and 'match galago-kit' in r.stdout


def test_parity_catches_a_changed_rate(tmp_path):
    app = copy_app(tmp_path)
    p = app / 'pricing.py'
    p.write_text(p.read_text().replace("Rate(4.0, 20.0, cache_read=0.20)",
                                       "Rate(4.0, 21.0, cache_read=0.20)"))
    r = run(str(app))
    assert r.returncode == 1 and 'pricing.py: differs' in r.stdout and '21.0' in r.stdout


def test_parity_reports_missing_files(tmp_path):
    app = copy_app(tmp_path)
    (app / 'pricing.py').unlink()
    r = run(str(app))
    assert r.returncode == 2 and 'pricing.py: missing' in r.stdout
    # a drifted file outranks a missing one
    p = app / 'providers.py'
    p.write_text(p.read_text().replace("OLLAMA_URL = 'http://ollama:11434/v1'",
                                       "OLLAMA_URL = 'http://ollama:11435/v1'"))
    assert run(str(app)).returncode == 1
