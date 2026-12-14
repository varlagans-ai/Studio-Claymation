"""Rig a humanoid GLB through the free three.ws MCP Studio endpoint.

This stage adds a skeleton/skin weights; it does not create acting or motion clips.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlparse
from urllib.request import Request, urlopen

MCP_URL = "https://three.ws/api/mcp-studio"


class ThreeWSRigError(RuntimeError):
    pass


def _post_json(payload, timeout=300):
    request = Request(
        MCP_URL,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json", "Accept": "application/json"},
        method="POST",
    )
    try:
        with urlopen(request, timeout=timeout) as response:
            return json.loads(response.read().decode("utf-8"))
    except HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")[:500]
        raise ThreeWSRigError(f"three.ws rig HTTP {exc.code}: {detail}") from exc
    except URLError as exc:
        raise ThreeWSRigError(f"Koneksi ke three.ws rig gagal: {exc}") from exc


def _extract_rigged_url(response):
    if response.get("isError"):
        messages = response.get("content") or []
        detail = " ".join(item.get("text", "") for item in messages if isinstance(item, dict))
        raise ThreeWSRigError(detail or "three.ws menolak proses auto-rig.")
    candidates = [response, response.get("result", {})]
    for item in list(candidates):
        if isinstance(item, dict):
            candidates.append(item.get("structuredContent", {}))
            for block in item.get("content", []) or []:
                if isinstance(block, dict) and block.get("text"):
                    try:
                        candidates.append(json.loads(block["text"]))
                    except (TypeError, ValueError):
                        pass
    for item in candidates:
        if isinstance(item, dict):
            url = item.get("riggedGlbUrl") or item.get("rigged_glb_url")
            if url:
                return url
    raise ThreeWSRigError("Respons rig_mesh tidak membawa riggedGlbUrl.")


def rig_model(glb_url: str, output_path: str | Path) -> Path:
    parsed = urlparse(glb_url)
    if parsed.scheme != "https" or not parsed.hostname:
        raise ThreeWSRigError("Sumber model harus URL HTTPS publik.")
    response = _post_json({
        "jsonrpc": "2.0",
        "id": 1,
        "method": "tools/call",
        "params": {
            "name": "rig_mesh",
            "arguments": {"glb_url": glb_url},
        },
    })
    rigged_url = _extract_rigged_url(response)
    result_url = urlparse(rigged_url)
    allowed_host = bool(result_url.hostname) and (
        result_url.hostname == "three.ws"
        or result_url.hostname.endswith(".three.ws")
        or result_url.hostname.endswith(".r2.dev")
    )
    if result_url.scheme != "https" or not allowed_host:
        raise ThreeWSRigError("URL hasil rig harus HTTPS dari CDN three.ws atau object storage R2.")
    request = Request(rigged_url, headers={"User-Agent": "Studio-Claymation/1.0"})
    try:
        with urlopen(request, timeout=180) as response:
            data = response.read()
    except (HTTPError, URLError) as exc:
        raise ThreeWSRigError(f"Gagal mengunduh GLB hasil rig: {exc}") from exc
    if len(data) < 4 or data[:4] != b"glTF":
        raise ThreeWSRigError("Hasil auto-rig bukan file GLB yang valid.")
    destination = Path(output_path)
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_bytes(data)
    return destination


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Auto-rig a humanoid GLB through three.ws.")
    parser.add_argument("--glb-url", required=True, help="Public HTTPS URL to a humanoid GLB.")
    parser.add_argument("--output", required=True, help="Destination .glb path.")
    args = parser.parse_args(argv)
    try:
        path = rig_model(args.glb_url, args.output)
    except ThreeWSRigError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2
    print(f"RIGGED_GLB: {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
