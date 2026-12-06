import httpx
import pytest
from fastapi.testclient import TestClient

from finsight.api import app

client = TestClient(app)
API = "/api/py"


def _txns():
    a = client.get(f"{API}/sample").json()
    return [{k: t[k] for k in ("date", "description", "amount", "balance", "category")} for t in a["transactions"]]


def test_health_without_llm():
    body = client.get(f"{API}/health").json()
    assert body["status"] == "ok" and body["llm_enabled"] is False and body["llm_provider"] == "rules"


def test_health_reports_configured_llm(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key")
    body = client.get(f"{API}/health").json()
    assert body["llm_enabled"] is True and body["llm_provider"] == "anthropic"
    assert body["llm_model"].startswith("claude-")


def test_docs_available():
    assert client.get(f"{API}/openapi.json").status_code == 200


def test_categories():
    body = client.get(f"{API}/categories").json()
    assert "Food & Dining" in body["expense"] and "Salary" in body["income"]


def test_analyze_pdf(sample_pdf_bytes):
    r = client.post(f"{API}/analyze", files={"file": ("statement.pdf", sample_pdf_bytes, "application/pdf")})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["summary"]["total_income"] == 3000.0
    assert body["summary"]["total_expense"] == 997.49
    assert body["source"] == {"filename": "statement.pdf", "file_type": "pdf", "parser": "pdf-layout"}


def test_analyze_csv_with_currency_override():
    csv = b"Date,Description,Amount\n2023-01-01,Amazon,-1200\n2023-01-03,Salary,30000\n"
    r = client.post(f"{API}/analyze", files={"file": ("s.csv", csv, "text/csv")}, data={"currency": "usd"})
    assert r.status_code == 200
    assert r.json()["currency"] == "USD"


def test_analyze_sanitizes_filename():
    csv = b"Date,Description,Amount\n2023-01-01,Amazon,-1200\n"
    r = client.post(f"{API}/analyze", files={"file": ("../../etc/passwd.csv", csv, "text/csv")})
    assert r.json()["source"]["filename"] == "passwd.csv"


def test_analyze_parse_error_is_422():
    r = client.post(f"{API}/analyze", files={"file": ("s.csv", b"hello,world\n1,2\n", "text/csv")})
    assert r.status_code == 422
    assert "column headers" in r.json()["detail"]


def test_analyze_too_large(monkeypatch):
    monkeypatch.setenv("MAX_UPLOAD_MB", "0.001")  # ~1 KB
    r = client.post(f"{API}/analyze", files={"file": ("s.csv", b"x" * 2000, "text/csv")})
    assert r.status_code == 413


def test_sample_csv_download():
    r = client.get(f"{API}/sample.csv")
    assert r.status_code == 200 and r.headers["content-type"].startswith("text/csv")
    assert "Withdrawal Amt." in r.text


def test_reanalyze_with_edited_category():
    txns = _txns()
    target = next(t for t in txns if "SPOTIFY" in t["description"])
    target["category"] = "Education"
    body = client.post(f"{API}/reanalyze", json={"transactions": txns, "currency": "INR"}).json()
    assert any(c["category"] == "Education" for c in body["expense_categories"])


def test_reanalyze_validates_input():
    assert client.post(f"{API}/reanalyze", json={"transactions": []}).status_code == 422


def test_chat_rules_engine():
    r = client.post(f"{API}/chat", json={"question": "How much did I spend on food?", "transactions": _txns()})
    body = r.json()
    assert r.status_code == 200 and body["provider"] == "rules"
    assert "Food & Dining" in body["answer"] and "₹" in body["answer"]


@pytest.mark.parametrize("question, expected", [
    ("What are my biggest expenses?", "largest expenses"),
    ("Which subscriptions do I have?", "Netflix"),
    ("How much did I pay Swiggy?", "Swiggy"),
    ("How can I save more money?", "ideas"),
    ("What's my highest spending category?", "Rent & Housing"),
    ("Show my monthly trend", "| Month |"),
    ("hello", "Ask me things like"),
])
def test_chat_rules_intents(question, expected):
    body = client.post(f"{API}/chat", json={"question": question, "transactions": _txns()}).json()
    assert expected in body["answer"]


def _fake_post(captured, response_json, status=200):
    def fake(url, json=None, headers=None, timeout=None):
        captured.update(url=url, json=json, headers=headers)
        return httpx.Response(status, json=response_json, request=httpx.Request("POST", url))
    return fake


def test_chat_uses_anthropic_when_configured(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-test")
    captured = {}
    monkeypatch.setattr(httpx, "post", _fake_post(captured, {"content": [{"type": "text", "text": "You spent a lot."}]}))
    history = [{"role": "assistant", "content": "Hi!"}, {"role": "user", "content": "first"},
               {"role": "assistant", "content": "answer"}]
    body = client.post(f"{API}/chat", json={"question": "Food?", "transactions": _txns(), "history": history}).json()
    assert body == {"answer": "You spent a lot.", "provider": "anthropic:claude-sonnet-5-5", "note": None}
    assert captured["url"] == "https://api.anthropic.com/v1/messages"
    assert captured["headers"]["x-api-key"] == "sk-test"
    msgs = captured["json"]["messages"]
    assert [m["role"] for m in msgs] == ["user", "assistant", "user"]  # leading assistant turn dropped
    assert "STATEMENT DATA" in captured["json"]["system"] and "SWIGGY" in captured["json"]["system"]


def test_chat_uses_openai_compatible(monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "openai")
    monkeypatch.setenv("OPENAI_API_KEY", "gsk-test")
    monkeypatch.setenv("OPENAI_BASE_URL", "https://api.groq.com/openai/v1")
    monkeypatch.setenv("OPENAI_MODEL", "llama-3.3-70b-versatile")
    captured = {}
    monkeypatch.setattr(httpx, "post", _fake_post(captured, {"choices": [{"message": {"content": "Answer"}}]}))
    body = client.post(f"{API}/chat", json={"question": "Food?", "transactions": _txns()}).json()
    assert body["provider"] == "openai:llama-3.3-70b-versatile" and body["answer"] == "Answer"
    assert captured["url"] == "https://api.groq.com/openai/v1/chat/completions"
    assert captured["json"]["messages"][0]["role"] == "system"


def test_chat_falls_back_when_llm_fails(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "bad")
    monkeypatch.setattr(httpx, "post", _fake_post({}, {"error": {"message": "invalid x-api-key"}}, status=401))
    body = client.post(f"{API}/chat", json={"question": "How much did I spend on food?", "transactions": _txns()}).json()
    assert body["provider"] == "rules"
    assert "rejected the API key" in body["note"]
    assert "Food & Dining" in body["answer"]


def test_chat_validation():
    assert client.post(f"{API}/chat", json={"question": "", "transactions": _txns()}).status_code == 422
    assert client.post(f"{API}/chat", json={"question": "x" * 1001, "transactions": _txns()}).status_code == 422
