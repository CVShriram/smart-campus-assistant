"""Unit tests for the Groq adapter (no network: injected transports)."""

from __future__ import annotations

import json
import unittest

from ai.groq_client import GroqClient, GroqConfig, ProviderError

OK_BODY = json.dumps(
    {
        "id": "chatcmpl-test",
        "model": "openai/gpt-oss-20b",
        "choices": [{"message": {"role": "assistant", "content": '{"answer":"ok","citation_ids":[],"refusal":false}'}}],
        "usage": {"prompt_tokens": 100, "completion_tokens": 20, "total_tokens": 120},
    }
)


class RecordingTransport:
    def __init__(self, responses):
        self.responses = list(responses)
        self.calls = []

    def __call__(self, url, headers, payload, timeout):
        self.calls.append({"url": url, "headers": dict(headers), "payload": payload, "timeout": timeout})
        return self.responses.pop(0)


def config(**overrides):
    base = dict(
        api_key="unit-test-key",
        model="openai/gpt-oss-20b",
        timeout_s=2.0,
        total_budget_s=5.0,
        max_retries=1,
    )
    base.update(overrides)
    return GroqConfig(**base)


def client_with(responses, **cfg):
    sleep_calls = []
    sleep_fn = cfg.pop("sleep", lambda s: sleep_calls.append(s))
    transport = RecordingTransport(responses)
    return GroqClient(config(**cfg), transport=transport, sleep=sleep_fn), transport, sleep_calls


class GroqClientTests(unittest.TestCase):
    def test_missing_key_fails_fast_without_network(self):
        transport = RecordingTransport([(200, {}, OK_BODY)])
        client = GroqClient(GroqConfig(api_key=""), transport=transport)
        with self.assertRaises(ProviderError) as ctx:
            client.complete([{"role": "user", "content": "hi"}])
        self.assertEqual(ctx.exception.kind, "missing_key")
        self.assertEqual(transport.calls, [])

    def test_success_parses_usage_and_request_id(self):
        client, transport, _ = client_with([(200, {"x-request-id": "h-1"}, OK_BODY)])
        completion = client.complete([{"role": "user", "content": "hi"}])
        self.assertEqual(completion.usage["total"], 120)
        self.assertEqual(completion.request_id, "chatcmpl-test")
        self.assertEqual(completion.attempts, 1)
        self.assertEqual(transport.calls[0]["url"], "https://api.groq.com/openai/v1/chat/completions")
        self.assertIn("Authorization", transport.calls[0]["headers"])
        self.assertEqual(transport.calls[0]["payload"]["response_format"], {"type": "json_object"})
        self.assertNotIn("unit-test-key", json.dumps(transport.calls[0]["payload"]))

    def test_timeout_is_retried_once_then_raised(self):
        transport_calls = {"n": 0}

        def transport(url, headers, payload, timeout):
            transport_calls["n"] += 1
            raise TimeoutError("slow")

        client = GroqClient(config(), transport=transport)
        with self.assertRaises(ProviderError) as ctx:
            client.complete([{"role": "user", "content": "hi"}])
        self.assertEqual(ctx.exception.kind, "timeout")
        self.assertEqual(ctx.exception.attempts, 2)
        self.assertEqual(transport_calls["n"], 2)

    def test_429_with_long_retry_after_is_not_retried(self):
        client, transport, sleep_calls = client_with(
            [(429, {"retry-after": "30", "x-request-id": "r-429"}, json.dumps({"error": {"message": "slow down"}}))]
        )
        with self.assertRaises(ProviderError) as ctx:
            client.complete([{"role": "user", "content": "hi"}])
        self.assertEqual(ctx.exception.kind, "rate_limited")
        self.assertEqual(ctx.exception.retry_after_s, 30.0)
        self.assertEqual(len(transport.calls), 1)
        self.assertEqual(sleep_calls, [])

    def test_429_with_short_retry_after_is_retried(self):
        client, transport, sleep_calls = client_with(
            [
                (429, {"retry-after": "0.2"}, json.dumps({"error": {"message": "slow down"}})),
                (200, {}, OK_BODY),
            ]
        )
        completion = client.complete([{"role": "user", "content": "hi"}])
        self.assertEqual(completion.attempts, 2)
        self.assertEqual(len(transport.calls), 2)
        self.assertTrue(sleep_calls and sleep_calls[0] == 0.2)

    def test_5xx_is_retried(self):
        client, transport, _ = client_with([(503, {}, ""), (200, {}, OK_BODY)])
        completion = client.complete([{"role": "user", "content": "hi"}])
        self.assertEqual(completion.attempts, 2)
        self.assertEqual(len(transport.calls), 2)

    def test_response_format_rejection_is_retried_without_json_mode(self):
        rejection = json.dumps({"error": {"message": "response_format is not supported for this model"}})
        client, transport, _ = client_with([(400, {}, rejection), (200, {}, OK_BODY)])
        completion = client.complete([{"role": "user", "content": "hi"}])
        self.assertFalse(completion.json_mode)
        self.assertEqual(len(transport.calls), 2)
        self.assertIn("response_format", transport.calls[0]["payload"])
        self.assertNotIn("response_format", transport.calls[1]["payload"])

    def test_auth_error_is_not_retried(self):
        client, transport, _ = client_with([(401, {}, json.dumps({"error": {"message": "invalid key"}}))])
        with self.assertRaises(ProviderError) as ctx:
            client.complete([{"role": "user", "content": "hi"}])
        self.assertEqual(ctx.exception.kind, "auth_error")
        self.assertEqual(len(transport.calls), 1)

    def test_non_json_body_is_bad_response(self):
        client, _, _ = client_with([(200, {}, "<html>proxy error</html>")])
        with self.assertRaises(ProviderError) as ctx:
            client.complete([{"role": "user", "content": "hi"}])
        self.assertEqual(ctx.exception.kind, "bad_response")

    def test_budget_exhaustion_does_not_call_provider(self):
        client, transport, _ = client_with([(200, {}, OK_BODY)])
        with self.assertRaises(ProviderError) as ctx:
            client.complete([{"role": "user", "content": "hi"}], deadline=-1.0)
        self.assertEqual(ctx.exception.kind, "budget_exhausted")
        self.assertEqual(transport.calls, [])


if __name__ == "__main__":
    unittest.main()
