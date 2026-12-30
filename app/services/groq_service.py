import json
import logging
import re
from typing import Any, TypeVar

from groq import Groq
from groq import APIConnectionError, APITimeoutError, RateLimitError
from pydantic import BaseModel, ValidationError

from app.core.config import settings

logger = logging.getLogger(__name__)

SchemaT = TypeVar("SchemaT", bound=BaseModel)


class GroqProviderError(RuntimeError):
    """Safe provider error with no credential or response details."""

    def __init__(self, code: str, message: str, retryable: bool) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.retryable = retryable


class GroqService:
    """Reusable, validated Groq chat-completion service."""

    def __init__(self, client: Any | None = None) -> None:
        if client is not None:
            self._client = client
            return

        if not settings.groq_api_key or not settings.groq_model:
            raise GroqProviderError(
                code="GROQ_NOT_CONFIGURED",
                message="The Groq service is not configured.",
                retryable=False,
            )

        self._client = Groq(api_key=settings.groq_api_key)

    @staticmethod
    def _extract_json_object(content: str) -> dict[str, Any]:
        """Extract one JSON object from normal or fenced model output."""
        stripped = content.strip()
        if not stripped:
            raise GroqProviderError(
                code="INVALID_GROQ_RESPONSE",
                message="Groq returned an empty response.",
                retryable=True,
            )

        candidates = [stripped]
        fence_match = re.search(
            r"```(?:json)?\s*(.*?)\s*```",
            stripped,
            flags=re.IGNORECASE | re.DOTALL,
        )
        if fence_match:
            candidates.insert(0, fence_match.group(1).strip())

        first_brace = stripped.find("{")
        last_brace = stripped.rfind("}")
        if first_brace >= 0 and last_brace > first_brace:
            candidates.insert(0, stripped[first_brace:last_brace + 1])

        for candidate in candidates:
            try:
                parsed = json.loads(candidate)
            except json.JSONDecodeError:
                continue
            if isinstance(parsed, dict):
                return parsed

        raise GroqProviderError(
            code="INVALID_GROQ_RESPONSE",
            message="Groq returned invalid structured data.",
            retryable=True,
        )

    def _request_json(self, system_prompt: str, user_prompt: str) -> dict[str, Any]:
        try:
            response = self._client.chat.completions.create(
                model=settings.groq_model,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
                response_format={"type": "json_object"},
                temperature=0,
                max_completion_tokens=8192,
                timeout=30,
            )
        except RateLimitError as exc:
            raise GroqProviderError(
                code="GROQ_RATE_LIMIT",
                message="Groq is temporarily rate-limited. Please retry.",
                retryable=True,
            ) from exc
        except (APITimeoutError, TimeoutError) as exc:
            raise GroqProviderError(
                code="GROQ_TIMEOUT",
                message="The Groq request timed out. Please retry.",
                retryable=True,
            ) from exc
        except APIConnectionError as exc:
            raise GroqProviderError(
                code="GROQ_UNAVAILABLE",
                message="The Groq service is temporarily unavailable.",
                retryable=True,
            ) from exc
        except Exception as exc:
            logger.error("Groq request failed: %s", type(exc).__name__)
            raise GroqProviderError(
                code="GROQ_REQUEST_FAILED",
                message="The Groq request failed. Please retry.",
                retryable=True,
            ) from exc

        content = response.choices[0].message.content if response.choices else None
        if not content:
            raise GroqProviderError(
                code="INVALID_GROQ_RESPONSE",
                message="Groq returned an empty response.",
                retryable=True,
            )

        return self._extract_json_object(content)

    def validated_request(
        self,
        schema: type[SchemaT],
        system_prompt: str,
        user_prompt: str,
    ) -> SchemaT:
        last_error: GroqProviderError | None = None
        for _ in range(2):
            try:
                payload = self._request_json(system_prompt, user_prompt)
                return schema.model_validate(payload)
            except ValidationError as exc:
                last_error = GroqProviderError(
                    code="INVALID_GROQ_RESPONSE",
                    message="Groq returned invalid structured data.",
                    retryable=True,
                )
                logger.warning("Groq response validation failed")
            except GroqProviderError as exc:
                if exc.code != "INVALID_GROQ_RESPONSE":
                    raise
                last_error = exc

        assert last_error is not None
        raise last_error
