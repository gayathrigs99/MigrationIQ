"""Gemini client returning validated, structured output."""

from typing import TypeVar
import logging
from time import perf_counter

from google import genai
from google.genai import types
from pydantic import BaseModel, ValidationError

T = TypeVar("T", bound=BaseModel)
logger = logging.getLogger(__name__)


class LlmResponseError(RuntimeError):
    """The model returned nothing usable for the requested schema."""


class GeminiLlmService:
    def __init__(self, api_key: str, model: str) -> None:
        if not api_key or not model:
            raise ValueError("GEMINI_API_KEY and LLM_MODEL must be configured.")
        self._client = genai.Client(api_key=api_key)
        self._model = model

    def generate(self, prompt: str, schema: type[T]) -> T:
        started = perf_counter()
        logger.info("LLM request started: model=%s response_schema=%s", self._model, schema.__name__)
        try:
            response = self._client.models.generate_content(
                model=self._model,
                contents=prompt,
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                    response_schema=schema,
                    temperature=0.0,
                ),
            )
        except Exception:
            logger.exception("LLM request failed: model=%s elapsed_ms=%.1f", self._model, (perf_counter() - started) * 1000)
            raise
        if isinstance(response.parsed, schema):
            logger.info("LLM request completed: model=%s elapsed_ms=%.1f", self._model, (perf_counter() - started) * 1000)
            return response.parsed
        try:
            result = schema.model_validate_json(response.text or "")
            logger.info("LLM request completed: model=%s elapsed_ms=%.1f", self._model, (perf_counter() - started) * 1000)
            return result
        except ValidationError as error:
            logger.exception("LLM response validation failed: schema=%s", schema.__name__)
            raise LlmResponseError(f"Model output did not match {schema.__name__}.") from error
