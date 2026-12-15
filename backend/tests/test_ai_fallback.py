"""
Regression tests for the Groq → Claude fallback in hf_service.

Prod outage Aug–Dec 2026: Groq removed the configured models (404
model_not_found) and the Claude fallback only fired on 429, so every AI
request failed. These tests pin the behaviour: ANY Groq failure falls back
to Claude, and Claude responses are read safely (thinking blocks, refusals).

Runs with pytest OR standalone:  python tests/test_ai_fallback.py
No network: Groq and Claude clients are replaced with fakes.
"""

import os
import sys
import asyncio
from types import SimpleNamespace

os.environ.setdefault("DEBUG", "false")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.services import hf_service  # noqa: E402


class FakeGroqError(Exception):
    def __init__(self, status_code: int, message: str):
        super().__init__(f"Error code: {status_code} - {message}")
        self.status_code = status_code


class FakeGroq:
    """Groq client that raises `error` or returns `reply` on every call."""

    def __init__(self, error: Exception | None = None, reply: str | None = None):
        self.calls = 0
        self._error = error
        self._reply = reply
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=self._create))

    def _create(self, **kwargs):
        self.calls += 1
        if self._error:
            raise self._error
        return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=self._reply))])


class FakeClaude:
    """Anthropic client returning a canned response or raising `error`."""

    def __init__(self, content=(), stop_reason="end_turn", error: Exception | None = None):
        self.calls = []
        self._error = error
        self._response = SimpleNamespace(content=list(content), stop_reason=stop_reason, stop_details=None)
        ns = SimpleNamespace(create=self._create)
        self.messages = ns
        self.beta = SimpleNamespace(messages=ns)

    async def _create(self, **kwargs):
        self.calls.append(kwargs)
        if self._error:
            raise self._error
        return self._response


def _text(t):
    return SimpleNamespace(type="text", text=t)


def _thinking():
    return SimpleNamespace(type="thinking", thinking="", signature="sig")


GROQ_404 = FakeGroqError(404, "The model `x` does not exist or you do not have access to it. model_not_found")
PHOTO_JSON = ('{"condition": "%s", "confidence": 0.8, "severity": "средняя", '
              '"description": "d", "recommendation": "r", "should_visit_vet": true}')


def _install(groq, claude, vision_primary="claude"):
    alerts = []
    hf_service._get_client = lambda: groq
    hf_service._get_claude_client = lambda: claude
    hf_service.send_alert = lambda **kw: alerts.append(kw)
    hf_service._groq_chat_limited_until = 0
    hf_service._groq_vision_limited_until = 0
    hf_service.get_settings().VISION_PRIMARY = vision_primary
    return alerts


def test_chat_falls_back_to_claude_when_groq_model_missing():
    groq = FakeGroq(GROQ_404)
    claude = FakeClaude([_thinking(), _text("Ответ Claude")])
    _install(groq, claude)

    reply = asyncio.run(hf_service.get_chat_response([{"role": "user", "content": "Кот чихает"}], "sys"))

    assert reply == "Ответ Claude"
    assert hf_service.last_provider == "claude"


def test_chat_skips_groq_after_hard_failure():
    groq = FakeGroq(GROQ_404)
    claude = FakeClaude([_text("ok")])
    _install(groq, claude)

    asyncio.run(hf_service.get_chat_response([{"role": "user", "content": "1"}], "sys"))
    asyncio.run(hf_service.get_chat_response([{"role": "user", "content": "2"}], "sys"))

    assert groq.calls == 1, f"Groq should be skipped while in cooldown, got {groq.calls} calls"
    assert len(claude.calls) == 2


def test_chat_claude_refusal_reports_all_providers_down():
    groq = FakeGroq(GROQ_404)
    claude = FakeClaude([], stop_reason="refusal")
    alerts = _install(groq, claude)

    try:
        asyncio.run(hf_service.get_chat_response([{"role": "user", "content": "x"}], "sys"))
    except hf_service.AllProvidersDownError:
        pass
    else:
        raise AssertionError("expected AllProvidersDownError on Claude refusal")
    assert any(a.get("error_type") == "all_providers_down" for a in alerts)


