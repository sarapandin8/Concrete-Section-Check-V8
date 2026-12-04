"""Real-runtime report-button integration gate for I-girder native paired ULS.

The QA model uses archived CSI source vectors and hypothetical section inputs.
It calculates ULS via production kernels before opening Report / QA. This is
not a complete GUI-driven Analysis test or a full SLS/deflection design model.
No mock renderer is used. Visual review of the downloaded Word remains separate.
"""
from __future__ import annotations
import argparse
import json
import traceback
from hashlib import sha256
from io import BytesIO
from pathlib import Path
from zipfile import ZipFile
from qa.report_chartparity100_native import preflight


def export(out):
    from unittest.mock import patch
    from docx import Document
    from streamlit.testing.v1 import AppTest
    from streamlit.runtime.memory_media_file_storage import MemoryMediaFileStorage
    from qa.igird_maxmin10_model import calculate_native_model
    from tests.test_igird_maxmin10 import no_solvers
    from concrete_pmm_pro.ui import igird_maxmin_charts as mm
    from concrete_pmm_pro.ui.igird_uls_report import current_check_packages
    from concrete_pmm_pro.ui.igird_case_review import FRAME_KEYS, controlling_result
    from concrete_pmm_pro.ui.bg40_report import ARTIFACT_KEY, default_metadata
    from concrete_pmm_pro.reporting.bg40_data import source_signature
    from concrete_pmm_pro.reporting.native_figures99 import figure_digest
    from concrete_pmm_pro.reporting.workflow_reports import workflow_key
    state=calculate_native_model()
    assert workflow_key(state)=='i_girder'
    state.update(project_name='QA I-girder — hypothetical ULS model',report_note='QA only; archived CSI ULS vectors and hypothetical geometry. No complete SLS or design approval.')
    app=AppTest.from_file(str(Path(__file__).resolve().parents[1]/'app.py'),default_timeout=600)
    for key,value in state.items(): app.session_state[key]=value
    app.session_state['_nav_active_workspace']='Report / QA'
    with no_solvers(): app.run(timeout=600)
    assert not app.exception, [x.message for x in app.exception]
    before=source_signature(app.session_state,default_metadata(app.session_state))
    code=str(app.session_state.get('project_code_edition') or app.session_state.get('code_edition') or 'Project code')
    expected={}
    # Independent of report planning: reproduce the accepted Analysis builder
    # on the governing LC, for each stored member and check.
    with no_solvers():
        for check in FRAME_KEYS:
            packages=current_check_packages(app.session_state,check)
            assert len(packages)==2
            for member,package in packages.items():
                c=controlling_result(package['result'][FRAME_KEYS[check]],check)
                family=mm.family_for_case(mm.csi_bound_families(package['rows']),str(c['row']['Case']))
                assert family is not None and all(family.groups.values())
                view=mm.UTILIZATION_VIEW if check=='Shear + Torsion' else mm.DEMAND_VIEW
                for bound,fig in mm.make_bound_figures(app.session_state,package,family=family,member=member,check_name=check,code_label=code,view=view).items():
                    assert fig is not None and fig.data
                    expected[(member,check,family.token,bound)]=figure_digest(fig)
    assert len(expected)==16
    captured=[]
    original=MemoryMediaFileStorage.load_and_get_id
    def capture(self,data,mimetype,kind,filename=None):
        if filename=='Concrete_Section_Pro_Calculation_Report_BG40.docx': captured.append(data)
        return original(self,data,mimetype,kind,filename)
    next(b for b in app.button if b.key=='bg40_80_build').click()
    with no_solvers(),patch.object(MemoryMediaFileStorage,'load_and_get_id',capture): app.run(timeout=600)
    assert not app.exception and not app.error, [str(e) for e in [*app.exception,*app.error]]
    saved=app.session_state[ARTIFACT_KEY]
    assert captured and captured[-1]==saved['docx']
    assert before==saved['signature']==source_signature(app.session_state,default_metadata(app.session_state))
    observed={}
    for row in saved['figures']:
        assert row['status']=='EMBEDDED'
        spec=row['spec']
        if spec.get('kind')=='uls' and spec.get('native_figure'):
            key=(spec['member'],spec['check'],spec['family_token'],spec['bound'])
            assert key not in observed
            assert row['analysis_figure_sha256']==row['print_figure_sha256']
            observed[key]=row['analysis_figure_sha256']
    assert observed==expected
    doc=Document(BytesIO(saved['docx']))
    assert len(doc.inline_shapes)==len(saved['figures'])
    (out/'CSP101_I_Girder_ULS_From_App.docx').write_bytes(saved['docx'])
    next(b for b in app.button if b.key=='bg40_87_prepare_evidence').click()
    with no_solvers(): app.run(timeout=600)
    assert not app.exception and not app.error
    evidence=app.session_state[ARTIFACT_KEY]['evidence']
    with ZipFile(BytesIO(evidence)) as z: assert z.read('Calculation_Report_BG40.docx')==saved['docx']
    (out/'CSP101_I_Girder_ULS_Evidence.zip').write_bytes(evidence)
    return {'status':'PASS — report button integration (ULS fixture only)', 'native_renderer':True,
            'analysis_ui_clicked':False,'full_document_visual_review':'PENDING','engineering_status':saved['status'],
            'native_paired_figures':len(observed),'embedded_figures':len(saved['figures']),
            'docx_sha256':sha256(saved['docx']).hexdigest(),'download_payload_matches':True,'evidence_matches':True,
            'expected_builder_hashes': [{'member':k[0],'check':k[1],'family':k[2],'bound':k[3],'sha256':v} for k,v in expected.items()]}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out',type=Path,default=Path('QA_REPORT101_OUTPUT'))
    parser.add_argument('--preflight-only',action='store_true')
    args=parser.parse_args();args.out.mkdir(parents=True,exist_ok=True)
    installed,issues=preflight();result={'installed':installed,'blockers':issues};rc=0
    if issues: result['status']='BLOCKED — runtime';rc=2
    elif args.preflight_only: result['status']='PREFLIGHT PASS — integration not run'
    else:
        try: result.update(export(args.out))
        except Exception: result.update(status='FAIL — integration',error=traceback.format_exc());rc=1
    (args.out/'QA_Report101_Result.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(result,ensure_ascii=False,indent=2));return rc

if __name__=='__main__': raise SystemExit(main())
