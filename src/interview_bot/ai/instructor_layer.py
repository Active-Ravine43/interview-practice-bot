"""Instructor wrapper for structured LLM output with retry logic.

Pattern: ported from Everything-jae's instructor_layer.py.

Every LLM-powered operation uses this layer for structured extraction.
Returns None gracefully on failure — callers handle the degraded path.
"""

from __future__ import annotations

import logging
from typing import Any

import instructor
from openai import AsyncOpenAI
from pydantic import BaseModel, ValidationError

logger = logging.getLogger(__name__)


class InstructorLayer:
    """Wraps the instructor library for structured LLM extraction."""

    def __init__(self, client: AsyncOpenAI) -> None:
        self._client = instructor.patch(client)

    async def extract(
        self,
        schema: type[BaseModel],
        messages: list[dict[str, Any]],
        model: str,
        max_retries: int = 3,
    ) -> BaseModel | None:
        """Extract a Pydantic model from the LLM response.

        Retries on Pydantic ValidationError up to *max_retries* times.
        Returns None on any failure — the caller degrades gracefully.
        """
        for attempt in range(max_retries + 1):
            try:
                response = await self._client.chat.completions.create(
                    model=model,
                    messages=messages,
                    response_model=schema,
                )
                return response
            except ValidationError:
                if attempt < max_retries:
                    logger.debug(
                        "Instructor validation failed (attempt %d/%d), retrying...",
                        attempt + 1,
                        max_retries,
                    )
                    continue
                logger.warning("Instructor validation failed after %d attempts", max_retries)
                return None
            except Exception as exc:
                logger.warning("Instructor extraction failed: %s", exc)
                return None
        return None
