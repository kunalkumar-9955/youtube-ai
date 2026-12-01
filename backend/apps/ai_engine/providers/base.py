import time
import json
import logging
import httpx
from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional, Type
from pydantic import BaseModel, ValidationError

logger = logging.getLogger('tubepilot.ai_engine')

class BaseAIProvider(ABC):
    """
    Abstract AI Provider enforcing modularity, resilience, and structured outputs.
    Guarantees ₹0 recurring costs by prioritizing local execution.
    """
    def __init__(self, model_name: str, timeout: int = 120, max_retries: int = 2):
        self.model_name = model_name
        self.timeout = timeout
        self.max_retries = max_retries

    @abstractmethod
    def health_check(self) -> Dict[str, Any]:
        """Verify provider availability and runtime latency."""
        pass

    @abstractmethod
    def generate(self, prompt: str, system_prompt: Optional[str] = None, **kwargs) -> Dict[str, Any]:
        """
        Generate text response.
        Returns dict with:
        - 'text': str
        - 'model': str
        - 'latency_ms': float
        - 'tokens_used': int
        """
        pass

    @abstractmethod
    def chat(self, messages: List[Dict[str, str]], **kwargs) -> Dict[str, Any]:
        """Chat completion."""
        pass

    def generate_structured(
        self,
        prompt: str,
        schema: Type[BaseModel],
        system_prompt: Optional[str] = None,
        **kwargs
    ) -> BaseModel:
        """
        Generates response and validates against a Pydantic schema.
        Includes automatic retry, prompt length guard, and JSON error correction.
        """
        MAX_PROMPT_CHARS = 24000
        if len(prompt) > MAX_PROMPT_CHARS:
            logger.warning("Prompt truncated from %d to %d chars to preserve context window.", len(prompt), MAX_PROMPT_CHARS)
            prompt = prompt[:MAX_PROMPT_CHARS] + "\n...[TRUNCATED TO PRESERVE CONTEXT WINDOW]"

        # Build compact JSON field specification including nested BaseModel shapes so 3B local
        # models populate exact object keys rather than echoing $defs schema metadata.
        def _describe_annotation(ann_obj) -> str:
            origin = getattr(ann_obj, '__origin__', None)
            args = getattr(ann_obj, '__args__', ())
            if origin is list and args:
                inner = args[0]
                if isinstance(inner, type) and issubclass(inner, BaseModel):
                    inner_keys = ", ".join(
                        f'"{k}": <{getattr(v.annotation, "__name__", str(v.annotation))}>'
                        for k, v in inner.model_fields.items()
                    )
                    return f"[{{ {inner_keys} }}]"
                return f"[{getattr(inner, '__name__', str(inner))}]"
            if isinstance(ann_obj, type) and issubclass(ann_obj, BaseModel):
                inner_keys = ", ".join(
                    f'"{k}": <{getattr(v.annotation, "__name__", str(v.annotation))}>'
                    for k, v in ann_obj.model_fields.items()
                )
                return f"{{ {inner_keys} }}"
            return f"<{getattr(ann_obj, '__name__', str(ann_obj)).replace('typing.', '')}>"

        field_lines = []
        for fname, finfo in schema.model_fields.items():
            shape = _describe_annotation(finfo.annotation)
            field_lines.append(f'  "{fname}": {shape}')
        compact_spec = "{\n" + ",\n".join(field_lines) + "\n}"

        system_instruction = (
            f"{system_prompt or ''}\n\n"
            f"IMPORTANT: Respond ONLY with a valid JSON data object (NOT a JSON schema) following this exact structure:\n"
            f"{compact_spec}\n"
            f"Schema class: {schema.__name__}. No markdown backticks, no prose."
        )

        last_error = None
        for attempt in range(1, self.max_retries + 2):
            try:
                start = time.perf_counter()
                raw_res = self.generate(
                    prompt=prompt,
                    system_prompt=system_instruction,
                    format='json',
                    **kwargs
                )
                text = raw_res.get('text', '').strip()

                # Clean markdown backticks if model wrapped JSON
                if text.startswith('```json'):
                    text = text[7:]
                elif text.startswith('```'):
                    text = text[3:]
                if text.endswith('```'):
                    text = text[:-3]
                text = text.strip()

                parsed_dict = json.loads(text)
                validated_obj = schema.model_validate(parsed_dict)
                duration = round((time.perf_counter() - start) * 1000, 2)
                logger.info("Structured generation succeeded on attempt %d (%dms)", attempt, duration)
                return validated_obj
            except (json.JSONDecodeError, ValidationError, httpx.RequestError) as e:
                last_error = e
                logger.warning("Attempt %d failed structured validation or request: %s", attempt, str(e))
                # Add error reflection to prompt on retry
                prompt = f"{prompt}\n\nPREVIOUS ERROR: {str(e)}. Please correct the JSON syntax to match the exact schema."

        raise ValueError(f"Failed to generate structured output after {self.max_retries + 1} attempts: {last_error}")

