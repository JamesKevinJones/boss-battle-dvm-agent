"""Provider selection for auditor.audit. Run: python -m unittest discover tests"""

import os
import sys
import types
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import auditor  # noqa: E402


class OpenAICompatiblePath(unittest.TestCase):
    def test_llm_base_url_routes_to_chat_completions(self):
        calls = []

        def fake_post(url, headers, body):
            calls.append((url, headers, body))
            return {"choices": [{"message": {"content": "## No findings"}}]}

        env = {"LLM_BASE_URL": "http://localhost:11434/v1/", "LLM_API_KEY": "k", "LLM_MODEL": "qwen3:4b"}
        with mock.patch.dict(os.environ, env, clear=True), mock.patch.object(auditor, "_post_json", fake_post):
            report = auditor.audit("OP_1 OP_CHECKSIG")

        self.assertEqual(report, "## No findings")
        url, headers, body = calls[0]
        self.assertEqual(url, "http://localhost:11434/v1/chat/completions")
        self.assertEqual(headers["Authorization"], "Bearer k")
        self.assertEqual(body["model"], "qwen3:4b")
        self.assertEqual(body["messages"][0], {"role": "system", "content": auditor.SYSTEM_PROMPT})
        self.assertEqual(body["messages"][1], {"role": "user", "content": "OP_1 OP_CHECKSIG"})

    def test_keyless_local_endpoint_sends_no_auth_header(self):
        seen = {}

        def fake_post(url, headers, body):
            seen.update(headers)
            return {"choices": [{"message": {"content": "ok"}}]}

        with mock.patch.dict(os.environ, {"LLM_BASE_URL": "http://localhost:11434/v1"}, clear=True), \
                mock.patch.object(auditor, "_post_json", fake_post):
            auditor.audit("x")
        self.assertNotIn("Authorization", seen)


class NativeAnthropicPath(unittest.TestCase):
    def test_without_llm_base_url_uses_anthropic_sdk(self):
        block = types.SimpleNamespace(type="text", text="native report")
        client = mock.Mock()
        client.messages.create.return_value = types.SimpleNamespace(content=[block])
        fake_sdk = types.SimpleNamespace(Anthropic=mock.Mock(return_value=client))

        with mock.patch.dict(os.environ, {}, clear=True), mock.patch.dict(sys.modules, {"anthropic": fake_sdk}):
            self.assertEqual(auditor.audit("x"), "native report")
        self.assertEqual(client.messages.create.call_args.kwargs["system"], auditor.SYSTEM_PROMPT)


if __name__ == "__main__":
    unittest.main()
