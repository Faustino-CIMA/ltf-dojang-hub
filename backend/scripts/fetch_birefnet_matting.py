"""Download the full BiRefNet matting weights and refuse a file that does not match."""

import hashlib
import http.client
import os
import sys
import time
import urllib.error
import urllib.request

URL = "https://huggingface.co/ZhengPeng7/BiRefNet-matting/resolve/main/model.safetensors"
SHA256 = "a9875de5b1e6c8eb5fdaa8c727a82927ce442cdc87ba3abee6a77e6fa46c25bb"
SIZE = 884878856
ATTEMPTS = 5
TIMEOUT = 60
CHUNK = 1024 * 1024


def sha256(path: str) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(CHUNK), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _transient(exc: BaseException) -> bool:
    if isinstance(exc, urllib.error.HTTPError):
        return exc.code == 429 or exc.code >= 500
    return isinstance(
        exc,
        (
            urllib.error.URLError,
            TimeoutError,
            http.client.IncompleteRead,
            ConnectionError,
        ),
    )


def _download(url: str, partial: str, opener=urllib.request.urlopen) -> None:
    request = urllib.request.Request(url)
    with opener(request, timeout=TIMEOUT) as response:
        with open(partial, "wb") as handle:
            while True:
                chunk = response.read(CHUNK)
                if not chunk:
                    break
                handle.write(chunk)


def fetch(dest_dir: str, *, opener=urllib.request.urlopen, sleeper=time.sleep) -> None:
    os.makedirs(dest_dir, exist_ok=True)
    dest = os.path.join(dest_dir, "model.safetensors")
    if os.path.isfile(dest) and os.path.getsize(dest) == SIZE and sha256(dest) == SHA256:
        return
    partial = dest + ".partial"
    last_error: BaseException | None = None
    for attempt in range(ATTEMPTS):
        if os.path.isfile(partial):
            os.remove(partial)
        try:
            _download(URL, partial, opener=opener)
            if os.path.getsize(partial) != SIZE or sha256(partial) != SHA256:
                raise ValueError("BiRefNet matting weights failed the size or SHA-256 check.")
            os.replace(partial, dest)
            return
        except Exception as exc:
            last_error = exc
            if os.path.isfile(partial):
                os.remove(partial)
            retryable = isinstance(exc, ValueError) or _transient(exc)
            if not retryable or attempt == ATTEMPTS - 1:
                break
            sleeper(2**attempt)
    if isinstance(last_error, ValueError):
        raise SystemExit(str(last_error)) from last_error
    raise SystemExit(f"BiRefNet matting weights could not be downloaded: {last_error}") from last_error


def main() -> None:
    dest_dir = sys.argv[1] if len(sys.argv) > 1 else "/opt/birefnet-matting"
    fetch(dest_dir)


if __name__ == "__main__":
    main()
