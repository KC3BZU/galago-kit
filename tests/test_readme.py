"""The README's Use example runs as pasted (against a stand-in client), so the first thing a
reader or a coding agent copies keeps working."""
import os
import re

from galago_kit import providers
from helpers import FakeClient, resp, text

README = os.path.join(os.path.dirname(__file__), '..', 'README.md')


def use_example():
    body = open(README).read()
    section = body[body.index('## Use'):]
    return re.search(r'```python\n(.*?)```', section, re.S).group(1)


def test_readme_use_example_runs(monkeypatch, capsys):
    monkeypatch.setenv('ANTHROPIC_API_KEY', 'test-key')
    monkeypatch.delenv('MODEL_PRICES', raising=False)
    client = FakeClient(resp([text('Yes, it answered a ping a minute ago.')],
                             model='claude-sonnet-5-5'))
    real_make = providers.make

    def make(name, secret, **kw):
        llm = real_make(name, secret, **kw)
        llm.client = client
        return llm

    monkeypatch.setattr(providers, 'make', make)
    exec(compile(use_example(), 'README.md', 'exec'), {'__name__': 'readme'})

    out = capsys.readouterr().out
    assert 'Yes, it answered' in out
    assert re.search(r'claude-sonnet-5-5: \$\d+\.\d{4} \(rate\)', out)
    assert client.calls and client.calls[0]['model'] == 'claude-sonnet-5-5'
