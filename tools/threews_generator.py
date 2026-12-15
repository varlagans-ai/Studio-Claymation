"""Generate a textured GLB with the free three.ws MCP Studio forge_free tool."""
from __future__ import annotations
import argparse, hashlib, os, sys
from pathlib import Path
from urllib.parse import urlparse
from urllib.request import Request, urlopen
from tools.threews_mcp import ThreeWSMCPError, call_tool, collect_job
MAX_PROMPT_LENGTH = 1000
class ThreeWSGenerationError(ThreeWSMCPError):
    pass
def validate_prompt(prompt: str) -> str:
    if not isinstance(prompt, str) or not prompt.strip():
        raise ThreeWSGenerationError("Prompt tidak boleh kosong.")
    prompt = prompt.strip()
    if len(prompt) > MAX_PROMPT_LENGTH:
        raise ThreeWSGenerationError(f"Prompt maksimal {MAX_PROMPT_LENGTH} karakter.")
    return prompt
def generate_model_url(prompt: str, api_key: str) -> str:
    prompt = validate_prompt(prompt)
    try:
        result = call_tool("forge_free", {"prompt": prompt, "tier": "standard",
            "idempotency_key": "studio-claymation-" + hashlib.sha256(prompt.encode("utf-8")).hexdigest()[:32]}, api_key)
        result = collect_job(result, api_key)
    except ThreeWSMCPError as exc:
        raise ThreeWSGenerationError(str(exc)) from exc
    glb_url = result.get("glbUrl") or result.get("glb_url")
    parsed = urlparse(glb_url or "")
    if parsed.scheme != "https" or not parsed.hostname or not (
        parsed.hostname == "three.ws" or parsed.hostname.endswith(".three.ws") or parsed.hostname.endswith(".r2.dev")):
        raise ThreeWSGenerationError("three.ws tidak memberikan URL GLB HTTPS yang diizinkan.")
    return glb_url
def _download_glb(url: str, output_path: str | Path) -> Path:
    parsed = urlparse(url)
    if parsed.scheme != "https" or not parsed.hostname or not (
        parsed.hostname == "three.ws" or parsed.hostname.endswith(".three.ws") or parsed.hostname.endswith(".r2.dev")):
        raise ThreeWSGenerationError("URL GLB harus HTTPS dari domain three.ws.")
    request = Request(url, headers={"User-Agent": "Studio-Claymation/1.0"})
    try:
        with urlopen(request, timeout=120) as response: data = response.read()
    except Exception as exc: raise ThreeWSGenerationError(f"Gagal mengunduh GLB: {exc}") from exc
    if len(data) < 4 or data[:4] != b"glTF": raise ThreeWSGenerationError("File hasil unduhan bukan GLB yang valid.")
    destination = Path(output_path); destination.parent.mkdir(parents=True, exist_ok=True); destination.write_bytes(data)
    return destination
def generate_model(prompt: str, output_path: str | Path, api_key: str) -> Path:
    return _download_glb(generate_model_url(prompt, api_key), output_path)
def main(argv=None) -> int:
    parser=argparse.ArgumentParser(description="Generate one textured GLB with three.ws free Studio.")
    parser.add_argument("--prompt",required=True); parser.add_argument("--output",required=True); args=parser.parse_args(argv)
    try: path=generate_model(args.prompt,args.output,os.environ.get("THREE_WS_API_KEY",""))
    except ThreeWSGenerationError as exc: print(f"ERROR: {exc}",file=sys.stderr); return 2
    print(f"GLB_GENERATED: {path}"); return 0
if __name__=="__main__": raise SystemExit(main())
