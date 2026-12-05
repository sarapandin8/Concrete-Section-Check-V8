"""Generate synthetic manual UAT input files from the existing release QA fixture.
No project/customer data. This generates inputs, not saved engineering results.
Run from repository root using the non-UI test environment.
"""
import sys
from pathlib import Path
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[3]
sys.path[:0]=[str(ROOT),str(ROOT/'tests')]
# These modules supply QA fixture constructors, not solver substitutes.
import test_slab_shell56 as f
from test_slab_crack121 import make_service
from concrete_pmm_pro.io import slab_shell_import as imp
from concrete_pmm_pro.io.project_io import project_from_session_state,project_to_json

def main():
    out=ROOT/'UAT131'/'fixtures';out.mkdir(parents=True,exist_ok=True)
    # Retain the complete native-schema Excel byte stream from the test builder.
    saved=[]
    original=f.upload
    def capture(*a,**kw):
        book=original(*a,**kw);saved.append(book.getvalue());return book
    with patch.object(f,'upload',side_effect=capture): state=f.model_state()
    assert len(saved)==1
    (out/'02_QA_ULS_and_Geometry.xlsx').write_bytes(saved[0])
    for name,options in [('03_QA_Service.xlsx',{}),('04_QA_Service_Missing_Corner.xlsx',{'missing':True})]:
        (out/name).write_bytes(make_service(**options).getvalue())
    state.pop(imp.BANK_KEY,None);state.pop(imp.PENDING_KEY,None)
    state['project_name']='UAT131 — SYNTHETIC QA ONLY'
    (out/'01_QA_Project_Inputs.json').write_text(project_to_json(project_from_session_state(state)),encoding='utf-8')
if __name__=='__main__':main()
