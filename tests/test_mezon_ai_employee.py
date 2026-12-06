"""Unit tests for the isolated MEZON AI service. Run: pytest -q tests/test_mezon_ai_employee.py"""
import os
from unittest.mock import patch

import pytest
from fastapi import HTTPException

from mezon_ai_employee import authenticate, health, ProductQuery


def test_health_calls_disabled():
    assert health()["live_calls"] is False


def test_auth_requires_configuration():
    with patch.dict(os.environ, {}, clear=True):
        with pytest.raises(HTTPException) as exc:
            authenticate("Bearer test")
    assert exc.value.status_code == 503


def test_auth_rejects_wrong_token():
    with patch.dict(os.environ, {"MEZON_AI_TOOL_TOKEN": "x" * 40,
                                  "MEZON_AI_STORE_ID": "store-a"}):
        with pytest.raises(HTTPException) as exc:
            authenticate("Bearer " + "y" * 40)
    assert exc.value.status_code == 401


def test_auth_uses_fixed_tenant():
    with patch.dict(os.environ, {"MEZON_AI_TOOL_TOKEN": "x" * 40,
                                  "MEZON_AI_STORE_ID": "store-a"}):
        assert authenticate("Bearer " + "x" * 40) == "store-a"


def test_query_min_length():
    from pydantic import ValidationError
    with pytest.raises(ValidationError):
        ProductQuery(query="x")
