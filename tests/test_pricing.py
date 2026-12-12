"""Per-model rates, MODEL_PRICES, and how unpriced and free models are counted."""
import pytest

from galago_kit import pricing, providers


def usage(model, provider='anthropic', **kw):
    return providers.Usage(provider, model, **kw)


def test_rates_per_model():
    p = pricing.Prices(spec='')
    # Opus 5.5: $4 in, $20 out, cache reads $0.20, writes 1.25x
    u = usage('claude-opus-5-5', input_tokens=1_000_000, output_tokens=100_000,
              cache_read_input_tokens=1_000_000, cache_creation_input_tokens=1_000_000)
    assert p.cost(u) == (pytest.approx(4 + 2 + 0.20 + 5), 'rate')
    # Sonnet 4.6 has no explicit cache-read rate: 0.1x input
    assert p.cost(usage('claude-sonnet-4-6', cache_read_input_tokens=1_000_000))[0] == \
        pytest.approx(0.30)
    # searches are priced per call
    assert p.cost(usage('claude-opus-5-5', searches=3))[0] == pytest.approx(0.03)


def test_built_in_table():
    """A changed rate should be a deliberate change here too: the bots' budgets depend on it."""
    assert {m: (r.input, r.output) for m, r in pricing.ANTHROPIC.items()} == {
        'claude-fable-5-2': (8.0, 40.0), 'claude-fable-5-1': (10.0, 50.0),
        'claude-fable-5': (10.0, 50.0), 'claude-opus-5-5': (4.0, 20.0),
        'claude-opus-5': (5.0, 25.0), 'claude-opus-4-8': (5.0, 25.0),
        'claude-opus-4-7': (5.0, 25.0), 'claude-opus-4-6': (5.0, 25.0),
        'claude-sonnet-5-5': (2.0, 10.0), 'claude-sonnet-5': (2.0, 10.0),
        'claude-sonnet-4-6': (3.0, 15.0), 'claude-haiku-5-5': (0.10, 0.50),
        'claude-haiku-4-5': (1.0, 5.0)}
    assert pricing.SEARCH_USD == {'anthropic': 0.01, 'openai': 0.01}


def test_haiku_long_prompts_cost_more():
    p = pricing.Prices(spec='')
    short = usage('claude-haiku-5-5', input_tokens=100_000, output_tokens=1_000_000)
    long = usage('claude-haiku-5-5', input_tokens=100_001, output_tokens=1_000_000)
    assert p.cost(short)[0] == pytest.approx(0.01 + 0.50)
    assert p.cost(long)[0] == pytest.approx(100_001 * 0.50 / 1e6 + 2.50)
    # cache reads count toward the long-prompt threshold
    cached = usage('claude-haiku-5-5', input_tokens=1, cache_read_input_tokens=100_000)
    assert p.cost(cached)[0] == pytest.approx((0.50 + 100_000 * 0.05) / 1e6)


def test_model_prices_setting():
    p = pricing.Prices(spec='my-model=1.25/10, other = 0.5/2/0.05/0.6')
    assert p.known('anthropic', 'my-model') and p.known('anthropic', 'claude-opus-5-5')
    assert p.rates['other'] == pricing.Rate(0.5, 2, 0.05, 0.6)
    u = usage('my-model', input_tokens=1_000_000, output_tokens=1_000_000)
    assert p.cost(u) == (pytest.approx(11.25), 'rate')
    # an override replaces a built-in rate
    assert pricing.Prices(spec='claude-opus-5-5=1/1').rates['claude-opus-5-5'].input == 1


def test_model_prices_from_the_environment(monkeypatch):
    monkeypatch.setenv('MODEL_PRICES', 'env-model=2/4')
    assert pricing.Prices().rate('env-model') == pricing.Rate(2, 4)
    assert pricing.Prices(spec='').rate('env-model') is None   # an explicit spec wins


@pytest.mark.parametrize('bad', ['nomodel', 'm=1', 'm=a/b', 'm=1/2/3/4/5', '=1/2', 'm=-1/2',
                                 '=ceiling', 'm=cheap'])
def test_bad_model_prices_are_refused(bad):
    with pytest.raises(ValueError, match='MODEL_PRICES'):
        pricing.parse(bad)


def test_empty_model_prices():
    assert pricing.parse('') == pricing.parse(None) == pricing.parse(' , ') == {}


def test_unknown_model_counts_at_the_ceiling(caplog):
    p = pricing.Prices(spec='')
    u = usage('claude-future-9', input_tokens=1_000_000)
    usd, how = p.cost(u)
    assert how == 'ceiling' and usd == pytest.approx(p.ceiling().input)
    assert usd >= max(r.input for r in p.rates.values())
    p.cost(u)
    assert caplog.text.count('no price for model claude-future-9') == 1
    assert not p.known('anthropic', 'claude-future-9')


def test_free_provider():
    p = pricing.Prices(spec='', free={'ollama'})
    assert p.known('ollama', 'llama-whatever')
    assert p.cost(usage('llama-whatever', 'ollama', input_tokens=10**9, searches=5)) == \
        (0.0, 'free')


def test_models_marked_ceiling_or_free():
    p = pricing.Prices(spec='odd-model=ceiling, lan-model=FREE, my-model=1/2')
    assert p.known('openai', 'odd-model') and p.known('openai-compatible', 'lan-model')
    assert p.rate('odd-model') is None and p.rate('my-model') == pricing.Rate(1, 2)
    assert p.ceiling().input == 10.0     # the keywords never become the ceiling
    u = usage('odd-model', 'openai', input_tokens=1_000_000)
    assert p.cost(u) == (pytest.approx(p.ceiling().input), 'ceiling')
    assert p.cost(usage('lan-model', 'openai-compatible', input_tokens=10**9)) == (0.0, 'free')
    # a model marked free on a hosted provider still pays for that provider's searches
    assert p.cost(usage('lan-model', 'openai', searches=2)) == (pytest.approx(0.02), 'free')
    assert pricing.Prices(spec='claude-opus-5-5=ceiling').rate('claude-opus-5-5') is None


def test_marked_ceiling_logs_no_warning(caplog):
    p = pricing.Prices(spec='odd-model=ceiling')
    p.cost(usage('odd-model', input_tokens=10))
    assert 'no price' not in caplog.text


def test_search_prices_per_provider():
    p = pricing.Prices(spec='gpt-x=1/8')
    assert p.cost(usage('gpt-x', 'openai', searches=3))[0] == pytest.approx(0.03)
    assert p.cost(usage('claude-opus-5-5', 'bedrock', searches=3))[0] == 0.0  # no search there


def test_bedrock_names_share_the_claude_rates():
    p = pricing.Prices(spec='')
    assert p.rate('anthropic.claude-opus-5-5') == p.rate('claude-opus-5-5')
    assert p.rate('global.anthropic.claude-opus-5-5') == p.rate('claude-opus-5-5')
    assert p.rate('us.anthropic.claude-sonnet-5-5') == p.rate('claude-sonnet-5-5')
    # an exact MODEL_PRICES entry wins, e.g. a regional endpoint's 10 percent extra
    p = pricing.Prices(spec='us.anthropic.claude-opus-5-5=4.4/22')
    assert p.rate('us.anthropic.claude-opus-5-5') == pricing.Rate(4.4, 22)
    assert p.rate('anthropic.claude-unknown') is None
