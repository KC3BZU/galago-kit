"""The Claude API adapter: requests, responses, usage and errors. Offline, no credentials."""
from types import SimpleNamespace as NS

import pytest

from galago_kit import providers
from helpers import FakeClient, resp, text, tool_use, user

P = providers


def claude(*responses, **kw):
    c = FakeClient(*responses)
    return P.AnthropicProvider(None, client=c, **kw), c


# ---------------------------------------------------------------- requests

def test_plain_request():
    p, c = claude(resp([text('Hello.')]))
    t = p.turn(model='claude-sonnet-5-5', system='sys', messages=user(), max_tokens=50)
    assert c.calls == [{'beta': False, 'model': 'claude-sonnet-5-5', 'max_tokens': 50,
                        'system': 'sys', 'messages': [
                            {'role': 'user', 'content': [{'type': 'text', 'text': 'hi'}]}]}]
    assert (t.text, t.finish, t.model) == ('Hello.', 'end', 'claude-sonnet-5-5')


def test_search_fallback_effort_and_schema():
    verdict = P.ToolDef('submit_verdict', 'Answer.', {'type': 'object'}, strict=True)
    p, c = claude(resp([tool_use('t1', 'submit_verdict', {'v': 1})], stop='tool_use'))
    t = p.turn(model='claude-opus-5-5', system='s', messages=user(), tools=[verdict],
               max_tokens=10, effort='high', json_schema={'type': 'object'},
               search=P.Search(['imdb.com', 'commonsensemedia.org']), fallback=True)
    call = c.calls[0]
    assert call['beta'] and call['betas'] == [P.FALLBACK_BETA] and call['fallbacks'] == 'default'
    assert call['output_config'] == {'effort': 'high', 'format': {
        'type': 'json_schema', 'schema': {'type': 'object'}}}
    search, tool = call['tools']
    assert search == {'type': P.WEB_SEARCH_TOOL, 'name': 'web_search', 'max_uses': 3,
                      'allowed_domains': ['imdb.com', 'commonsensemedia.org']}
    assert tool == {'name': 'submit_verdict', 'description': 'Answer.',
                    'input_schema': {'type': 'object'}, 'strict': True}
    assert t.finish == 'tool_calls' and t.tool_calls == [P.ToolCall('t1', 'submit_verdict', {'v': 1})]


def test_caching_marks_the_last_tool_and_the_request():
    tools = [P.ToolDef('a', 'A', {}), P.ToolDef('b', 'B', {})]
    p, c = claude(resp([text('ok')]))
    p.turn(model='m', system='s', messages=user(), tools=tools, max_tokens=1, cache=True)
    call = c.calls[0]
    assert call['cache_control'] == {'type': 'ephemeral'}
    assert call['tools'][-1]['cache_control'] == {'type': 'ephemeral'}
    assert 'cache_control' not in call['tools'][0]


def test_haiku_gets_no_fallback():
    p, c = claude(resp([text('ok')]))
    p.turn(model='claude-haiku-5-5', system='s', messages=user(), max_tokens=1, fallback=True)
    assert c.calls[0]['beta'] is False and 'fallbacks' not in c.calls[0]


def test_fallback_off():
    p, c = claude(resp([text('ok')]), fallbacks='')
    p.turn(model='claude-opus-5-5', system='s', messages=user(), max_tokens=1, fallback=True)
    assert c.calls[0]['beta'] is False and 'fallbacks' not in c.calls[0]


def test_neutral_messages_to_anthropic():
    calls = [P.ToolCall('a', 'get_title', {'id': '1'}), P.ToolCall('b', 'search_library', {})]
    msgs = [{'role': 'user', 'text': 'hi'},
            {'role': 'assistant', 'text': 'Looking.', 'tool_calls': calls, 'replay': None},
            {'role': 'tool_results', 'results': [P.ToolResult('a', '{}'),
                                                 P.ToolResult('b', 'bad', True)]}]
    out = P.AnthropicProvider._messages(msgs)
    assert out[1] == {'role': 'assistant', 'content': [
        {'type': 'text', 'text': 'Looking.'},
        {'type': 'tool_use', 'id': 'a', 'name': 'get_title', 'input': {'id': '1'}},
        {'type': 'tool_use', 'id': 'b', 'name': 'search_library', 'input': {}}]}
    assert out[2]['content'] == [
        {'type': 'tool_result', 'tool_use_id': 'a', 'content': '{}'},
        {'type': 'tool_result', 'tool_use_id': 'b', 'content': 'bad', 'is_error': True}]
    with pytest.raises(ValueError, match='unknown message role'):
        P.AnthropicProvider._messages([{'role': 'system', 'text': 'x'}])


def test_paused_turn_is_sent_back_unchanged():
    paused = [text('Searching.'), NS(type='server_tool_use', id='s1', name='web_search', input={})]
    p, c = claude(resp(paused, stop='pause_turn'), resp([text('Done.')]))
    t = p.turn(model='m', system='s', messages=user(), max_tokens=1)
    assert t.finish == 'pause' and t.replay == paused
    p.turn(model='m', system='s', messages=user() + [t.message()], max_tokens=1)
    assert c.calls[1]['messages'][1] == {'role': 'assistant', 'content': paused}


