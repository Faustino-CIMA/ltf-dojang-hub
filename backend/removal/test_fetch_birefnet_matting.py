import hashlib
import importlib.util
import io
import os
import tempfile
import urllib.error
from pathlib import Path
from unittest import TestCase


def _load():
    path = Path(__file__).resolve().parents[1] / "scripts" / "fetch_birefnet_matting.py"
    spec = importlib.util.spec_from_file_location("fetch_birefnet_matting", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


fetch = _load()


class _Response:
    def __init__(self, payload: bytes):
        self._buffer = io.BytesIO(payload)

    def read(self, size=-1):
        return self._buffer.read(size)

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


class FetchBirefnetMattingTests(TestCase):
    def setUp(self):
        self.payload = b"weights-ok"
        self.original = (fetch.SIZE, fetch.SHA256, fetch.ATTEMPTS)
        fetch.SIZE = len(self.payload)
        fetch.SHA256 = hashlib.sha256(self.payload).hexdigest()
        fetch.ATTEMPTS = 3

    def tearDown(self):
        fetch.SIZE, fetch.SHA256, fetch.ATTEMPTS = self.original

    def test_retries_a_gateway_timeout_then_saves_the_file(self):
        calls = {"count": 0}

        def opener(request, timeout=60):
            calls["count"] += 1
            self.assertEqual(timeout, 60)
            if calls["count"] == 1:
                raise urllib.error.HTTPError(fetch.URL, 504, "Gateway Time-out", hdrs=None, fp=None)
            return _Response(self.payload)

        with tempfile.TemporaryDirectory() as folder:
            fetch.fetch(folder, opener=opener, sleeper=lambda _seconds: None)
            saved = Path(folder) / "model.safetensors"
            self.assertEqual(saved.read_bytes(), self.payload)
            self.assertFalse((Path(folder) / "model.safetensors.partial").exists())
        self.assertEqual(calls["count"], 2)

    def test_rejects_a_size_mismatch_and_removes_the_partial_file(self):
        def opener(request, timeout=60):
            return _Response(b"short")

        with tempfile.TemporaryDirectory() as folder:
            with self.assertRaises(SystemExit):
                fetch.fetch(folder, opener=opener, sleeper=lambda _seconds: None)
            self.assertFalse((Path(folder) / "model.safetensors").exists())
            self.assertFalse((Path(folder) / "model.safetensors.partial").exists())

    def test_skips_download_when_the_saved_file_already_matches(self):
        def opener(request, timeout=60):
            raise AssertionError("download should be skipped")

        with tempfile.TemporaryDirectory() as folder:
            dest = Path(folder) / "model.safetensors"
            dest.write_bytes(self.payload)
            fetch.fetch(folder, opener=opener, sleeper=lambda _seconds: None)
            self.assertEqual(dest.read_bytes(), self.payload)
