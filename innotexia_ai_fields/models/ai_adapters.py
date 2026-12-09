"""HTTP adapters for the supported AI providers.

Pure Python (no ORM): each adapter builds the HTTP request and parses the answer,
so every provider can be unit-tested without network access.
Only the `requests` library is used; no provider SDK is required.
"""
import json
import time

import requests



class AIProviderError(Exception):
    """Error raised by a provider, with a message that can be shown to users."""


class BaseAdapter:
    default_base_url = ""
    requires_key = True

    def __init__(self, config):
        # config: dict(base_url, api_key, model, temperature, max_tokens, timeout)
        self.config = config
        self.base_url = (config.get("base_url") or self.default_base_url).rstrip("/")

    # -- to implement -------------------------------------------------------
    def build_request(self, system, prompt, with_temperature=True):
        raise NotImplementedError

    def parse_response(self, data):
        """Return (text, tokens_in, tokens_out)."""
        raise NotImplementedError

    # -- shared -------------------------------------------------------------
    @staticmethod
    def extract_error(data):
        if isinstance(data, dict):
            err = data.get("error")
            if isinstance(err, dict):
                return err.get("message") or json.dumps(err)[:300]
            if isinstance(err, str):
                return err
            if data.get("message"):
                return str(data["message"])
        return ""

    def generate(self, system, prompt):
        """Call the provider. Return dict(text, tokens_in, tokens_out, duration_ms)."""
        if self.requires_key and not self.config.get("api_key"):
            raise AIProviderError("No API key is configured for this provider.")
        start = time.monotonic()
        data = self._post(system, prompt, with_temperature=True)
        text, tokens_in, tokens_out = self.parse_response(data)
        if not (text or "").strip():
            raise AIProviderError("The AI provider returned an empty answer.")
        return {
            "text": text.strip(),
            "tokens_in": tokens_in or 0,
            "tokens_out": tokens_out or 0,
            "duration_ms": int((time.monotonic() - start) * 1000),
        }

    def _post(self, system, prompt, with_temperature):
        url, headers, payload = self.build_request(system, prompt, with_temperature)
        timeout = self.config.get("timeout") or 60
        try:
            response = requests.post(url, headers=headers, json=payload, timeout=timeout)
        except requests.Timeout as error:
            raise AIProviderError(
                "The AI provider did not answer within %s seconds." % timeout
            ) from error
        except requests.RequestException as error:
            raise AIProviderError("Could not reach the AI provider: %s" % error) from error
        try:
            data = response.json()
        except ValueError:
            data = {}
        if response.status_code >= 400:
            message = self.extract_error(data) or response.text[:300]
            # Some models only accept their default temperature: retry once without it.
            if (
                with_temperature
                and response.status_code == 400
                and "temperature" in (message or "").lower()
            ):
                return self._post(system, prompt, with_temperature=False)
            if response.status_code in (401, 403):
                raise AIProviderError("The AI provider rejected the API key (%s)." % message)
            if response.status_code == 429:
                raise AIProviderError(
                    "The AI provider is rate limiting or out of quota (%s)." % message
                )
            raise AIProviderError(
                "The AI provider returned an error %s: %s" % (response.status_code, message)
            )
        return data


class OpenAIAdapter(BaseAdapter):
    """OpenAI Chat Completions API."""

    default_base_url = "https://api.openai.com/v1"
    token_param = "max_completion_tokens"

    def _headers(self):
        headers = {"Content-Type": "application/json"}
        if self.config.get("api_key"):
            headers["Authorization"] = "Bearer %s" % self.config["api_key"]
        return headers

    def build_request(self, system, prompt, with_temperature=True):
        payload = {
            "model": self.config["model"],
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": prompt},
            ],
            self.token_param: self.config.get("max_tokens") or 800,
        }
        if with_temperature:
            payload["temperature"] = self.config.get("temperature", 0.7)
        return self.base_url + "/chat/completions", self._headers(), payload

    def parse_response(self, data):
        try:
            text = data["choices"][0]["message"]["content"] or ""
        except (KeyError, IndexError, TypeError) as error:
            raise AIProviderError("Unexpected answer from the AI provider.") from error
        usage = data.get("usage") or {}
        return text, usage.get("prompt_tokens"), usage.get("completion_tokens")


