from dataclasses import asdict
from pathlib import Path
from io import BytesIO
from copy import deepcopy
import pandas as pd
import pytest
from docx import Document

from concrete_pmm_pro.serviceability import igird_loss_evidence143 as ev, igird_loss_span110 as guard
from concrete_pmm_pro.serviceability.girder_prestress_losses import (
    calculate_refined_aashto_time_dependent_loss, calculate_approximate_prestress_loss,
    loss_result_dataframe_to_force_state_table)
from concrete_pmm_pro.ui import prestress_page as ps
from concrete_pmm_pro.io.project_io import project_from_session_state, project_to_json, project_from_json, apply_project_to_session_state
from concrete_pmm_pro.reporting.bg40_data import build_calculation_report
from concrete_pmm_pro.reporting.report_volumes137 import main_volume
from concrete_pmm_pro.reporting.bg40_word import build_bg40_word_report
from test_igird_modelsync109 import real_state


def apply_loss(state, monkeypatch, refined):
    monkeypatch.setattr(ps.st,'session_state',state)
    settings=ps._girder_code_loss_settings_from_session()
    settings.update(method='Refined AASHTO time-dependent loss' if refined else 'Approximate code-based loss',
        humidity_percent=76.,age_transfer_days=2.,age_deck_days=35.,final_age_days=27000.,
        Kid=.87,Kdf=.82,eps_bid_microstrain=111.,eps_bdf_microstrain=75.,psi_td_ti=.62,
        psi_tf_ti=1.72,psi_tf_td=1.12)
    state[ev.SETTINGS]=settings
    strand=state['girder_strand_layout_table']
    forces=ps._normalize_girder_loss_force_state_table(None,strand,mode='Manual stage Pe')
    common=dict(geometry=state['section_geometry'],strand_table=strand,force_table=forces)
    if refined:
        inp=ps._build_girder_refined_aashto_loss_input(**common,settings=settings)
        out=calculate_refined_aashto_time_dependent_loss(inp)
    else:
        inp=ps._build_girder_approximate_loss_input(**common,fci_MPa=settings['fci_MPa'],
            humidity_percent=settings['humidity_percent'],relaxation_class=settings['relaxation_class'],fpj_ratio=settings['fpj_ratio'])
        out=calculate_approximate_prestress_loss(inp)
    basis='AASHTO LRFD refined' if refined else 'AASHTO LRFD approximate'
    result=out.result_dataframe()
    normalized=ps._normalize_girder_loss_force_state_table(loss_result_dataframe_to_force_state_table(result,forces),strand,mode='Manual stage Pe')
    state['girder_strand_layout_table']=ps._apply_girder_loss_force_states_to_strand_layout(strand,normalized)
    state.update({ev.BASIS:basis,ev.SNAPSHOT:{'basis':basis,'inputs':asdict(inp)},
        ev.TABLE_KEYS[0]:result,ev.TABLE_KEYS[1]:out.summary_dataframe(),
        ev.TABLE_KEYS[2]:out.interval_dataframe() if refined else pd.DataFrame(),ev.TABLE_KEYS[3]:normalized})
    guard.applied(state,normalized,method='Code-based loss')
    assert ev.capture(state)
    assert ev.status(state)=='CURRENT'
    return state


def reopened(state):
    txt=project_to_json(project_from_session_state(state))
    restored={}
    apply_project_to_session_state(project_from_json(txt),restored)
    return restored


@pytest.mark.parametrize('refined',[True,False])
def test_real_project_roundtrip_report(monkeypatch,refined):
    state=apply_loss(real_state(),monkeypatch,refined)
    restored=reopened(state)
    assert ev.status(restored)=='CURRENT'
    assert not guard.issue(restored)
    assert restored[ev.SETTINGS]['final_age_days']==27000.
    for key in ev.TABLE_KEYS:
        if not state[key].empty:
            pd.testing.assert_frame_equal(state[key],restored[key],check_dtype=False)
    # no solver allowed while constructing the report; values are restored evidence.
    import concrete_pmm_pro.serviceability.girder_prestress_losses as solver
    def stop(*a,**k): raise AssertionError('Unexpected solver call during report')
    monkeypatch.setattr(solver,'calculate_refined_aashto_time_dependent_loss',stop)
    monkeypatch.setattr(solver,'calculate_approximate_prestress_loss',stop)
    report=main_volume(build_calculation_report(restored))
    c=report.chapters[3]
    assert any('matches current inputs' in n for n in c.notes)
    assert any('Elastic shortening' in x.title for x in c.calculations)
    assert len(c.tables)>=3
    if refined:
        assert any('Creep before deck' in x.title for x in c.calculations)
        assert any('Shrinkage after deck' in x.title for x in c.calculations)
        assert any('Relaxation before deck' in x.title for x in c.calculations)
    else:
        assert any('Time-dependent loss' in x.title for x in c.calculations)
    doc=Document(BytesIO(build_bg40_word_report(report,restored,include_figures=False,include_appendices=False,compact=True)))
    active=False; lines=[]
    for el in doc.element.body:
        t=' '.join(el.xpath('.//w:t/text()'))
        if t.startswith('Chapter 4 '):active=True
        if t.startswith('Chapter 5 '):break
        if active:lines.append(t)
    joined=' '.join(lines)
    assert 'Elastic shortening' in joined and 'Applied force summary' in joined
    assert 'No component-loss calculation result is stored' not in joined
    assert 'Stored result' in joined


def test_changed_input_force_and_tampering(monkeypatch):
    state=apply_loss(real_state(),monkeypatch,True)
    for change in ('humidity','force','span'):
        s=deepcopy(state)
        if change=='humidity':s[ev.SETTINGS]['humidity_percent']=80.
        if change=='force':s['girder_strand_layout_table'].loc[0,'Pe_eff_final/strand_kN']-=5.
        if change=='span':s['section_parameters']['girder_length_mm']+=1000.
        assert ev.status(s)=='STALE' and guard.issue(s)
        assert ev.TABLE_KEYS[0] not in ev.report_state(s)[0]
    s=deepcopy(state);s[ev.KEY]['tables'][ev.TABLE_KEYS[0]][0]['ES loss MPa']+=1
    assert ev.status(s)=='INVALID'
    ev.discard(state)
    assert ev.status(state)=='MISSING' and ev.TABLE_KEYS[0] not in state


def test_switch_to_legacy_does_not_inherit_archive(monkeypatch):
    state=apply_loss(real_state(),monkeypatch,True)
    legacy=project_from_session_state(real_state())
    apply_project_to_session_state(legacy,state)
    assert ev.status(state)=='MISSING'
    assert ev.SNAPSHOT not in state and ev.TABLE_KEYS[0] not in state
