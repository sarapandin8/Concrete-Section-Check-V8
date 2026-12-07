"""Native picker / verified replacement, without a live Streamlit dependency."""
import hashlib
import importlib.util
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from types import SimpleNamespace, ModuleType
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
MODULE = ROOT / "concrete_pmm_pro/ui/file_save150.py"


def load_module(stub):
    spec = importlib.util.spec_from_file_location("file_save150_under_test", MODULE)
    mod = importlib.util.module_from_spec(spec)
    with patch.dict(sys.modules, {"streamlit": stub}):
        spec.loader.exec_module(mod)
    return mod


class FileSave150Tests(unittest.TestCase):
    def test_basename_and_payload_without_large_serialization(self):
        calls = []
        st = SimpleNamespace(components=SimpleNamespace(v2=SimpleNamespace(
            component=lambda *a, **k: lambda **kw: calls.append(kw))),
            caption=lambda *a: None)
        mod = load_module(st)
        self.assertEqual(mod.project_filename(r"C:\projects\I Girder 25m.json"), "I Girder 25m.json")
        self.assertEqual(mod.project_filename("/tmp/สะพาน.json"), "สะพาน.json")
        self.assertEqual(mod.project_filename("not-json.docx"), mod.PROJECT_DEFAULT)
        data = bytes(range(256)) * 204800  # 50 MiB, comparable to project JSON
        with patch.object(mod, "_media_url", return_value="/media/hash.json") as media:
            self.assertTrue(mod.render_save_as(data, filename="bridge.json", mime=mod.JSON_MIME,
                key="project", label="Save Project", picker_id="project"))
        self.assertIs(media.call_args.args[0], data)
        payload = calls[0]["data"]
        self.assertLess(len(json.dumps(payload)), 1024)
        self.assertEqual(payload["size"], len(data))
        self.assertEqual(payload["sha256"], hashlib.sha256(data).hexdigest())
        self.assertNotIn("base64", payload)

    def test_runtime_url_and_fallback(self):
        st = ModuleType("streamlit")
        captions = []
        st.caption = captions.append
        st.get_option = lambda _: "bridge/app/"
        recorded = []
        manager = SimpleNamespace(add=lambda *a, **k: (recorded.append((a,k)), "/media/hash.docx")[1])
        runtime = SimpleNamespace(exists=lambda: True, get_instance=lambda: SimpleNamespace(media_file_mgr=manager))
        st.runtime = runtime
        sr = SimpleNamespace(get_script_run_ctx=lambda: object())
        mod = load_module(st)
        with patch.dict(sys.modules, {"streamlit":st,"streamlit.runtime":runtime,
                                      "streamlit.runtime.scriptrunner":sr}):
            self.assertEqual(mod._media_url(b"word", mod.DOCX_MIME, "Report.docx", "report"),
                             "/bridge/app/media/hash.docx")
            self.assertEqual(recorded[0][1], {"file_name":"Report.docx", "is_for_static_download":True})
            manager.add = lambda *a, **k: "https://wrong.example/report.docx"
            self.assertFalse(mod.render_save_as(b"word", filename="Report.docx", mime=mod.DOCX_MIME,
                key="report", label="Save Report", picker_id="report"))
            self.assertIn("Use Download", captions[-1])

    def test_javascript_replacement_and_failure_scenarios(self):
        node = shutil.which("node")
        if not node:
            self.skipTest("Node unavailable")
        mod = load_module(SimpleNamespace())
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)
            (path / "save.mjs").write_text(mod.JS, encoding="utf-8")
            runner = ROOT / "tests/file_save150_browser.mjs"
            shutil.copyfile(runner, path / "runner.mjs")
            result = subprocess.run([node, str(path / "runner.mjs")],
                capture_output=True, text=True, check=True, timeout=60)
            self.assertIn("all browser action scenarios passed", result.stdout)

    def test_integration_preserves_native_backup_and_report_currency(self):
        app = (ROOT / "app.py").read_text()
        self.assertIn("project_to_json(project).encode", app)
        self.assertIn("st.session_state[PROJECT_NAME_KEY] = project_filename(review.get", app)
        self.assertIn('"Download Backup JSON"', app)
        report = (ROOT / "concrete_pmm_pro/ui/bg40_report.py").read_text()
        self.assertIn("if current:\n        saved = state[ARTIFACT_KEY]\n        render_save_as(saved['docx']", report)
        self.assertIn("render_standard_download(saved['docx'])", report)
        self.assertIn("source_signature(state, metadata)", report)

if __name__ == "__main__":
    unittest.main()