class OpenAICompatibleAdapter(OpenAIAdapter):
    """Any OpenAI-compatible endpoint (LM Studio, vLLM, LiteLLM, OpenRouter...)."""

    default_base_url = ""
    requires_key = False
    token_param = "max_tokens"


class OllamaAdapter(OpenAICompatibleAdapter):
    """Ollama through its OpenAI-compatible endpoint (runs locally, no key)."""

    default_base_url = "http://localhost:11434/v1"


class AnthropicAdapter(BaseAdapter):
    """Anthropic Messages API."""

    default_base_url = "https://api.anthropic.com"
    api_version = "2023-06-01"

    def build_request(self, system, prompt, with_temperature=True):
        headers = {
            "Content-Type": "application/json",
            "x-api-key": self.config.get("api_key") or "",
            "anthropic-version": self.api_version,
        }
        payload = {
            "model": self.config["model"],
            "max_tokens": self.config.get("max_tokens") or 800,
            "system": system,
            "messages": [{"role": "user", "content": prompt}],
        }
        if with_temperature:
            payload["temperature"] = self.config.get("temperature", 0.7)
        return self.base_url + "/v1/messages", headers, payload

    def parse_response(self, data):
        blocks = data.get("content") if isinstance(data, dict) else None
        if not isinstance(blocks, list):
            raise AIProviderError("Unexpected answer from the AI provider.")
        text = "".join(b.get("text", "") for b in blocks if b.get("type") == "text")
        usage = data.get("usage") or {}
        return text, usage.get("input_tokens"), usage.get("output_tokens")


class GeminiAdapter(BaseAdapter):
    """Google Gemini generateContent API."""

    default_base_url = "https://generativelanguage.googleapis.com/v1beta"

    def build_request(self, system, prompt, with_temperature=True):
        headers = {
            "Content-Type": "application/json",
            "x-goog-api-key": self.config.get("api_key") or "",
        }
        generation = {"maxOutputTokens": self.config.get("max_tokens") or 800}
        if with_temperature:
            generation["temperature"] = self.config.get("temperature", 0.7)
        payload = {
            "systemInstruction": {"parts": [{"text": system}]},
            "contents": [{"role": "user", "parts": [{"text": prompt}]}],
            "generationConfig": generation,
        }
        url = "%s/models/%s:generateContent" % (self.base_url, self.config["model"])
        return url, headers, payload

    def parse_response(self, data):
        candidates = data.get("candidates") if isinstance(data, dict) else None
        if not candidates:
            reason = ((data or {}).get("promptFeedback") or {}).get("blockReason")
            if reason:
                raise AIProviderError("The AI provider blocked the request (%s)." % reason)
            raise AIProviderError("Unexpected answer from the AI provider.")
        parts = (candidates[0].get("content") or {}).get("parts") or []
        text = "".join(p.get("text", "") for p in parts)
        usage = data.get("usageMetadata") or {}
        return text, usage.get("promptTokenCount"), usage.get("candidatesTokenCount")


class DemoAdapter(BaseAdapter):
    """No AI, no network: returns a sample text. For demos and tests only."""

    requires_key = False

    def generate(self, system, prompt):
        first_line = next((line.strip() for line in prompt.splitlines() if line.strip()), "")
        if len(first_line) > 220:
            first_line = first_line[:220].rsplit(" ", 1)[0] + "…"
        html = "html" in (system or "").lower()
        sentence = (
            "This is a sample text generated by the Demo provider (no AI involved). "
            "Configure OpenAI, Gemini, Anthropic or Ollama to get real results."
        )
        if html:
            text = "<p><strong>Sample answer.</strong> %s</p><ul><li>Request: %s</li></ul>" % (
                sentence,
                first_line.replace("<", "&lt;").replace(">", "&gt;"),
            )
        else:
            text = "%s Request: %s" % (sentence, first_line)
        return {"text": text, "tokens_in": len(prompt.split()), "tokens_out": len(text.split()),
                "duration_ms": 1}


ADAPTERS = {
    "openai": OpenAIAdapter,
    "anthropic": AnthropicAdapter,
    "gemini": GeminiAdapter,
    "ollama": OllamaAdapter,
    "openai_compatible": OpenAICompatibleAdapter,
    "demo": DemoAdapter,
}
