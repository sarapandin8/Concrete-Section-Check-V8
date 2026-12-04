"""Native Portal Frame CIP Report/QA gate. Requires the pinned app runtime.

Uses a freshly calculated hypothetical QA state (no untrusted pickle). AppTest
executes the actual app.py and its Create Word report button, with native
Kaleido and the original report exporter. Solver spies forbid report-time solves.
This is a report-button integration test, not a GUI-driven Analysis input test.
"""
from __future__ import annotations
import argparse
from hashlib import sha256
from importlib.metadata import PackageNotFoundError, version
from io import BytesIO
import json
from pathlib import Path
import traceback
from zipfile import ZipFile

PINS = {'streamlit':'1.61.0','starlette':'1.3.1','plotly':'5.24.1', 'kaleido':'0.2.1','python-docx':'1.2.0'}
REQUIRED = ('pandas','pyarrow','numpy','scipy','pydantic','shapely','osqp','pytest','openpyxl')


def preflight():
    installed = {}
    for name in (*PINS, *REQUIRED):
        try: installed[name] = version(name)
        except PackageNotFoundError: installed[name] = None
    issues = [f'{name}: expected {wanted}, installed {installed[name] or "MISSING"}'
              for name, wanted in PINS.items() if installed[name] != wanted]
    issues += [f'{name}: MISSING' for name in REQUIRED if not installed[name]]
    return installed, issues


