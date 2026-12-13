"""query_gpu_memory must work on any event loop (Windows' selector loop has no asyncio subprocesses)."""

import asyncio
import subprocess
from types import SimpleNamespace

import pytest

from app.ai import gpu_manager


@pytest.fixture
def smi(monkeypatch):
    monkeypatch.setattr(gpu_manager.shutil, "which", lambda name: "nvidia-smi")

    def no_asyncio_subprocess(*args, **kwargs):  # what Windows' SelectorEventLoop does
        raise NotImplementedError

    monkeypatch.setattr(asyncio, "create_subprocess_exec", no_asyncio_subprocess)
    return monkeypatch


def test_reads_memory_without_asyncio_subprocesses(smi):
    out = b"NVIDIA GeForce RTX 4060 Laptop GPU, 8188, 512\n"
    smi.setattr(gpu_manager.subprocess, "run", lambda *a, **k: SimpleNamespace(stdout=out))
    loop = asyncio.SelectorEventLoop()
    try:
        data = loop.run_until_complete(gpu_manager.query_gpu_memory())
    finally:
        loop.close()
    assert data == {"name": "NVIDIA GeForce RTX 4060 Laptop GPU", "total_mb": 8188, "used_mb": 512}


@pytest.mark.parametrize(
    "error", [subprocess.TimeoutExpired("nvidia-smi", 3), FileNotFoundError("gone"), PermissionError("no")]
)
def test_failures_return_none(smi, error):
    def boom(*a, **k):
        raise error

    smi.setattr(gpu_manager.subprocess, "run", boom)
    assert asyncio.run(gpu_manager.query_gpu_memory()) is None


def test_no_nvidia_smi_returns_none(monkeypatch):
    monkeypatch.setattr(gpu_manager.shutil, "which", lambda name: None)
    assert asyncio.run(gpu_manager.query_gpu_memory()) is None
