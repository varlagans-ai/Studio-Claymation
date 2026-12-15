import unittest
from pathlib import Path
from unittest.mock import patch

from tools import threews_mcp, threews_rig


class ThreeWSMCPTests(unittest.TestCase):
    def test_extracts_structured_content(self):
        value = threews_mcp._decode_payload({
            "result": {"structuredContent": {"glbUrl": "https://three.ws/model.glb"}}
        })
        self.assertEqual(value["glbUrl"], "https://three.ws/model.glb")

    def test_rejects_json_rpc_error(self):
        with self.assertRaisesRegex(threews_mcp.ThreeWSMCPError, "account required"):
            threews_mcp._decode_payload({
                "error": {"message": "account required"}
            })

    def test_requires_account_key_for_generation(self):
        with self.assertRaisesRegex(threews_mcp.ThreeWSMCPError, "THREE_WS_API_KEY"):
            threews_mcp.call_tool("forge_free", {"prompt": "clay person"}, "")

    def test_collects_pending_job(self):
        with patch.object(threews_mcp, "call_tool", side_effect=[
            {"status": "pending", "jobId": "job-1"},
            {"status": "done", "glb_url": "https://three.ws/model.glb"},
        ]) as call:
            result = threews_mcp.collect_job(
                {"status": "pending", "jobId": "job-1"}, "test-key", poll_interval=0
            )
        self.assertEqual(result["status"], "done")
        self.assertEqual(call.call_args.args[0], "get_job")

    def test_reports_failed_job_reason(self):
        with patch.object(threews_mcp, "call_tool", return_value={
            "status": "failed", "reason": "invalid humanoid mesh"
        }):
            with self.assertRaisesRegex(threews_mcp.ThreeWSMCPError, "invalid humanoid mesh"):
                threews_mcp.collect_job(
                    {"status": "pending", "job_id": "job-2"}, "test-key"
                )


class ThreeWSRigTests(unittest.TestCase):
    def test_rejects_non_https_source(self):
        with self.assertRaisesRegex(threews_rig.ThreeWSRigError, "HTTPS"):
            threews_rig.rig_model("http://example.com/model.glb", "unused.glb", "test-key")

    def test_calls_rig_mesh_and_downloads_result(self):
        with patch.object(threews_rig, "call_tool", return_value={
            "status": "done", "riggedGlbUrl": "https://three.ws/cdn/rigged.glb"
        }) as call, patch.object(threews_rig, "collect_job", side_effect=lambda x, key: x), \
             patch.object(threews_rig, "_download_glb", return_value=Path("rigged.glb")) as download:
            result = threews_rig.rig_model(
                "https://three.ws/cdn/source.glb", "rigged.glb", "test-key"
            )
        self.assertEqual(result, Path("rigged.glb"))
        self.assertEqual(call.call_args.args[0], "rig_mesh")
        download.assert_called_once_with("https://three.ws/cdn/rigged.glb", "rigged.glb")


if __name__ == "__main__":
    unittest.main()
