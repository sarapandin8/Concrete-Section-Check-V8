"""Focused read-only tests when production runtime dependencies are absent.
Only package initializers are bypassed; no solver, Streamlit or native export test.
"""
import sys
from pathlib import Path
import types
import unittest
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
for name in ("concrete_pmm_pro.visualization","concrete_pmm_pro.io","concrete_pmm_pro.ui","concrete_pmm_pro.analysis","concrete_pmm_pro.serviceability"):
    mod=types.ModuleType(name)
    mod.__path__=[str(ROOT.joinpath(*name.split(".")))]
    sys.modules[name]=mod
suite=unittest.TestSuite(unittest.defaultTestLoader.discover(str(ROOT/"tests"),pattern=p) for p in ("test_igird_endcapacity132.py","test_igird_cut_zero133.py","test_igird_fullspan133.py","test_shear_row_delete134.py"))
raise SystemExit(not unittest.TextTestRunner(verbosity=2).run(suite).wasSuccessful())
