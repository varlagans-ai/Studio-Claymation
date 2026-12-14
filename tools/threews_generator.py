"""Generate a draft GLB through the free three.ws text-to-3D lane.

Requires a free three.ws account API key in THREE_WS_API_KEY.
The free draft lane creates one static subject; it does not rig characters.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urlparse
from urllib.request import Request, urlopen

BASE_URL = "https://three.ws"
MAX_PROMPT_LENGTH = 1000


class ThreeWSGenerationError(RuntimeError):
    """Raised when the remote 3D generation cannot produce a valid GLB."""


def validate_prompt(prompt: str) -> str:
    if not isinstance(prompt, str) or not prompt.strip():
        raise ThreeWSGenerationError("Prompt tidak boleh kosong.")
    prompt = prompt.strip()
    if len(prompt) > MAX_PROMPT_LENGTH:
        raise ThreeWSGenerationError(
            f"Prompt maksimal {MAX_PROMPT_LENGTH} karakter; diterima {len(prompt)}."
        )
    return prompt


def _request_json(url: str, method: str, api_key: str, payload=None, timeout=300):
    body = None if payload is None else json.dumps(payload).encode("utf-8")
    headers = {"Authorization": f"Bearer {api_key}", "Accept": "application/json"}
    if body is not None:
        headers["Content-Type"] = "application/json"
    request = Request(url, data=body, headers=headers, method=method)
    try:
        with urlopen(request, timeout=timeout) as response:
            return json.loads(response.read().decode("utf-8"))
    except HTTPError as exc:
        if exc.code == 401:
            raise ThreeWSGenerationError(
                "API key tidak valid atau akun three.ws belum terhubung (401)."
            ) from exc
        if exc.code == 429:
            raise ThreeWSGenerationError(
                "Kuota/jalur gratis three.ws sedang dibatasi (429). Coba lagi nanti."
            ) from exc
        detail = exc.read().decode("utf-8", errors="replace")[:500]
        raise ThreeWSGenerationError(f"three.ws HTTP {exc.code}: {detail}") from exc
    except URLError as exc:
        raise ThreeWSGenerationError(f"Koneksi ke three.ws gagal: {exc}") from exc


def generate_model(prompt: str, output_path: str | Path, api_key: str,
                  poll_timeout: int = 360, poll_interval_cap: int = 30) -> Path:
    prompt = validate_prompt(prompt)
    if not api_key or not api_key.strip():
        raise ThreeWSGenerationError(
            "THREE_WS_API_KEY belum diatur. Buat API key gratis di akun three.ws."
        )

    result = _request_json(
        f"{BASE_URL}/api/3d/generate", "POST", api_key.strip(),
        {"prompt": prompt}, timeout=300
    )
    job = result.get("job")
    if result.get("status") == "pending" and not job:
        raise ThreeWSGenerationError("three.ws mengembalikan job pending tanpa ID.")

    deadline = time.monotonic() + poll_timeout
    while result.get("status") == "pending" and time.monotonic() < deadline:
        try:
            delay = float(result.get("retryAfter") or 3)
        except (TypeError, ValueError):
            delay = 3
        time.sleep(min(max(delay, 1), poll_interval_cap))
        query = urlencode({"job": job, "title": prompt})
        result = _request_json(
            f"{BASE_URL}/api/3d/generate?{query}", "GET", api_key.strip(), timeout=60
        )

    if result.get("status") != "done" or not result.get("glbUrl"):
        raise ThreeWSGenerationError(
            result.get("error") or f"Generasi tidak selesai: {result.get('status')}"
        )

    glb_url = result["glbUrl"]
    parsed = urlparse(glb_url)
    allowed_host = bool(parsed.hostname) and (
        parsed.hostname == "three.ws"
        or parsed.hostname.endswith(".three.ws")
        or parsed.hostname.endswith(".r2.dev")
    )
    if parsed.scheme != "https" or not allowed_host:
        raise ThreeWSGenerationError("URL GLB harus HTTPS dari CDN three.ws atau object storage R2.")

    request = Request(glb_url, headers={"User-Agent": "Studio-Claymation/1.0"})
    try:
        with urlopen(request, timeout=120) as response:
            data = response.read()
    except (HTTPError, URLError) as exc:
        raise ThreeWSGenerationError(f"Gagal mengunduh GLB: {exc}") from exc

    if len(data) < 4 or data[:4] != b"glTF":
        raise ThreeWSGenerationError("File hasil unduhan bukan GLB yang valid.")
    destination = Path(output_path)
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_bytes(data)
    return destination


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Generate one static GLB using three.ws free draft lane.")
    parser.add_argument("--prompt", required=True, help="One subject, max 1000 characters.")
    parser.add_argument("--output", required=True, help="Destination .glb path.")
    args = parser.parse_args(argv)
    try:
        path = generate_model(args.prompt, args.output, os.environ.get("THREE_WS_API_KEY", ""))
    except ThreeWSGenerationError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2
    print(f"GLB_GENERATED: {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
