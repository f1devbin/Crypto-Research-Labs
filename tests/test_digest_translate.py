"""Digest translation: English must not survive; retry once, then fall back to the plain summary."""
import crl.llm.digest as D


def test_english_left_detects_survivors_but_not_tickers():
    assert D._english_left("Рынок показывает низкие затраты") == []
    assert D._english_left("BTC funding carry is +2.0 %") == ["carry", "is"]
    assert D._english_left("BTC USDT EVER GRAM H-020") == []


def test_translate_retries_on_english(monkeypatch):
    calls = []

    def fake(system, prompt, max_tokens):
        calls.append(prompt)
        if "Rewrite it entirely" in prompt:
            return "Рынок: BTC на 2.0 % выше."
        return "The market: BTC is up 2.0 %."

    monkeypatch.setattr(D.client, "complete", fake)
    text, bad = D._translate("ru", "The week: BTC is up 2.0 %.")
    assert bad is False and D._english_left(text) == []
    assert len(calls) == 2


def test_translate_flags_persistent_english(monkeypatch):
    monkeypatch.setattr(D.client, "complete", lambda s, p, m: "The market: BTC is up.")
    text, bad = D._translate("ru", "en text")
    assert bad is True


def test_main_falls_back_to_plain_summary(monkeypatch):
    def fake(system, prompt, max_tokens):
        if system == D.SYSTEM:
            return "The week.\n\n- BTC is up 2.0 %\n\nNothing changed."
        return "The market: BTC is up."  # English survives the retry too

    monkeypatch.setattr(D.client, "complete", fake)
    monkeypatch.setattr(D.client, "available", lambda: True)
    monkeypatch.setattr(D.client, "model_name", lambda: "fake")
    monkeypatch.setattr(D, "collect", lambda days=7: "BTC +2.0 % this week")
    monkeypatch.setattr(D, "alert", lambda *a, **k: None)
    monkeypatch.setattr(D, "alert_lang", lambda: "ru")
    monkeypatch.setattr(D, "job_summary", lambda *a, **k: None)
    monkeypatch.setattr(D, "plain_summary", lambda code: "Детерминированная русская сводка")
    written = {}
    monkeypatch.setattr(D, "write", lambda facts, texts, model, day, errors=None, warnings=None:
                        written.update(texts=texts, warnings=warnings or {}))
    assert D.main() == 0
    assert written["texts"]["ru"] == "Детерминированная русская сводка"
    assert "ru" in written["warnings"]
