"""LLM helper - disabled (no API key required)."""


def chat(system: str, user: str, max_tokens: int = 400) -> str | None:  # noqa: ARG001
    """Always returns None - LLM calls are disabled."""
    return None
