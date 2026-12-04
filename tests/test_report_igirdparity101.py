"""Native CSI import + report plan/dispatch tests; no Streamlit or renderer mocks claimed as E2E."""
from copy import deepcopy
from pathlib import Path
from unittest.mock import patch
import json
import pandas as pd
import plotly.graph_objects as go
import pytest
from concrete_pmm_pro.io.girder_csi_import import prepare_csi_table, read_tables, SOURCE_TAG
from concrete_pmm_pro.ui import igird_maxmin_charts as mm
from concrete_pmm_pro.ui.igird_case_review import FRAME_KEYS, controlling_result
from concrete_pmm_pro.reporting.igird_native101 import plan, render
from concrete_pmm_pro.reporting.bg40_print import prepare_print_figure
from concrete_pmm_pro.reporting.native_figures99 import figure_digest

MEMBER='Left Exterior Girder'

@pytest.fixture(scope='module')
def native():
    p=Path('qa/fixtures/CSiBridge_ULS_Girder_Max_Min.xlsx')
    t=read_tables(p.read_bytes(),p.name)
    a=prepare_csi_table(t[MEMBER],sheet_name=MEMBER,case_name='U2A',source_name=p.name).frame
    b=prepare_csi_table(t[MEMBER],sheet_name=MEMBER,case_name='QA_LC2',source_name=p.name).frame
    return pd.concat([a,b],ignore_index=True)


def package(rows, check='Flexure'):
    # Only the imported source vectors are real; stored result rows below are
    # hypothetical routing fixtures, not calculated capacities.
    frame=pd.DataFrame({'Case':rows['Case Name'],'Governing x':rows['Station x (m)'],
        'D/C value':.3,'Overall D/C value':.3,'Utilization value':.3,'Status':'PASS'})
    frame.loc[frame.Case.str.contains('U2A') & frame.Case.str.contains('/ Min /'),'D/C value']=.8
    frame.loc[frame.Case.str.contains('U2A') & frame.Case.str.contains('/ Min /'),'Utilization value']=.8
    frame.loc[frame.Case.str.contains('U2A') & frame.Case.str.contains('/ Min /'),'Overall D/C value']=.8
    return {'rows':rows.copy(deep=True),'result':{FRAME_KEYS[check]:frame}}


def plans(p,check='Flexure'):
    c=controlling_result(p['result'][FRAME_KEYS[check]],check)
    return plan(p,member=MEMBER,check=check,control=c,after_label='governing')


@pytest.mark.parametrize('check',['Flexure','Torsion','Shear + Torsion'])
def test_both_bounds_and_occurrences_of_only_controlling_family(native,check):
    p=package(native,check); specs,notes=plans(p,check)
    assert not notes and [s['bound'] for s in specs]==['Max','Min']
    assert all(s['native_figure'] and len(s['family_cases'])==2 for s in specs)
    assert all('U2A' in c and 'QA_LC2' not in c for s in specs for c in s['family_cases'])
    assert len({s['family_token'] for s in specs})==1
    assert all(len(mm.select_cases(p['rows'],s['family_cases'],column='Case Name'))==40 for s in specs)
    assert specs[0]['view']==(mm.UTILIZATION_VIEW if check=='Shear + Torsion' else mm.DEMAND_VIEW)
    pd.testing.assert_frame_equal(p['rows'],native)


def test_shear_routing_uses_control_given_by_report(native):
    p=package(native,'Shear');case=next(c for c in native['Case Name'] if 'U2A' in c and '/ Min /' in c)
    specs,notes=plan(p,member=MEMBER,check='Shear',control={'row':{'Case':case}},after_label='g')
    assert not notes and len(specs)==2 and all(s['view']==mm.DEMAND_VIEW for s in specs)


def test_missing_bound_is_explicit_and_never_borrowed(native):
    rows=native.loc[~(native['Case Name'].str.contains('U2A') & native['Case Name'].str.contains('/ Max /'))]
    specs,notes=plans(package(rows))
    assert [s['bound'] for s in specs]==['Min']
    assert len(notes)==1 and 'Max: no imported source rows' in notes[0]


def test_missing_stored_utilization_is_not_replaced_with_demand(native):
    p=package(native,'Shear + Torsion'); f=p['result'][FRAME_KEYS['Shear + Torsion']]
    p['result'][FRAME_KEYS['Shear + Torsion']]=f.loc[~(f.Case.str.contains('U2A') & f.Case.str.contains('/ Max /'))]
    specs,notes=plans(p,'Shear + Torsion')
    assert [s['bound'] for s in specs]==['Min'] and 'no stored utilization checks' in notes[0]


def test_demand_only_bound_remains_disclosed(native):
    p=package(native);f=p['result'][FRAME_KEYS['Flexure']]
    p['result'][FRAME_KEYS['Flexure']]=f.loc[~(f.Case.str.contains('U2A') & f.Case.str.contains('/ Max /'))]
    specs,notes=plans(p)
    assert [s['bound'] for s in specs]==['Max','Min'] and 'demand only' in notes[0]


def test_non_native_data_keeps_existing_single_case_route(native):
    p=package(native.assign(Note='static'))
    specs,notes=plans(p)
    assert len(specs)==1 and not specs[0].get('native_figure') and not notes


def sentinel(spec):
    return go.Figure(go.Scatter(x=[0,20],y=[.1,.8],name='dispatch sentinel')).update_layout(meta={
        'igird_maxmin_member':spec['member'],'igird_maxmin_check':spec['check'],
        'igird_maxmin_family':spec['family_token'],'igird_maxmin_step':spec['bound'],
        'igird_maxmin_cases':spec['family_cases']})


def test_native_dispatch_preserves_figure_before_print(native):
    p=package(native); specs,_=plans(p); f={s['bound']:sentinel(s) for s in specs}
    before=deepcopy(p)
    with patch.object(mm,'make_bound_figures',return_value=f) as builder:
        for s in specs:
            actual=render({},s,package=p,code_label='QA code')
            assert actual is f[s['bound']]
            assert figure_digest(actual)==figure_digest(prepare_print_figure(actual,s,compact=True).figure)
            assert builder.call_args.kwargs['family'].token==s['family_token']
    pd.testing.assert_frame_equal(p['rows'],before['rows'])
    pd.testing.assert_frame_equal(p['result'][FRAME_KEYS['Flexure']],before['result'][FRAME_KEYS['Flexure']])


@pytest.mark.parametrize('mutation',[{'family_token':'wrong'}, {'family_cases':['other']},{'governing_case':'other'}, {'bound':'wrong'}, {'view':'other'}])
def test_stale_or_tampered_selection_rejected(native,mutation):
    p=package(native);s=plans(p)[0][0]
    with patch.object(mm,'make_bound_figures',side_effect=AssertionError('Must not build')):
        assert render({},dict(s,**mutation),package=p,code_label='QA') is None


def test_wrong_bound_figure_cannot_pass(native):
    p=package(native);a,b=plans(p)[0]
    with patch.object(mm,'make_bound_figures',return_value={'Max':sentinel(b)}):
        assert render({},a,package=p,code_label='QA') is None


def test_source_identity_change_rejects_existing_spec(native):
    p=package(native);s=plans(p)[0][0]
    rows=p['rows']; rows['Note']=rows.Note.map(lambda note: SOURCE_TAG+json.dumps({**json.loads(note.split(SOURCE_TAG,1)[1]),'source_file':'changed.xlsx'}))
    with patch.object(mm,'make_bound_figures',side_effect=AssertionError('Must not build')):
        assert render({},s,package=p,code_label='QA') is None