# ---------------------------------------------------------------- responses and usage

@pytest.mark.parametrize('stop,finish', [
    ('end_turn', 'end'), ('stop_sequence', 'end'), ('max_tokens', 'max_tokens'),
    ('model_context_window_exceeded', 'max_tokens'), ('refusal', 'refusal'),
    ('pause_turn', 'pause'), ('something_new', 'end'),
])
def test_stop_reasons(stop, finish):
    p, _ = claude()
    assert p.normalize(resp([text('x')], stop=stop), 'm').finish == finish


def test_tool_use_stop_without_calls_ends():
    p, _ = claude()
    assert p.normalize(resp([text('done')], stop='tool_use'), 'm').finish == 'end'


def test_text_blocks_are_joined():
    p, _ = claude()
    t = p.normalize(resp([text('One.'), NS(type='server_tool_use'), text('Two. ')]), 'm')
    assert t.text == 'One.\n\nTwo.'


def test_usage_attempts_after_fallback():
    r = resp([text('ok')], model='claude-sonnet-5-5', input_tokens=412, output_tokens=264,
             iterations=[NS(type='message', model='claude-opus-5-5', input_tokens=535,
                            output_tokens=0),
                         NS(type='fallback_message', model='claude-sonnet-5-5',
                            input_tokens=412, output_tokens=264)],
             server_tool_use=NS(web_search_requests=2))
    t = claude()[0].normalize(r, 'claude-opus-5-5')
    assert t.model == 'claude-sonnet-5-5' and t.usage.model == 'claude-sonnet-5-5'
    assert t.usage.searches == 2 and t.usage.input_tokens == 412
    assert [(a.model, a.input_tokens, a.searches) for a in t.attempts] == [
        ('claude-opus-5-5', 535, 0), ('claude-sonnet-5-5', 412, 2)]


def test_single_attempt_without_iterations():
    t = claude()[0].normalize(resp([text('ok')], cache_read_input_tokens=7), 'claude-haiku-5-5')
    assert t.model == 'claude-haiku-5-5' and t.attempts == [t.usage] and t.finish == 'end'
    assert t.usage == P.Usage('anthropic', 'claude-haiku-5-5', 100, 20, 0, 7, 0)


def test_turn_message():
    t = claude()[0].normalize(resp([tool_use('a', 'x', {})], stop='tool_use'), 'm')
    assert t.message() == {'role': 'assistant', 'text': '', 'tool_calls': t.tool_calls,
                           'replay': t.replay}


# ---------------------------------------------------------------- errors

@pytest.mark.parametrize('name,status,kind', [
    ('AuthenticationError', 401, 'auth'), ('PermissionDeniedError', 403, 'auth'),
    ('RateLimitError', 429, 'rate'), ('BadRequestError', 400, 'bad_request'),
    ('NotFoundError', 404, 'bad_request'), ('UnprocessableEntityError', 422, 'bad_request'),
    ('InternalServerError', 500, 'unavailable'),
])
def test_errors_are_normalized(anthropic, name, status, kind):
    p, _ = claude(getattr(anthropic, name)('nope', status_code=status))
    with pytest.raises(P.ProviderError) as e:
        p.turn(model='m', system='s', messages=user(), max_tokens=10)
    assert e.value.kind == kind and e.value.type_name == name and e.value.status_code == status
    assert str(e.value).startswith(f'{name}: nope')


def test_connection_error_is_unavailable(anthropic):
    p, _ = claude(anthropic.APIConnectionError('down'))
    with pytest.raises(P.ProviderError) as e:
        p.turn(model='m', system='s', messages=user(), max_tokens=10)
    assert e.value.kind == 'unavailable' and e.value.status_code is None


def test_long_error_messages_are_cut(anthropic):
    p, _ = claude(anthropic.RateLimitError('x' * 500, status_code=429))
    with pytest.raises(P.ProviderError) as e:
        p.turn(model='m', system='s', messages=user(), max_tokens=10)
    assert len(str(e.value)) == len('RateLimitError: ') + 200


def test_non_sdk_errors_are_not_disguised():
    p, _ = claude(RuntimeError('a bug'))
    with pytest.raises(RuntimeError):
        p.turn(model='m', system='s', messages=user(), max_tokens=10)


def test_probe(anthropic):
    p, c = claude()
    p.probe('claude-opus-5-5')
    c.probe_error = anthropic.AuthenticationError('bad key', status_code=401)
    with pytest.raises(P.ProviderError) as e:
        p.probe('claude-opus-5-5')
    assert e.value.kind == 'auth'


def test_default_client_is_built_from_the_sdk():
    p = P.AnthropicProvider('key', timeout=30, max_retries=1)
    assert p.client.kw == {'api_key': 'key', 'max_retries': 1, 'timeout': 30}
    assert p.fallbacks == 'default'


def test_missing_sdk_is_named(monkeypatch):
    monkeypatch.setattr(P, 'anthropic', None)
    with pytest.raises(RuntimeError, match='anthropic package'):
        P.AnthropicProvider('key')
