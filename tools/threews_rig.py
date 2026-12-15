"""Auto-rig a humanoid GLB using the free three.ws MCP Studio rig_mesh tool."""
from __future__ import annotations

import argparse
import hashlib
import os
import sys
from pathlib import Path
from urllib.parse import urlparse
from urllib.request import Request, urlopen

from tools.threews_mcp import ThreeWSMCPError, call_tool, collect_job


class ThreeWSRigError(ThreeWSMCPError):
    pass


def _download_glb(url: str, output_path: str | Path) -> Path:
    parsed = urlparse(url)
    if parsed.scheme != "https" or not parsed.hostname or not (
        parsed.hostname == "three.ws" or parsed.hostname.endswith(".three.ws") or parsed.hostname.endswith(".r2.dev")
    ):
        raise ThreeWSRigError("URL hasil rig harus HTTPS dari domain three.ws.")
    request = Request(url, headers={"User-Agent": "Studio-Claymation/1.0"})
    try:
        with urlopen(request, timeout=120) as response:
            data = response.read()
    except Exception as exc:
        raise ThreeWSRigError(f"Gagal mengunduh GLB hasil rig: {exc}") from exc
    if len(data) < 4 or data[:4] != b"glTF":
        raise ThreeWSRigError("Hasil auto-rig bukan file GLB yang valid.")
    destination = Path(output_path)
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_bytes(data)
    return destination


def rig_model(glb_url: str, output_path: str | Path, api_key: str) -> Path:
    source = urlparse(glb_url)
    if source.scheme != "https" or not source.hostname:
        raise ThreeWSRigError("Sumber model harus URL HTTPS publik.")
    try:
        result = call_tool("rig_mesh", {"glb_url": glb_url, "idempotency_key": "studio-claymation-rig-" + hashlib.sha256(glb_url.encode("utf-8")).hexdigest()[:32]}, api_key)
        result = collect_job(result, api_key)
    except ThreeWSMCPError as exc:
        raise ThreeWSRigError(str(exc)) from exc
    rigged_url = result.get("riggedGlbUrl") or result.get("rigged_glb_url") or result.get("glbUrl") or result.get("glb_url")
    if not rigged_url:
        raise ThreeWSRigError(
            "three.ws belum memberikan URL GLB hasil rig. Respons: " + str(result)[:500]
        )
    return _download_glb(rigged_url, output_path)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Auto-rig a humanoid GLB through three.ws.")
    parser.add_argument("--glb-url", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args(argv)
    try:
        path = rig_model(args.glb_url, args.output, os.environ.get("THREE_WS_API_KEY", ""))
    except ThreeWSRigError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2
    print(f"RIGGED_GLB: {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