def export(out):
    from unittest.mock import patch
    import pandas as pd
    from docx import Document
    from streamlit.runtime.memory_media_file_storage import MemoryMediaFileStorage
    from streamlit.testing.v1 import AppTest
    from concrete_pmm_pro.reporting.workflow_reports import CB_RESULTS, build_workflow_report
    from concrete_pmm_pro.reporting.bg40_data import build_report_figure, source_signature
    from concrete_pmm_pro.reporting.native_figures99 import figure_digest
    from concrete_pmm_pro.ui import analysis_page as ap, igird_member_results as mr
    from concrete_pmm_pro.ui.bg40_report import ARTIFACT_KEY, default_metadata
    from tests.test_report_all82 import no_solvers
    from qa.report_chartparity100_fixture import calculated_cip
    state = calculated_cip()
    # Additional production component results, seeded as native loss-page evidence.
    # This exercises the real report button, not the loss-page UI itself.
    from concrete_pmm_pro.reporting.crossbeam_loss104 import SNAPSHOT_KEY, SETTINGS, capture, settings
    from concrete_pmm_pro.crossbeam.prestress_loss import aashto_friction_wobble_station_rows, aashto_friction_wobble_summary
    from concrete_pmm_pro.crossbeam.anchorage_set import anchorage_set_end_rows, anchorage_set_station_rows, anchorage_set_summary
    a=settings(state); length=state['crossbeam_ui1_length_m']
    r=aashto_friction_wobble_station_rows(state['crossbeam_ui1_tendon_profile_points'],state['crossbeam_ui1_tendon_system_rows'],length_m=length,**{k:a[k] for k in list(SETTINGS)[:4]})
    e=anchorage_set_end_rows(r,length_m=length,anchor_set_mm=a['anchorage_set_mm'],ep_mpa=a['ep_mpa'])
    t=anchorage_set_station_rows(r,e,length_m=length)
    state[SNAPSHOT_KEY]=capture(state,length_m=length,assumptions=a,friction_rows=r,station_rows=t,end_rows=e,friction_summary=aashto_friction_wobble_summary(r),anchorage_summary=anchorage_set_summary(e))
    assert state[SNAPSHOT_KEY]
    app = AppTest.from_file(str(Path(__file__).resolve().parents[1] / 'app.py'), default_timeout=600)
    for key, val in state.items(): app.session_state[key] = val
    app.session_state['_nav_active_workspace'] = 'Report / QA'
    app.run(timeout=600)
    assert not app.exception, [x.message for x in app.exception]
    metadata = default_metadata(app.session_state)
    before = source_signature(app.session_state, metadata)
    # Obtain the expected app-native figures from current result context, before
    # clicking export. Check all native check graphs, not just their count.
    expected = build_workflow_report(app.session_state, metadata)
    assert set(expected.controls.Check) == set(CB_RESULTS)-{'Deflection'}
    assert not expected.controls.Status.eq('STALE').any()
    expected_figures = {}
    for chapter in expected.chapters:
        for index, spec in enumerate(chapter.figures, 1):
            if spec.get('native_figure'):
                fig = build_report_figure(app.session_state, spec)
                assert fig is not None and fig.data, spec
                expected_figures[f'{chapter.number}.{index}'] = figure_digest(fig)
    assert len(expected_figures) >= 15, expected_figures
    assert {s['tendon_id'] for c in expected.chapters for s in c.figures if s.get('plot')=='native_loss_component'} == {'T1','T2','T3'}
    assert {spec.get('plot') for chapter in expected.chapters for spec in chapter.figures} >= {'native_tendon_plan', 'native_tendon_elevation'}
    captured = []
    load_file = MemoryMediaFileStorage.load_and_get_id
    def capture(self, data, mimetype, kind, filename=None):
        if filename == 'Concrete_Section_Pro_Calculation_Report_BG40.docx': captured.append(data)
        return load_file(self, data, mimetype, kind, filename)
    next(x for x in app.button if x.key == 'bg40_80_build').click()
    with no_solvers(), patch.object(mr, 'calculate_member', side_effect=AssertionError('Report cannot solve')), patch.object(MemoryMediaFileStorage, 'load_and_get_id', capture):
        app.run(timeout=600)
    assert not app.exception, [x.message for x in app.exception]
    assert not app.error, [x.value for x in app.error]
    saved = app.session_state[ARTIFACT_KEY]
    assert captured and captured[-1] == saved['docx']
    assert saved['signature'] == before == source_signature(app.session_state, default_metadata(app.session_state))
    assert all(x['status']=='EMBEDDED' for x in saved['figures'])
    for row in saved['figures']:
        if row['number'] in expected_figures:
            assert row['analysis_figure_sha256'] == row['print_figure_sha256'] == expected_figures[row['number']], row['title']
    assert {x['number'] for x in saved['figures'] if x.get('analysis_figure_sha256')} == set(expected_figures)
    doc = Document(BytesIO(saved['docx']))
    assert len(doc.inline_shapes) == len(saved['figures'])
    assert doc._element.xpath('.//m:oMath')
    # Save the actual downloaded Word file before attempting optional evidence.
    (out/'CSP100_Portal_Frame_CIP_From_App.docx').write_bytes(saved['docx'])
    next(x for x in app.button if x.key == 'bg40_87_prepare_evidence').click()
    with no_solvers(): app.run(timeout=600)
    assert not app.exception and not app.error
    evidence=app.session_state[ARTIFACT_KEY]['evidence']
    with ZipFile(BytesIO(evidence)) as z:
        assert z.read('Calculation_Report_BG40.docx') == saved['docx']
    (out/'CSP100_Portal_Frame_CIP_Evidence.zip').write_bytes(evidence)
    return {'status':'PASS — report button integration', 'native_renderer':True,
        'analysis_ui_clicked':False, 'solver_fixture':'hypothetical CIP; eight production-kernel checks plus native friction/seating component records',
        'full_document_visual_review':'PENDING', 'engineering_status':saved['status'],
        'docx_sha256':sha256(saved['docx']).hexdigest(), 'embedded_figures':len(saved['figures']),
        'native_check_figure_hashes':expected_figures, 'chapters':saved['chapters'],
        'tables':len(doc.tables), 'download_payload_matches':True, 'evidence_matches':True}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out',type=Path,default=Path('QA_REPORT100_OUTPUT'))
    parser.add_argument('--preflight-only',action='store_true')
    args=parser.parse_args();args.out.mkdir(parents=True,exist_ok=True)
    installed,issues=preflight(); report={'installed':installed,'blockers':issues}
    exit_code=0
    if issues:
        report['status']='BLOCKED — runtime';exit_code=2
    elif args.preflight_only:
        report['status']='PREFLIGHT PASS — integration not run'
    else:
        try: report.update(export(args.out))
        except Exception:
            report.update(status='FAIL — integration',error=traceback.format_exc());exit_code=1
    (args.out/'QA_Report100_Result.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(report,ensure_ascii=False,indent=2))
    return exit_code

if __name__=='__main__': raise SystemExit(main())
