"""Fake clients and canned responses, shaped like what the SDKs return."""
import json
from types import SimpleNamespace as NS


def text(t):
    return NS(type='text', text=t)


def tool_use(id, name, args):
    return NS(type='tool_use', id=id, name=name, input=args)


def resp(content, stop='end_turn', model=None, **usage):
    u = {'input_tokens': 100, 'output_tokens': 20, **usage}
    return NS(content=content, stop_reason=stop, model=model, usage=NS(**u))


class FakeClient:
    """An Anthropic client: records every create() call; answers from a list of responses (or
    raises them)."""
    def __init__(self, *responses):
        self.responses, self.calls = list(responses), []
        self.messages = NS(create=lambda **kw: self._create(False, kw))
        self.beta = NS(messages=NS(create=lambda **kw: self._create(True, kw)))
        self.models = NS(retrieve=self._retrieve)
        self.probe_error = None

    def _create(self, beta, kw):
        self.calls.append({'beta': beta, **kw})
        r = self.responses.pop(0)
        if isinstance(r, Exception):
            raise r
        return r

    def _retrieve(self, model):
        if self.probe_error:
            raise self.probe_error
        return NS(id=model)


def fake_openai(*responses):
    """An openai.OpenAI client: records every create() call (Responses or Chat Completions) and
    answers from a list of responses (or raises them)."""
    queue, calls = list(responses), []

    def create(**kw):
        calls.append(kw)
        r = queue.pop(0)
        if isinstance(r, Exception):
            raise r
        return r
    return NS(responses=NS(create=create), chat=NS(completions=NS(create=create)),
              models=NS(retrieve=lambda model: NS(id=model)), calls=calls)


def oa_resp(output, model='gpt-x', status='completed', incomplete=None, cached=0, inp=100, out=20):
    return NS(output=output, model=model, status=status,
              incomplete_details=NS(reason=incomplete) if incomplete else None,
              usage=NS(input_tokens=inp, output_tokens=out,
                       input_tokens_details=NS(cached_tokens=cached)))


def oa_text(t):
    return {'type': 'message', 'role': 'assistant', 'content': [{'type': 'output_text', 'text': t}]}


def oa_call(id, name, args):
    return {'type': 'function_call', 'call_id': id, 'name': name, 'arguments': json.dumps(args)}


def cc_resp(content=None, calls=(), finish='stop', model='llama-x', inp=100, out=20, cached=None):
    msg = NS(content=content, refusal=None, tool_calls=[
        NS(id=i, function=NS(name=n, arguments=json.dumps(a))) for i, n, a in calls] or None)
    details = NS(cached_tokens=cached) if cached is not None else None
    return NS(choices=[NS(message=msg, finish_reason=finish)], model=model,
              usage=NS(prompt_tokens=inp, completion_tokens=out, prompt_tokens_details=details))


def user(t='hi'):
    return [{'role': 'user', 'text': t}]
