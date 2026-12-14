import json

from openai import OpenAI

from .config import settings


class LLMNotConfiguredError(RuntimeError):
    pass


def _client_and_model():
    if settings.llm_provider == "deepseek":
        if not settings.deepseek_api_key:
            raise LLMNotConfiguredError(
                "DEEPSEEK_API_KEY is missing. Add it to the project .env file."
            )
        return (
            OpenAI(
                api_key=settings.deepseek_api_key,
                base_url=settings.deepseek_base_url,
                timeout=90,
                max_retries=2,
            ),
            settings.deepseek_model,
        )

    if settings.llm_provider == "openai_compatible":
        key = settings.llm_api_key or "ollama"
        return (
            OpenAI(
                api_key=key,
                base_url=settings.llm_base_url,
                timeout=120,
                max_retries=1,
            ),
            settings.llm_model,
        )

    raise LLMNotConfiguredError(f"Unsupported LLM_PROVIDER: {settings.llm_provider}")


def _extract_json(text: str) -> dict:
    if not text:
        raise ValueError("LLM returned an empty response")
    text = text.strip()
    if text.startswith("```"):
        text = text.split("\n", 1)[-1]
        text = text.removesuffix("```")
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        start, end = text.find("{"), text.rfind("}")
        if start >= 0 and end > start:
            return json.loads(text[start : end + 1])
        raise


def chat_json(system_prompt: str, user_prompt: str, max_tokens: int = 1200) -> dict:
    client, model = _client_and_model()
    response = client.chat.completions.create(
        model=model,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        response_format={"type": "json_object"},
        max_tokens=max_tokens,
        temperature=0.2,
    )
    content = response.choices[0].message.content
    return _extract_json(content)
