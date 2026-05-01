"""Thin wrapper around the google-genai SDK.

All LLM calls go through `complete_json` or `complete_text`. That gives us
one place for retries, structured-output mode, and cost accounting. Direct
SDK use elsewhere is forbidden by AGENTS.md.
"""

from __future__ import annotations

import json
import logging
import os
import time
from dataclasses import dataclass, field
from typing import Any

from dotenv import load_dotenv
from google import genai
from google.genai import types as genai_types
from pydantic import BaseModel

from mcp_arena import McpArenaError

logger = logging.getLogger(__name__)

DEFAULT_MODEL = "gemini-3.1-pro-preview"
DEFAULT_MAX_TOKENS = 4000
DEFAULT_THINKING_BUDGET = 8192

_client: genai.Client | None = None


@dataclass
class CallStats:
    model: str
    prompt_tokens: int = 0
    output_tokens: int = 0
    thinking_tokens: int = 0
    elapsed_ms: int = 0


@dataclass
class Session:
    """Stats accumulator for one bench run."""

    calls: list[CallStats] = field(default_factory=list)

    def total_tokens(self) -> int:
        return sum(
            c.prompt_tokens + c.output_tokens + c.thinking_tokens for c in self.calls
        )

    def total_ms(self) -> int:
        return sum(c.elapsed_ms for c in self.calls)


def _ensure_client() -> genai.Client:
    global _client
    if _client is not None:
        return _client
    load_dotenv()
    key = os.environ.get("GEMINI_API_KEY")
    if not key:
        raise McpArenaError(
            "GEMINI_API_KEY is not set. Copy .env.example to .env and fill it in."
        )
    _client = genai.Client(api_key=key)
    return _client


def _model() -> str:
    return os.environ.get("MCP_ARENA_MODEL", DEFAULT_MODEL)


def _max_tokens() -> int:
    raw = os.environ.get("MCP_ARENA_MAX_TOKENS")
    return int(raw) if raw else DEFAULT_MAX_TOKENS


def _thinking_budget() -> int:
    raw = os.environ.get("MCP_ARENA_THINKING_BUDGET")
    return int(raw) if raw else DEFAULT_THINKING_BUDGET


def _build_config(
    response_schema: type[BaseModel] | None,
    temperature: float,
) -> genai_types.GenerateContentConfig:
    cfg_kwargs: dict[str, Any] = {
        "temperature": temperature,
        "max_output_tokens": _max_tokens(),
    }
    budget = _thinking_budget()
    if budget > 0:
        cfg_kwargs["thinking_config"] = genai_types.ThinkingConfig(
            thinking_budget=budget,
        )
    if response_schema is not None:
        cfg_kwargs["response_mime_type"] = "application/json"
        cfg_kwargs["response_schema"] = response_schema
    return genai_types.GenerateContentConfig(**cfg_kwargs)


def _record(
    session: Session | None,
    model: str,
    response: Any,
    started_at: float,
) -> None:
    if session is None:
        return
    usage = getattr(response, "usage_metadata", None)
    stats = CallStats(
        model=model,
        prompt_tokens=getattr(usage, "prompt_token_count", 0) or 0,
        output_tokens=getattr(usage, "candidates_token_count", 0) or 0,
        thinking_tokens=getattr(usage, "thoughts_token_count", 0) or 0,
        elapsed_ms=int((time.time() - started_at) * 1000),
    )
    session.calls.append(stats)


def complete_text(
    prompt: str,
    *,
    temperature: float = 0.0,
    session: Session | None = None,
    retries: int = 2,
) -> str:
    client = _ensure_client()
    model = _model()
    config = _build_config(response_schema=None, temperature=temperature)
    last_err: Exception | None = None
    for attempt in range(retries + 1):
        started = time.time()
        try:
            response = client.models.generate_content(
                model=model,
                contents=prompt,
                config=config,
            )
            _record(session, model, response, started)
            text = (response.text or "").strip()
            if not text:
                raise McpArenaError("LLM returned empty text")
            return text
        except Exception as exc:  # noqa: BLE001
            last_err = exc
            wait = 1.5 ** attempt
            logger.warning("LLM text call failed (attempt %d): %s", attempt + 1, exc)
            time.sleep(wait)
    raise McpArenaError(f"LLM text call failed after {retries + 1} attempts: {last_err}")


def complete_json(
    prompt: str,
    schema: type[BaseModel],
    *,
    temperature: float = 0.0,
    session: Session | None = None,
    retries: int = 2,
) -> BaseModel:
    client = _ensure_client()
    model = _model()
    config = _build_config(response_schema=schema, temperature=temperature)
    last_err: Exception | None = None
    for attempt in range(retries + 1):
        started = time.time()
        try:
            response = client.models.generate_content(
                model=model,
                contents=prompt,
                config=config,
            )
            _record(session, model, response, started)
            parsed = getattr(response, "parsed", None)
            if parsed is not None and isinstance(parsed, schema):
                return parsed
            raw = (response.text or "").strip()
            if not raw:
                raise McpArenaError("LLM returned empty JSON")
            data = json.loads(raw)
            return schema.model_validate(data)
        except Exception as exc:  # noqa: BLE001
            last_err = exc
            wait = 1.5 ** attempt
            logger.warning("LLM JSON call failed (attempt %d): %s", attempt + 1, exc)
            time.sleep(wait)
    raise McpArenaError(
        f"LLM JSON call failed after {retries + 1} attempts: {last_err}"
    )
