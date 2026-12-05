"""Focused read-only tests when production runtime dependencies are absent.
Only package initializers are bypassed; no solver, Streamlit or native export test.
"""
import sys
from pathlib import Path
import types
import unittest
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
for name in ("concrete_pmm_pro.visualization","concrete_pmm_pro.io","concrete_pmm_pro.ui"):
    mod=types.ModuleType(name)
    mod.__path__=[str(ROOT.joinpath(*name.split(".")))]
    sys.modules[name]=mod
suite=unittest.defaultTestLoader.discover(str(ROOT/"tests"),pattern="test_igird_endcapacity132.py")
raise SystemExit(not unittest.TextTestRunner(verbosity=2).run(suite).wasSuccessful())
