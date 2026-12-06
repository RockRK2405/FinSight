import os
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

SAMPLES = os.path.join(ROOT, "samples")


@pytest.fixture(autouse=True)
def _no_llm(monkeypatch):
    """Tests never call real LLM providers unless they opt in."""
    for var in ("LLM_PROVIDER", "LLM_API_KEY", "LLM_BASE_URL", "LLM_MODEL", "ANTHROPIC_API_KEY", "ANTHROPIC_MODEL",
                "OPENAI_API_KEY", "OPENAI_BASE_URL", "OPENAI_MODEL", "VERCEL"):
        monkeypatch.delenv(var, raising=False)


@pytest.fixture
def sample_pdf_bytes() -> bytes:
    with open(os.path.join(SAMPLES, "sample_statement.pdf"), "rb") as fh:
        return fh.read()


def make_pdf(pages: list[list[tuple[float, str, str]]]) -> bytes:
    """Build a PDF. Each page is a list of (y, text, align@x) rows: align is 'l:x' or 'r:x'."""
    reportlab = pytest.importorskip("reportlab")  # noqa: F841
    import io

    from reportlab.lib.pagesizes import A4
    from reportlab.pdfgen import canvas

    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=A4)
    c.setFont("Helvetica", 9)
    for page in pages:
        for y, text, where in page:
            align, x = where.split(":")
            if align == "r":
                c.drawRightString(float(x), y, text)
            else:
                c.drawString(float(x), y, text)
        c.showPage()
    c.save()
    return buf.getvalue()
