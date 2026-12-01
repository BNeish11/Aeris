from __future__ import annotations


def build_active_model(api_key: str, model_name: str):
    """Build a server-side Agents SDK model. Called only for an approved run.

    The OpenAI client uses max_retries=0 so provider-side retries cannot add
    unbounded model calls beyond the workflow's call cap.
    """
    from agents import OpenAIResponsesModel
    from openai import AsyncOpenAI

    client = AsyncOpenAI(api_key=api_key, max_retries=0)
    return OpenAIResponsesModel(model=model_name, openai_client=client)
