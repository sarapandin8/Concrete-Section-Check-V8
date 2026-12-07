"""Deferred editing and project file preparation contracts (no UI dependency)."""
from contextlib import contextmanager
import ast
import importlib.util
from pathlib import Path
from types import SimpleNamespace
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
UI = ROOT / "concrete_pmm_pro/ui"

def load_helper():
    spec = importlib.util.spec_from_file_location("batch_editor152_test", UI/"batch_editor152.py")
    module = importlib.util.module_from_spec(spec)
    with patch.dict(sys.modules, {"streamlit": SimpleNamespace()}):
        spec.loader.exec_module(module)
    return module

class FakeUI:
    def __init__(self):
        self.session_state = {}
        self.calls = []
        self.in_form = False
    @contextmanager
    def form(self, **opts):
        assert not self.in_form
        self.in_form = True
        self.calls.append(("form", opts))
        yield
        self.in_form = False
    def data_editor(self, data, **opts):
        assert self.in_form
        self.calls.append(("editor", opts))
        assert "on_change" not in opts
        return data
    def form_submit_button(self, label, **opts):
        assert self.in_form
        self.calls.append(("submit", opts))
        self.submit = opts
    def caption(self, *args): pass
    def apply(self, key, payload):
        self.session_state[key] = payload
        self.submit["on_click"](*self.submit["args"])

class TestBatchSave(unittest.TestCase):
    def test_apply_is_only_callback_boundary(self):
        module = load_helper()
        ui = FakeUI()
        committed = []
        source = [{"a": 1}, {"a": 2}]
        def callback(key, *, marker):
            committed.append((marker, ui.session_state[key]))
        self.assertIs(module.batch_data_editor(source, key="example", ui=ui,
                    on_change=callback,args=("example",),kwargs={"marker":"apply"},
                    num_rows="dynamic"), source)
        self.assertEqual(committed, [])
        self.assertFalse(ui.calls[0][1]["enter_to_submit"])
        for patch_value in [
            {"edited_rows": {0: {"a": 3}, 1: {"a": 4}}, "added_rows": [{"a": 5}], "deleted_rows": [1]},
            {"edited_rows": {}, "added_rows": [], "deleted_rows": []},
            {"edited_rows": {}, "added_rows": [], "deleted_rows": [0]},
        ]:
            ui.apply("example", patch_value)
        self.assertEqual(len(committed), 2)
        self.assertEqual(committed[0][1]["added_rows"], [{"a": 5}])
        self.assertEqual(committed[1][1]["deleted_rows"], [0])
    def test_no_callback_editor_preserves_return_and_options(self):
        module=load_helper(); ui=FakeUI()
        self.assertEqual(module.batch_data_editor([1],key="plain",ui=ui,disabled=["A"]),[1])
        self.assertEqual(ui.calls[1][1]["disabled"],["A"])
        self.assertNotIn("on_click",ui.submit)
    def test_direct_editors_are_inside_existing_forms(self):
        n=0
        for path in UI.glob("*.py"):
            if path.name=="batch_editor152.py": continue
            tree = ast.parse(path.read_text())
            protected = set()
            for node in ast.walk(tree):
                if isinstance(node,ast.With) and any(isinstance(item.context_expr,ast.Call) and
                    isinstance(item.context_expr.func,ast.Attribute) and item.context_expr.func.attr=="form"
                    for item in node.items):
                    protected.update(ast.walk(node))
            for call in ast.walk(tree):
                if not isinstance(call,ast.Call): continue
                if isinstance(call.func,ast.Name) and call.func.id=="batch_data_editor":
                    self.assertNotIn(call,protected)
                    self.assertTrue(any(k.arg=="key" for k in call.keywords))
                    n+=1
                if isinstance(call.func,ast.Attribute) and call.func.attr=="data_editor":
                    self.assertIn(call, protected, f"{path}:{call.lineno}")
        self.assertEqual(n,53)
    def test_save_explicit_and_close_before_serialization(self):
        tree=ast.parse((ROOT/"app.py").read_text())
        funcs={n.name:n for n in tree.body if isinstance(n,ast.FunctionDef)}
        sidebar=funcs["_render_sidebar_project_file_actions"]
        save=funcs["_show_project_save_dialog152"]
        self.assertNotIn("project_to_json",ast.unparse(sidebar))
        self.assertNotIn("render_save_as",ast.unparse(sidebar))
        action=next(n for n in ast.walk(sidebar) if isinstance(n,ast.If) and
                    "csp_prepare_project_save152" in ast.unparse(n.test))
        self.assertIn("_show_project_save_dialog152",ast.unparse(action))
        body=next(n for n in save.body if isinstance(n,ast.FunctionDef))
        self.assertIn("st.rerun()",ast.unparse(body.body[0]))
        self.assertIn("project_from_session_state",ast.unparse(body))
        self.assertIn("project_to_json",ast.unparse(body))
        self.assertNotIn("cache=st.session_state",ast.unparse(body))
        self.assertIn("on_click='ignore'",ast.unparse(body))
if __name__ == "__main__": unittest.main()
