import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tools import threews_rig


class ThreeWSRigTests(unittest.TestCase):
    def test_extracts_structured_rigged_url(self):
        self.assertEqual(
            threews_rig._extract_rigged_url({
                "result": {
                    "structuredContent": {
                        "riggedGlbUrl": "https://three.ws/cdn/rigged.glb"
                    }
                }
            }),
            "https://three.ws/cdn/rigged.glb",
        )

    def test_rejects_mcp_error(self):
        with self.assertRaisesRegex(threews_rig.ThreeWSRigError, "rigger menolak"):
            threews_rig._extract_rigged_url({
                "isError": True,
                "content": [{"type": "text", "text": "rigger menolak model"}],
            })

    def test_rejects_non_https_source(self):
        with self.assertRaisesRegex(threews_rig.ThreeWSRigError, "HTTPS"):
            threews_rig.rig_model("http://example.com/model.glb", "unused.glb")

    def test_rigs_and_downloads_valid_glb(self):
        class FakeResponse:
            def __init__(self, payload):
                self.payload = payload
            def __enter__(self):
                return self
            def __exit__(self, *args):
                return False
            def read(self):
                return self.payload

        def fake_urlopen(request, timeout=0):
            if request.full_url == threews_rig.MCP_URL:
                return FakeResponse(json.dumps({
                    "result": {"structuredContent": {
                        "riggedGlbUrl": "https://three.ws/cdn/rigged.glb"
                    }}
                }).encode())
            return FakeResponse(b"glTF" + b"valid-test-payload")

        with tempfile.TemporaryDirectory() as root:
            output = Path(root) / "rigged" / "character.glb"
            with patch.object(threews_rig, "urlopen", side_effect=fake_urlopen):
                result = threews_rig.rig_model(
                    "https://three.ws/cdn/source.glb", output
                )
            self.assertEqual(result, output)
            self.assertTrue(output.read_bytes().startswith(b"glTF"))


if __name__ == "__main__":
    unittest.main()
