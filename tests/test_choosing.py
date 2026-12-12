"""Bedrock, choosing a provider by name, and which providers are free."""
import pytest

from galago_kit import providers
from helpers import FakeClient, fake_openai, resp, tool_use, user

P = providers


def secrets(**kv):
    return lambda n: kv.get(n)


def test_bedrock_request():
    c = FakeClient(resp([tool_use('t1', 'v', {})], stop='tool_use', model='anthropic.claude-opus-5-5'))
    p = P.BedrockProvider('us-east-1', client=c)
    t = p.turn(model='claude-opus-5-5', system='s', messages=user(), max_tokens=1, fallback=True,
               tools=[P.ToolDef('v', 'V', {})])
    kw = c.calls[0]
    assert kw['model'] == 'anthropic.claude-opus-5-5' and kw['beta'] is False
    assert 'fallbacks' not in kw and all('type' not in tool for tool in kw['tools'])
    assert t.usage.provider == 'bedrock' and t.model == 'anthropic.claude-opus-5-5'
    with pytest.raises(ValueError, match='no hosted web search'):
        p.turn(model='claude-opus-5-5', system='s', messages=[], max_tokens=1,
               search=P.Search(['imdb.com']))
    assert p.probe('claude-opus-5-5') is None


def test_bedrock_model_ids():
    assert P.BedrockProvider.model_id('claude-haiku-5-5') == 'anthropic.claude-haiku-5-5'
    assert P.BedrockProvider.model_id('anthropic.claude-x') == 'anthropic.claude-x'
    assert P.BedrockProvider.model_id('global.anthropic.claude-x') == 'global.anthropic.claude-x'


def test_bedrock_default_client():
    p = P.BedrockProvider('us-west-2', api_key='t')
    assert p.client.kw['aws_region'] == 'us-west-2' and p.client.kw['api_key'] == 't'
    assert p.fallbacks == ''


def test_make(monkeypatch):
    for k in ('AWS_REGION', 'AWS_DEFAULT_REGION', 'AWS_PROFILE', 'LLM_BASE_URL',
              'OPENAI_BASE_URL'):
        monkeypatch.delenv(k, raising=False)
    a = P.make('anthropic', secrets(ANTHROPIC_API_KEY='k'), timeout=60, fallbacks='')
    assert a.name == 'anthropic' and a.fallbacks == '' and a.client.kw['timeout'] == 60
    assert P.make('anthropic', secrets(LLM_API_KEY='k')).client.kw['api_key'] == 'k'
    with pytest.raises(ValueError, match='ANTHROPIC_API_KEY'):
        P.make('anthropic', secrets())
    with pytest.raises(ValueError, match='OPENAI_API_KEY'):
        P.make('openai', secrets())
    assert P.make('openai', secrets(LLM_API_KEY='k')).name == 'openai'
    with pytest.raises(ValueError, match='AWS_REGION'):
        P.make('bedrock', secrets())
    with pytest.raises(ValueError, match='LLM_BASE_URL'):
        P.make('openai-compatible', secrets())
    o = P.make('ollama', secrets())
    assert (o.name, o.base_url, o.client.kw['api_key']) == ('ollama', P.OLLAMA_URL, 'ollama')
    monkeypatch.setenv('AWS_DEFAULT_REGION', 'us-west-2')
    b = P.make('bedrock', secrets(AWS_ACCESS_KEY_ID='a', AWS_SECRET_ACCESS_KEY='s'))
    assert b.name == 'bedrock' and b.client.kw['aws_access_key'] == 'a'
    monkeypatch.setenv('LLM_BASE_URL', ' http://vllm:8000/v1 ')
    assert P.make('openai-compatible', secrets()).base_url == 'http://vllm:8000/v1'
    monkeypatch.setenv('OPENAI_BASE_URL', 'https://proxy.test/v1')
    assert P.make('openai', secrets(OPENAI_API_KEY='k')).client.kw['base_url'] == \
        'https://proxy.test/v1'
    with pytest.raises(ValueError, match='unknown provider'):
        P.make('gemini', secrets())
    assert P.NAMES == ('anthropic', 'bedrock', 'openai', 'openai-compatible', 'ollama')


@pytest.mark.parametrize('url,local', [
    ('http://ollama:11434/v1', True), ('http://localhost:8000/v1', True),
    ('http://127.0.0.1:8000/v1', True), ('http://[::1]:8000/v1', True),
    ('http://192.168.1.10:11434/v1', True), ('http://169.254.1.1/v1', True),
    ('http://gpu.lan:8000/v1', True), ('http://box.home.arpa/v1', True),
    ('https://openrouter.ai/api/v1', False), ('https://8.8.8.8/v1', False), ('', False),
    (None, False),
])
def test_is_local(url, local):
    assert P.is_local(url) is local


def test_free_providers():
    assert P.free(P.OpenAICompatibleProvider(None, P.OLLAMA_URL, name='ollama', client=fake_openai()))
    assert P.free(P.OpenAICompatibleProvider(None, 'http://vllm:8000/v1', client=fake_openai()))
    assert not P.free(P.OpenAICompatibleProvider(None, 'https://openrouter.ai/api/v1',
                                                 client=fake_openai()))
    assert not P.free(P.OpenAIProvider(None, client=fake_openai()))
    assert not P.free(P.AnthropicProvider(None, client=FakeClient()))
