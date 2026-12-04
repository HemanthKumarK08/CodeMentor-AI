"""
CodeMentor AI - FastAPI Application Shim
-----------------------------------------
This module re-exports `app` from `main.py` so that both of the following
standard startup commands succeed interchangeably:

  1. uvicorn main:app --reload
  2. uvicorn app.main:app --reload
"""
from main import app

__all__ = ["app"]
