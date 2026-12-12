import os
import sys

import pytest

HERE = os.path.dirname(__file__)
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, '..', 'src'))

import fakesdk  # noqa: E402

# Installed before galago_kit is imported, so the provider module binds to the stand-ins even
# where a real SDK is installed.
sys.modules['anthropic'] = fakesdk.anthropic_module()
sys.modules['openai'] = fakesdk.openai_module()


@pytest.fixture
def anthropic():
    return sys.modules['anthropic']


@pytest.fixture
def openai():
    return sys.modules['openai']
