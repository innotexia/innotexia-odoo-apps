from unittest.mock import MagicMock, patch

import requests

from odoo.tests import BaseCase, tagged

from ..models.ai_adapters import ADAPTERS, AIProviderError

POST = "odoo.addons.innotexia_ai_fields.models.ai_adapters.requests.post"
CONFIG = {"api_key": "sk-test", "model": "test-model", "temperature": 0.3, "max_tokens": 100, "timeout": 5}


def _response(status, payload):
    response = MagicMock(status_code=status, text=str(payload))
    response.json.return_value = payload
    return response


@tagged("post_install", "-at_install", "innotexia")
class TestAdapters(BaseCase):
    def test_openai(self):
        adapter = ADAPTERS["openai"](CONFIG)
        url, headers, payload = adapter.build_request("sys", "hello")
        self.assertEqual(url, "https://api.openai.com/v1/chat/completions")
        self.assertEqual(headers["Authorization"], "Bearer sk-test")
        self.assertEqual(payload["messages"][0], {"role": "system", "content": "sys"})
        self.assertEqual(payload["max_completion_tokens"], 100)
        with patch(POST, return_value=_response(200, {
            "choices": [{"message": {"content": " Hi! "}}],
            "usage": {"prompt_tokens": 7, "completion_tokens": 2},
        })):
            result = adapter.generate("sys", "hello")
        self.assertEqual((result["text"], result["tokens_in"], result["tokens_out"]), ("Hi!", 7, 2))

    def test_anthropic(self):
        adapter = ADAPTERS["anthropic"](CONFIG)
        url, headers, payload = adapter.build_request("sys", "hello")
        self.assertEqual(url, "https://api.anthropic.com/v1/messages")
        self.assertEqual(headers["x-api-key"], "sk-test")
        self.assertEqual(headers["anthropic-version"], "2023-06-01")
        self.assertEqual(payload["system"], "sys")
        self.assertEqual(payload["messages"], [{"role": "user", "content": "hello"}])
        text, tin, tout = adapter.parse_response({
            "content": [{"type": "text", "text": "A"}, {"type": "text", "text": "B"}],
            "usage": {"input_tokens": 3, "output_tokens": 4},
        })
        self.assertEqual((text, tin, tout), ("AB", 3, 4))

    def test_gemini(self):
        adapter = ADAPTERS["gemini"](CONFIG)
        url, headers, payload = adapter.build_request("sys", "hello")
        self.assertEqual(url, "https://generativelanguage.googleapis.com/v1beta/models/test-model:generateContent")
        self.assertEqual(headers["x-goog-api-key"], "sk-test")
        self.assertEqual(payload["systemInstruction"]["parts"][0]["text"], "sys")
        self.assertEqual(payload["generationConfig"]["maxOutputTokens"], 100)
        text, tin, tout = adapter.parse_response({
            "candidates": [{"content": {"parts": [{"text": "Bonjour"}]}}],
            "usageMetadata": {"promptTokenCount": 5, "candidatesTokenCount": 1},
        })
        self.assertEqual((text, tin, tout), ("Bonjour", 5, 1))
        with self.assertRaisesRegex(AIProviderError, "SAFETY"):
            adapter.parse_response({"promptFeedback": {"blockReason": "SAFETY"}})

    def test_ollama_and_compatible(self):
        ollama = ADAPTERS["ollama"]({"model": "llama3.1"})
        url, headers, payload = ollama.build_request("s", "p")
        self.assertEqual(url, "http://localhost:11434/v1/chat/completions")
        self.assertNotIn("Authorization", headers)
        self.assertIn("max_tokens", payload)
        compatible = ADAPTERS["openai_compatible"]({"model": "m", "base_url": "https://gw.example.com/v1/"})
        self.assertEqual(compatible.build_request("s", "p")[0], "https://gw.example.com/v1/chat/completions")
        with patch(POST, return_value=_response(200, {"choices": [{"message": {"content": "ok"}}]})):
            self.assertEqual(ollama.generate("s", "p")["text"], "ok")  # no key needed

    def test_missing_key(self):
        with patch(POST) as post, self.assertRaisesRegex(AIProviderError, "API key"):
            ADAPTERS["openai"](dict(CONFIG, api_key=False)).generate("s", "p")
        post.assert_not_called()

    def test_http_errors(self):
        adapter = ADAPTERS["openai"](CONFIG)
        cases = [
            (401, {"error": {"message": "Incorrect API key"}}, "rejected the API key"),
            (429, {"error": {"message": "quota"}}, "rate limiting"),
            (500, {"error": "boom"}, "error 500: boom"),
        ]
        for status, payload, expected in cases:
            with self.subTest(status=status), patch(POST, return_value=_response(status, payload)):
                with self.assertRaisesRegex(AIProviderError, expected):
                    adapter.generate("s", "p")

    def test_network_errors(self):
        adapter = ADAPTERS["anthropic"](CONFIG)
        with patch(POST, side_effect=requests.Timeout()), self.assertRaisesRegex(AIProviderError, "5 seconds"):
            adapter.generate("s", "p")
        with patch(POST, side_effect=requests.ConnectionError("down")), \
                self.assertRaisesRegex(AIProviderError, "Could not reach"):
            adapter.generate("s", "p")

    def test_temperature_retry(self):
        adapter = ADAPTERS["openai"](CONFIG)
        first = _response(400, {"error": {"message": "Unsupported value: 'temperature'"}})
        second = _response(200, {"choices": [{"message": {"content": "done"}}]})
        with patch(POST, side_effect=[first, second]) as post:
            self.assertEqual(adapter.generate("s", "p")["text"], "done")
        self.assertIn("temperature", post.call_args_list[0].kwargs["json"])
        self.assertNotIn("temperature", post.call_args_list[1].kwargs["json"])

    def test_empty_answer(self):
        with patch(POST, return_value=_response(200, {"choices": [{"message": {"content": "  "}}]})):
            with self.assertRaisesRegex(AIProviderError, "empty"):
                ADAPTERS["openai"](CONFIG).generate("s", "p")

    def test_demo(self):
        with patch(POST) as post:
            result = ADAPTERS["demo"]({}).generate("Answer with HTML only", "Write about <b>ACME</b>")
        post.assert_not_called()
        self.assertIn("<p>", result["text"])
        self.assertNotIn("<b>", result["text"])
