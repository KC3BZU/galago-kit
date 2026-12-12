"""galago-kit: small shared pieces for self-hosted LLM bots.

  galago_kit.providers  one interface over Claude (API and Amazon Bedrock), OpenAI and any
                        OpenAI-compatible server (Ollama, vLLM, LM Studio and others)
  galago_kit.pricing    what a model attempt cost, for daily budgets

Each module keeps the names the bots already use, so `from galago_kit import providers, pricing`
replaces `import providers, pricing` with no other change.
"""
__version__ = '0.1.0'
