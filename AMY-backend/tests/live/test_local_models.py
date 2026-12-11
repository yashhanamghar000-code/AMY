"""Real inference against the local models. Skipped unless AMY_LIVE_MODELS=1.

    AMY_LIVE_MODELS=1 python -m pytest -q tests/live      (PowerShell: $env:AMY_LIVE_MODELS="1")
"""

import os

import pytest

from scripts import check_local_ai

pytestmark = pytest.mark.skipif(os.environ.get("AMY_LIVE_MODELS") != "1", reason="set AMY_LIVE_MODELS=1")


async def test_content_model_returns_valid_json():
    data = await check_local_ai.check_text(check_local_ai.settings())
    assert data["headline"] and isinstance(data["points"], list)


async def test_image_model_creates_poster(tmp_path, monkeypatch):
    monkeypatch.setattr(check_local_ai, "OUT", tmp_path)
    path = await check_local_ai.check_image(check_local_ai.settings(), "Live check")
    assert path.read_bytes().startswith(b"\x89PNG")
