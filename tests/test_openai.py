"""The OpenAI (Responses API) and OpenAI-compatible (Chat Completions) adapters."""
from types import SimpleNamespace as NS

import pytest

from galago_kit import providers
from helpers import cc_resp, fake_openai, oa_call, oa_resp, oa_text, user

P = providers


# ---------------------------------------------------------------- OpenAI (Responses)

def test_request_shape():
    c = fake_openai(oa_resp([oa_text('{"ok": true}')]))
    tool = P.ToolDef('lookup', 'Look up.', {'type': 'object'})
    P.OpenAIProvider(None, client=c).turn(
        model='gpt-x', system='sys', messages=user(), tools=[tool], max_tokens=99,
        effort='low', json_schema={'type': 'object'}, search=P.Search(['imdb.com'], max_uses=2))
    kw = c.calls[0]
    assert kw['store'] is False and kw['instructions'] == 'sys' and kw['max_output_tokens'] == 99
    assert kw['input'] == [{'role': 'user', 'content': 'hi'}]
    assert kw['tools'] == [
        {'type': 'web_search', 'filters': {'allowed_domains': ['imdb.com']}},
        {'type': 'function', 'name': 'lookup', 'description': 'Look up.',
         'parameters': {'type': 'object'}, 'strict': False}]
    assert kw['max_tool_calls'] == 2
    assert kw['reasoning'] == {'effort': 'low'}
    assert kw['include'] == ['reasoning.encrypted_content']
    assert kw['text'] == {'format': {'type': 'json_schema', 'name': 'answer',
                                     'schema': {'type': 'object'}, 'strict': True}}


def test_plain_request_has_no_extras():
    c = fake_openai(oa_resp([oa_text('hi')]))
    P.OpenAIProvider(None, client=c).turn(model='m', system='s', messages=user(), max_tokens=1)
    assert set(c.calls[0]) == {'model', 'instructions', 'input', 'max_output_tokens', 'store'}


def test_usage_splits_cached_input():
    t = P.OpenAIProvider(None, client=fake_openai()).normalize(
        oa_resp([{'type': 'web_search_call', 'id': 'w'}, oa_text('x')], cached=40), 'gpt-x')
    u = t.usage
    assert (u.provider, u.model, u.input_tokens, u.cache_read_input_tokens, u.output_tokens,
            u.searches) == ('openai', 'gpt-x', 60, 40, 20, 1)
    assert t.attempts == [u]


@pytest.mark.parametrize('r,finish', [
    (oa_resp([{'type': 'message', 'content': [{'type': 'refusal', 'refusal': 'no'}]}]), 'refusal'),
    (oa_resp([], status='incomplete', incomplete='max_output_tokens'), 'max_tokens'),
    (oa_resp([], status='incomplete', incomplete='content_filter'), 'refusal'),
    (oa_resp([oa_call('c', 'x', {})]), 'tool_calls'),
    (oa_resp([oa_text('x')]), 'end'),
])
def test_finish(r, finish):
    assert P.OpenAIProvider(None, client=fake_openai()).normalize(r, 'm').finish == finish


def test_tool_call_arguments():
    out = [oa_call('c1', 'lookup', {'q': 1}),
           {'type': 'function_call', 'call_id': 'c2', 'name': 'x', 'arguments': 'not json'}]
    t = P.OpenAIProvider(None, client=fake_openai()).normalize(oa_resp(out), 'm')
    assert t.tool_calls == [P.ToolCall('c1', 'lookup', {'q': 1}), P.ToolCall('c2', 'x', 'not json')]
    assert t.replay == out


def test_replay_drops_reasoning_it_cannot_resend():
    kept = {'type': 'reasoning', 'id': 'r2', 'summary': [], 'encrypted_content': 'x'}
    msgs = [{'role': 'user', 'text': 'q'},
            {'role': 'assistant', 'text': 'a', 'replay': [
                {'type': 'reasoning', 'id': 'r1', 'summary': []}, kept, oa_text('a')]}]
    out = P.OpenAIProvider._input(msgs)
    assert out[1:] == [kept, oa_text('a')]


def test_tool_results_round_trip():
    msgs = [{'role': 'user', 'text': 'q'},
            {'role': 'assistant', 'text': 'checking', 'replay': None,
             'tool_calls': [P.ToolCall('c1', 'lookup', {'q': 1})]},
            {'role': 'tool_results', 'results': [P.ToolResult('c1', 'gone', is_error=True)]}]
    out = P.OpenAIProvider._input(msgs)
    assert out[1] == {'role': 'assistant', 'content': 'checking'}
    assert out[2] == {'type': 'function_call', 'call_id': 'c1', 'name': 'lookup',
                      'arguments': '{"q": 1}'}
    assert out[3] == {'type': 'function_call_output', 'call_id': 'c1', 'output': 'Error: gone'}


def test_replay_items_are_dumped():
    item = NS(model_dump=lambda exclude_none, mode: {'type': 'message', 'dumped': True})
    t = P.OpenAIProvider(None, client=fake_openai()).normalize(oa_resp([item]), 'm')
    assert t.replay == [{'type': 'message', 'dumped': True}]


