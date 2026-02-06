from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import List, Dict, Optional, Any, Union
import requests
import json
from django.conf import settings


@dataclass
class LLMConfig:
    provider: str
    base_url: str
    model: str
    api_key: Optional[str] = None


class BaseLLMProvider(ABC):
    def __init__(self, config: LLMConfig):
        self.config = config

    @abstractmethod
    def chat(self, messages: List[Dict[str, str]], temperature: float = 0.7) -> str:
        """
        Send a chat completion request.
        :param messages: List of messages usually in format [{'role': 'user', 'content': '...'}, ...]
        :param temperature: Sampling temperature
        :return: Content of the response
        """
        pass

    @abstractmethod
    def check_health(self) -> bool:
        """Check if the provider is reachable"""
        pass


class OpenAICompatibleProvider(BaseLLMProvider):
    """Generic provider for OpenAI-compatible APIs (Exo, Ollama, LocalAI, etc.)"""

    def chat(self, messages: List[Dict[str, str]], temperature: float = 0.7) -> str:
        url = f"{self.config.base_url.rstrip('/')}/chat/completions"
        headers = {
            "Content-Type": "application/json",
        }
        if self.config.api_key:
            headers["Authorization"] = f"Bearer {self.config.api_key}"

        payload = {
            "model": self.config.model,
            "messages": messages,
            "temperature": temperature,
            "stream": False,
        }

        try:
            print(f"DEBUG: sending LLM request to {url} with model {self.config.model}")
            response = requests.post(
                url, json=payload, headers=headers, timeout=60, stream=False
            )
            response.raise_for_status()
            data = response.json()
            content = data["choices"][0]["message"]["content"]
            print(f"DEBUG: received LLM response length: {len(content)}")
            return content
        except requests.exceptions.RequestException as e:
            print(f"DEBUG: LLM Request Error: {e}")
            raise Exception(f"LLM Provider Error: {str(e)}")

    def check_health(self) -> bool:
        # Simple health check often varies, but usually models endpoint works
        url = f"{self.config.base_url.rstrip('/')}/models"
        headers = {}
        if self.config.api_key:
            headers["Authorization"] = f"Bearer {self.config.api_key}"

        try:
            response = requests.get(url, headers=headers, timeout=5)
            # Some providers like typical OpenAI might not allow listing models without valid key,
            # but local ones usually do or return 200.
            return response.status_code == 200
        except:
            return False


class ExoProvider(OpenAICompatibleProvider):
    """Specific implementation for Exo if needed, currently shares structure with Generic"""

    pass


class OllamaProvider(OpenAICompatibleProvider):
    """Specific implementation for Ollama"""

    pass


class LLMFactory:
    _instance = None

    @classmethod
    def get_provider(cls) -> BaseLLMProvider:
        config_dict = getattr(settings, "LLM_CONFIG", {})
        provider_name = config_dict.get("PROVIDER", "exo").upper()

        provider_config = config_dict.get(provider_name, {})
        base_url = provider_config.get("BASE_URL", "http://localhost:52415/v1")
        model = provider_config.get("MODEL", "llama3.2-3b")
        api_key = provider_config.get("API_KEY")

        config = LLMConfig(
            provider=provider_name, base_url=base_url, model=model, api_key=api_key
        )

        if provider_name == "EXO":
            return ExoProvider(config)
        elif provider_name == "OLLAMA":
            return OllamaProvider(config)
        elif provider_name == "OPENAI":
            return OpenAICompatibleProvider(config)
        else:
            # Default fallback or error
            return ExoProvider(config)
