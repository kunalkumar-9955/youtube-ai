import time
import httpx
import logging
from typing import Any, Dict, List, Optional
from .base import BaseAIProvider

logger = logging.getLogger('tubepilot.ai_engine.ollama')

class OllamaProvider(BaseAIProvider):
    """
    Local Ollama Provider. Zero API cost, operates entirely on local hardware.
    """
    def __init__(
        self,
        base_url: str = "http://127.0.0.1:11434",
        model_name: str = "qwen2.5:3b",
        timeout: int = 120,
        max_retries: int = 2
    ):
        super().__init__(model_name=model_name, timeout=timeout, max_retries=max_retries)
        self.base_url = base_url.rstrip('/')

    def health_check(self) -> Dict[str, Any]:
        start = time.perf_counter()
        try:
            with httpx.Client(timeout=3.0) as client:
                res = client.get(f"{self.base_url}/api/tags")
                latency = round((time.perf_counter() - start) * 1000, 2)
                if res.status_code == 200:
                    models = [m.get('name') for m in res.json().get('models', [])]
                    model_loaded = any(self.model_name in m for m in models)
                    return {
                        'status': 'connected',
                        'provider': 'Ollama Local',
                        'latency_ms': latency,
                        'available_models': models,
                        'target_model': self.model_name,
                        'target_model_ready': model_loaded,
                    }
                return {
                    'status': 'degraded',
                    'error': f"HTTP {res.status_code}",
                    'latency_ms': latency
                }
        except Exception as e:
            return {
                'status': 'offline',
                'provider': 'Ollama Local',
                'error': str(e),
                'latency_ms': round((time.perf_counter() - start) * 1000, 2)
            }

    def generate(self, prompt: str, system_prompt: Optional[str] = None, **kwargs) -> Dict[str, Any]:
        url = f"{self.base_url}/api/generate"
        payload = {
            'model': self.model_name,
            'prompt': prompt,
            'stream': False,
            'options': {
                'temperature': kwargs.get('temperature', 0.35 if kwargs.get('format') == 'json' else 0.7),
                'num_predict': kwargs.get('max_tokens', 2000),
            }
        }
        if system_prompt:
            payload['system'] = system_prompt
        if kwargs.get('format') == 'json':
            payload['format'] = 'json'

        start = time.perf_counter()
        with httpx.Client(timeout=self.timeout) as client:
            res = client.post(url, json=payload)
            res.raise_for_status()
            data = res.json()
            latency = round((time.perf_counter() - start) * 1000, 2)
            eval_count = data.get('eval_count', 0)
            return {
                'text': data.get('response', ''),
                'model': self.model_name,
                'latency_ms': latency,
                'tokens_used': eval_count,
            }

    def chat(self, messages: List[Dict[str, str]], **kwargs) -> Dict[str, Any]:
        url = f"{self.base_url}/api/chat"
        payload = {
            'model': self.model_name,
            'messages': messages,
            'stream': False,
            'options': {
                'temperature': kwargs.get('temperature', 0.7),
            }
        }
        if kwargs.get('format') == 'json':
            payload['format'] = 'json'

        start = time.perf_counter()
        with httpx.Client(timeout=self.timeout) as client:
            res = client.post(url, json=payload)
            res.raise_for_status()
            data = res.json()
            latency = round((time.perf_counter() - start) * 1000, 2)
            return {
                'text': data.get('message', {}).get('content', ''),
                'model': self.model_name,
                'latency_ms': latency,
                'tokens_used': data.get('eval_count', 0),
            }