def test_photo_uses_claude_first_by_default():
    groq = FakeGroq(reply=PHOTO_JSON % "groq-диагноз")
    claude = FakeClaude([_thinking(), _text(PHOTO_JSON % "конъюнктивит")])
    _install(groq, claude)

    result = asyncio.run(hf_service.analyze_photo(b"\xff\xd8fakejpeg", "кошка"))

    assert result["condition"] == "конъюнктивит"
    assert hf_service.last_provider == "claude"
    assert groq.calls == 0, f"Groq must not be called when Claude succeeds, got {groq.calls} calls"


def test_photo_falls_back_to_groq_when_claude_fails():
    groq = FakeGroq(reply=PHOTO_JSON % "дерматит")
    claude = FakeClaude(error=RuntimeError("anthropic 529 overloaded"))
    _install(groq, claude)

    result = asyncio.run(hf_service.analyze_photo(b"\xff\xd8fakejpeg", "кошка"))

    assert result["condition"] == "дерматит"
    assert hf_service.last_provider == "groq"


def test_vision_both_providers_down_raises_all_providers_down():
    groq = FakeGroq(GROQ_404)
    claude = FakeClaude(error=RuntimeError("anthropic 529 overloaded"))
    alerts = _install(groq, claude)

    try:
        asyncio.run(hf_service.interpret_lab_results_image(b"\xff\xd8fakejpeg", "собака"))
    except hf_service.AllProvidersDownError:
        pass
    else:
        raise AssertionError("expected AllProvidersDownError when Claude and Groq both fail")
    assert any(a.get("error_type") == "all_providers_down" and a.get("feature") == "lab" for a in alerts)


def test_photo_groq_primary_falls_back_to_claude_without_retrying_hard_error():
    groq = FakeGroq(GROQ_404)
    claude = FakeClaude([_thinking(), _text(PHOTO_JSON % "конъюнктивит")])
    _install(groq, claude, vision_primary="groq")

    result = asyncio.run(hf_service.analyze_photo(b"\xff\xd8fakejpeg", "кошка"))

    assert result["condition"] == "конъюнктивит"
    assert hf_service.last_provider == "claude"
    assert groq.calls == 1, f"404 is not retryable, expected 1 Groq call, got {groq.calls}"


def test_lab_uses_claude_by_default():
    groq = FakeGroq(reply='{"summary": "groq"}')
    claude = FakeClaude([_text('{"kind":"lab","rows":[{"name":"HGB","value":"123"}],"extracted_text":"t","summary":"s"}')])
    _install(groq, claude)

    result = asyncio.run(hf_service.interpret_lab_results_image(b"\xff\xd8fakejpeg", "собака"))

    assert result["summary"] == "s"
    assert hf_service.last_provider == "claude"
    assert groq.calls == 0


def test_compare_only_explicit_same_row_intervals():
    from app.services.lab_values import read_rows
    rows = [{"name": "A", "value": v, "reference": ref} for v,ref in [
        ("5,50","5.50 – 19.5"),("19.5","5.5-19.5"),("6.8",""),("3","8-2"),
        ("<1","2-4"),("10","<9"),("1.2","1.21 - 5.3"),("6,02","1,5—6,01")]]
    values, outside = read_rows(rows, "ru")
    assert len(values) == 8 and len(outside) == 2
    assert "ниже" in outside[0] and "выше" in outside[1]
    assert read_rows([{"value":"10","name":"B"}], "en")[1] == []


def test_unrelated_lab_document_not_used_as_a_report():
    for text in ['{"kind":"other","summary":"list"}', 'not json', '{"kind":"lab","rows":[],"summary":"ok"}']:
        _install(FakeGroq(), FakeClaude([_text(text)]))
        assert asyncio.run(hf_service.interpret_lab_results_image(b"fake", "cat"))["unreadable"]


if __name__ == "__main__":
    failed = 0
    for name, fn in list(globals().items()):
        if name.startswith("test_") and callable(fn):
            try:
                fn()
                print(f"PASS {name}")
            except Exception as e:  # noqa: BLE001
                failed += 1
                print(f"FAIL {name}: {type(e).__name__}: {e}")
    sys.exit(1 if failed else 0)
