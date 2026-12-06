"""Vercel serverless entry point. Exposes the FastAPI app as `app`."""

import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from finsight.api import app  # noqa: E402

__all__ = ["app"]
