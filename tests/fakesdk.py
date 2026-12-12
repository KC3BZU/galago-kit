"""Stand-ins for the anthropic and openai SDK modules, so the tests need neither installed and
don't change when either SDK changes. They copy only what galago-kit touches: the error class
names and hierarchy, and the client constructors."""
import types


def _errors(mod):
    class APIError(Exception):
        # Accepts the SDKs' own keyword arguments too (response=, body=, request=), so code
        # written against a real SDK can raise these.
        def __init__(self, message='Connection error.', status_code=None, *, response=None,
                     body=None, request=None):
            super().__init__(message)
            if status_code is None and response is not None:
                status_code = getattr(response, 'status_code', None)
            if status_code is not None:
                self.status_code = status_code

    class APIStatusError(APIError):
        pass

    class APIConnectionError(APIError):
        pass

    mod.APIError, mod.APIStatusError, mod.APIConnectionError = (
        APIError, APIStatusError, APIConnectionError)
    for name in ('AuthenticationError', 'PermissionDeniedError', 'RateLimitError',
                 'BadRequestError', 'NotFoundError', 'UnprocessableEntityError',
                 'InternalServerError'):
        setattr(mod, name, type(name, (APIStatusError,), {}))


class _Client:
    """Records how it was made; the tests never send a request through it."""
    def __init__(self, **kw):
        self.kw = kw


def anthropic_module():
    mod = types.ModuleType('anthropic')
    _errors(mod)
    mod.Anthropic = type('Anthropic', (_Client,), {})
    mod.AnthropicBedrockMantle = type('AnthropicBedrockMantle', (_Client,), {})
    return mod


def openai_module():
    mod = types.ModuleType('openai')
    _errors(mod)
    mod.OpenAI = type('OpenAI', (_Client,), {})
    return mod