@pytest.mark.parametrize('name,status,kind', [
    ('AuthenticationError', 401, 'auth'), ('RateLimitError', 429, 'rate'),
    ('InternalServerError', 500, 'unavailable'), ('BadRequestError', 400, 'bad_request'),
])
def test_errors_are_normalized(openai, name, status, kind):
    c = fake_openai(getattr(openai, name)('nope', status_code=status))
    with pytest.raises(P.ProviderError) as e:
        P.OpenAIProvider(None, client=c).turn(model='m', system='s', messages=user(),
                                              max_tokens=10)
    assert e.value.kind == kind and e.value.status_code == status


def test_default_client():
    p = P.OpenAIProvider('key', base_url='https://example.test/v1', timeout=5)
    assert p.client.kw == {'api_key': 'key', 'base_url': 'https://example.test/v1',
                           'timeout': 5, 'max_retries': 3}


# ---------------------------------------------------------------- OpenAI-compatible / Ollama

def ollama(*responses):
    c = fake_openai(*responses)
    return P.OpenAICompatibleProvider(None, P.OLLAMA_URL, name='ollama', client=c), c


def test_compatible_request():
    p, c = ollama(cc_resp('{"ok": true}'))
    tool = P.ToolDef('submit', 'Answer.', {'type': 'object'}, strict=True)
    t = p.turn(model='qwen', system='sys', messages=user(), tools=[tool], max_tokens=10,
               effort='high', json_schema={'type': 'object'}, cache=True, fallback=True)
    kw = c.calls[0]
    assert kw['messages'] == [{'role': 'system', 'content': 'sys'},
                              {'role': 'user', 'content': 'hi'}]
    assert kw['tools'] == [{'type': 'function', 'function': {
        'name': 'submit', 'description': 'Answer.', 'parameters': {'type': 'object'},
        'strict': True}}]
    assert kw['response_format'] == {'type': 'json_schema', 'json_schema': {
        'name': 'answer', 'schema': {'type': 'object'}, 'strict': True}}
    assert set(kw) == {'model', 'messages', 'max_tokens', 'tools', 'response_format'}
    assert t.usage.provider == 'ollama' and t.text == '{"ok": true}'


def test_compatible_tool_messages():
    msgs = [{'role': 'user', 'text': 'q'},
            {'role': 'assistant', 'text': 'checking',
             'tool_calls': [P.ToolCall('c1', 'lookup', {'q': 1}), P.ToolCall('c2', 'raw', '{}')]},
            {'role': 'tool_results', 'results': [P.ToolResult('c1', 'ok'),
                                                 P.ToolResult('c2', 'bad', True)]}]
    out = P.OpenAICompatibleProvider._messages('sys', msgs)
    assert out[2]['tool_calls'] == [
        {'id': 'c1', 'type': 'function', 'function': {'name': 'lookup', 'arguments': '{"q": 1}'}},
        {'id': 'c2', 'type': 'function', 'function': {'name': 'raw', 'arguments': '{}'}}]
    assert out[3] == {'role': 'tool', 'tool_call_id': 'c1', 'content': 'ok'}
    assert out[4] == {'role': 'tool', 'tool_call_id': 'c2', 'content': 'Error: bad'}


def test_compatible_finish_mapping():
    p, _ = ollama()
    assert p.normalize(cc_resp('x', finish='length'), 'm').finish == 'max_tokens'
    assert p.normalize(cc_resp('x', finish='content_filter'), 'm').finish == 'refusal'
    assert p.normalize(cc_resp('x', finish='tool_calls'), 'm').finish == 'end'
    # some servers say "stop" alongside tool calls
    assert p.normalize(cc_resp(calls=[('c', 'x', {})], finish='stop'), 'm').finish == 'tool_calls'
    with pytest.raises(P.ProviderError):
        p.normalize(NS(choices=[], model='m', usage=None), 'm')


def test_compatible_usage_and_missing_call_ids():
    p, _ = ollama()
    r = cc_resp(calls=[(None, 'x', {})], cached=30)
    t = p.normalize(r, 'm')
    assert t.tool_calls == [P.ToolCall('call_0', 'x', {})]
    assert (t.usage.input_tokens, t.usage.cache_read_input_tokens) == (70, 30)
    assert t.replay is None


def test_compatible_refuses_search():
    p, _ = ollama()
    with pytest.raises(ValueError, match='no hosted web search'):
        p.turn(model='m', system='s', messages=[], max_tokens=1, search=P.Search(['imdb.com']))


def test_check_tools(openai):
    p, _ = ollama(cc_resp(calls=[('c', 'ping', {})]))
    assert p.check_tools('qwen') is None
    p, _ = ollama(cc_resp('I cannot call tools.'))
    assert 'without calling' in p.check_tools('tiny')
    p, _ = ollama(openai.BadRequestError('nope', status_code=400))
    assert 'refused a request with tools' in p.check_tools('tiny')
    p, _ = ollama(openai.InternalServerError('nope', status_code=500))
    with pytest.raises(P.ProviderError):
        p.check_tools('tiny')


def test_compatible_default_client():
    p = P.OpenAICompatibleProvider(None, 'http://vllm:8000/v1')
    assert p.client.kw == {'api_key': 'none', 'base_url': 'http://vllm:8000/v1',
                           'timeout': 300, 'max_retries': 2}
    assert p.name == 'openai-compatible'
