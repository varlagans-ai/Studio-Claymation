"""Small authenticated JSON-RPC client for the free three.ws MCP Studio."""
from __future__ import annotations

import json
import time
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

MCP_URL = "https://three.ws/api/mcp-studio"


class ThreeWSMCPError(RuntimeError):
    pass


def _decode_payload(raw):
    if not isinstance(raw, dict):
        raise ThreeWSMCPError("Respons three.ws bukan objek JSON.")
    if raw.get("error"):
        error = raw["error"]
        if isinstance(error, dict):
            raise ThreeWSMCPError(error.get("message") or str(error))
        raise ThreeWSMCPError(str(error))
    result = raw.get("result", raw)
    if not isinstance(result, dict):
        raise ThreeWSMCPError("Respons JSON-RPC tidak memiliki result yang valid.")
    if result.get("isError"):
        blocks = result.get("content") or []
        detail = " ".join(
            block.get("text", "") for block in blocks if isinstance(block, dict)
        )
        structured = result.get("structuredContent") or {}
        raise ThreeWSMCPError(
            structured.get("message") or structured.get("reason") or detail
            or "three.ws menolak permintaan."
        )
    structured = result.get("structuredContent")
    if isinstance(structured, dict):
        if structured.get("error") or structured.get("isError"):
            raise ThreeWSMCPError(
                structured.get("message") or structured.get("reason")
                or "three.ws menolak permintaan."
            )
        return structured
    for block in result.get("content", []) or []:
        if isinstance(block, dict) and block.get("text"):
            try:
                parsed = json.loads(block["text"])
                if isinstance(parsed, dict):
                    return parsed
            except (TypeError, ValueError):
                continue
    return result


def call_tool(name, arguments, api_key, timeout=180):
    if not api_key or not api_key.strip():
        raise ThreeWSMCPError(
            "THREE_WS_API_KEY belum diatur. Buat akun three.ws gratis dan API key dengan izin membuat model."
        )
    payload = {
        "jsonrpc": "2.0",
        "id": 1,
        "method": "tools/call",
        "params": {"name": name, "arguments": arguments},
    }
    request = Request(
        MCP_URL,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "Accept": "application/json",
            "Authorization": f"Bearer {api_key.strip()}",
        },
        method="POST",
    )
    try:
        with urlopen(request, timeout=timeout) as response:
            raw = json.loads(response.read().decode("utf-8"))
    except HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")[:500]
        if exc.code in (401, 403):
            raise ThreeWSMCPError(
                "Akun/API key three.ws belum terautentikasi atau tidak punya izin avatars:write."
            ) from exc
        if exc.code == 429:
            raise ThreeWSMCPError("Batas gratis three.ws tercapai. Tunggu reset kuota.") from exc
        raise ThreeWSMCPError(f"three.ws HTTP {exc.code}: {detail}") from exc
    except URLError as exc:
        raise ThreeWSMCPError(f"Koneksi ke three.ws gagal: {exc}") from exc
    return _decode_payload(raw)


def collect_job(result, api_key, timeout=240, poll_interval=5):
    deadline = time.monotonic() + timeout
    current = result
    while current.get("status") == "pending":
        job_id = current.get("jobId") or current.get("job_id")
        if not job_id:
            break
        if time.monotonic() >= deadline:
            raise ThreeWSMCPError(
                f"Job three.ws masih berjalan. Buka viewer: {current.get('viewer_url', '')}"
            )
        current = call_tool("get_job", {"job_id": job_id}, api_key, timeout=60)
        status = current.get("status")
        if status == "pending":
            time.sleep(poll_interval)
            continue
        if status == "failed":
            raise ThreeWSMCPError(
                current.get("reason") or current.get("message") or "Job three.ws gagal."
            )
        if status != "done":
            raise ThreeWSMCPError("Status job three.ws tidak dikenal: " + str(status))
        break
    return current
