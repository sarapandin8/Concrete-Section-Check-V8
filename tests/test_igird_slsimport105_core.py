"""Native parser and actual stress-kernel verification without Streamlit runtime.

Set CSP105_REAL_SLS_XLSX to re-run on the supplied project workbook. The private
workbook is deliberately not copied into the deployable source tree.
"""
from pathlib import Path
from io import BytesIO, StringIO
from types import SimpleNamespace
from typing import Any, Mapping
import ast, csv, json, math, os
import pandas as pd
import pytest
from concrete_pmm_pro.io import girder_sls_import as sls
from concrete_pmm_pro.serviceability.igird_sls105 import require_final_pe, allocation, review_case, compression_limit, STAGED_NOTE, TOTAL_NOTE
from concrete_pmm_pro.serviceability.girder_stress import GirderSectionBasis, girder_service_stress_at_y
from concrete_pmm_pro.serviceability.girder_prestress import girder_prestress_stress_at_y
from concrete_pmm_pro.serviceability.girder_sls_load_components import auto_load_settings_from_mapping, simple_span_udl_moment_kNm, BEAM_GIRDER_SLS_AUTO_LOAD_SETTINGS_KEY
from concrete_pmm_pro.serviceability.girder_prestress_station import evaluate_girder_prestress_station
ROOT=Path(__file__).resolve().parents[1]
FIXTURE=json.loads((ROOT/'qa/fixtures/CSiBridge_SLS_Girder_Forces_SLSIMPORT23.json').read_text())
class Upload(BytesIO):
    def __init__(self, rows=None, path=None):
        if path:
            super().__init__(Path(path).read_bytes()); self.name=Path(path).name
        else:
            out=StringIO();csv.writer(out).writerows(FIXTURE['rows'] if rows is None else rows)
            super().__init__(out.getvalue().encode('utf-8-sig'));self.name='native_sls.csv'

def scoped_functions(path, names, env):
    """Execute exact production function bodies, no UI module import required."""
    tree=ast.parse((ROOT/path).read_text()); env=dict(env)
    nodes=[node for node in tree.body if isinstance(node,ast.FunctionDef) and node.name in names or isinstance(node,ast.AnnAssign) and isinstance(node.target,ast.Name) and node.target.id in names]
    assert len(nodes)==len(names)
    exec(compile(ast.fix_missing_locations(ast.Module(body=[ast.ImportFrom(module='__future__',names=[ast.alias(name='annotations')],level=0),*nodes],type_ignores=[])),str(path),'exec'),env)
    return env

@pytest.fixture
def imported():
    frame, errors=sls.parse_files([Upload()],case_roles=True,stage_split='auto_precomp_preview',span_m=20)
    assert not errors;return frame

@pytest.mark.parametrize('real',[False,True])
def test_all_source_rows_identity_units_roles_and_combined_face_groups(real):
    path=os.environ.get('CSP105_REAL_SLS_XLSX') if real else None
    if real and not path: pytest.skip('Set CSP105_REAL_SLS_XLSX to run private workbook regression')
    span=25 if real else 20
    frame,errors=sls.parse_files([Upload(path=path)],case_roles=True,stage_split='auto_precomp_preview',span_m=span)
    assert not errors and len(frame)==(348 if real else 240)
    summary=sls.source_summary(frame);assert len(summary)==6
    assert set(summary['Rows'])=={58 if real else 40}
    assert set(summary['Start_m'])=={0.0} and set(summary['End_m'])=={float(span)}
    for _,row in frame.iterrows():
        src=sls.contract(row); assert src['sls_case_role']==sls.CASE_ROLES[src['case']]
        assert src['sls_stage_split']=='auto_precomp_preview'
        for f, target in sls.FORCE_MAP.items():
            assert row[target]==pytest.approx(float(src['raw_fields'][f])*(-1 if f=='P' else 1))
    keys=[review_case(sls.contract(r),r['Case Name']) for _,r in frame.iterrows()]
    assert len(set(keys))==6
    assert len(frame[['Girder','Case Name','Station x (m)']].drop_duplicates())==len(frame)
    assert len(set((sls.contract(r)['row'],sls.contract(r)['source_sha256']) for _,r in frame.iterrows()))==len(frame)
    state={'beam_sls_loads_table':pd.DataFrame()};sls.replace_stage(state,frame,stage='Service stage')
    for member in sls.members(frame):
        sls.activate_member(state,member);assert len(state[sls.TABLE_KEY])==len(frame)//2
        assert all(sls.contract(r) for _,r in state[sls.TABLE_KEY].iterrows())


def test_span_and_duplicate_errors_and_empty(imported):
    _,errors=sls.parse_files([Upload()],span_m=19); assert any('exceeds model span' in e for e in errors)
    _,errors=sls.parse_files([Upload(FIXTURE['rows'][:3])]);assert errors
    _,errors=sls.parse_files([Upload(),Upload()]); assert errors
    state={};sls.replace_stage(state,imported,stage='Service stage');saved=state[sls.BANK_KEY].copy(deep=True)
    for bad in [imported.iloc[:0],imported.assign(Mx=float('nan')),pd.concat([imported,imported.iloc[:1]])]:
        with pytest.raises(ValueError):sls.replace_stage(state,bad,stage='Service stage')
        pd.testing.assert_frame_equal(saved,state[sls.BANK_KEY])


def test_legacy_import_modes_do_not_gain_staged_or_role_by_accident():
    for mode in ['total_external','incremental','total_with_prestress']:
        frame,errors=sls.parse_files([Upload()],force_content=mode)
        assert not errors and all(sls.contract(r)['sls_stage_split']=='total_only' and sls.contract(r)['sls_case_role']=='unclassified' for _,r in frame.iterrows())
    frame,errors=sls.parse_files([Upload()],force_content='total_with_prestress',case_roles=True,stage_split='auto_precomp_preview')
    assert not errors and sls.contract(frame.iloc[0])['sls_stage_split']=='total_only'


def test_generic_wrong_uploader_ignores_default_only_rows():
    names={'WORKFLOW_IMPORT_ALIASES','prepare_imported_workflow_load_table','_first_import_value','_stringify_table','_is_blank','_to_bool'}
    env=scoped_functions('concrete_pmm_pro/ui/loads_page.py',names,globals())
    cols=['Active','Station x (m)','Case Name','Section Basis','N','Mx','My','Vy','Vx','T','Note']
    bad=pd.DataFrame({'TABLE: Bridge Object Girder Forces':['Distance',0,1]})
    fn=env['prepare_imported_workflow_load_table']
    assert fn(bad,cols,default_values={'Section Basis':'Composite transformed'}).empty
    good=fn(pd.DataFrame([{'Station x (m)':0,'Case Name':'zero','Mx':0,'N':0}]),cols,default_values={'Section Basis':'Composite transformed'})
    assert len(good)==1 and good.iloc[0]['Mx']=='0'


STRAND={'Active':True,'Group ID':'QA1','No. Strands':10,'Area/Strand_mm2':98.7,'y_mm_from_bottom':100.,'Pe_transfer/strand_kN':130.,'Pe_construction/strand_kN':120.,'Pe_eff_final/strand_kN':100.,'Left debond m':0.,'Right debond m':0.}
@pytest.mark.parametrize('bad',[None,0,-1,float('nan'),float('inf'),'bad'])
def test_missing_final_pe_is_blocked(bad):
    with pytest.raises(ValueError):require_final_pe([{**STRAND,'Pe_eff_final/strand_kN':bad}])


def test_applied_loss_gate_and_valid_debonding():
    require_final_pe([STRAND]);require_final_pe([STRAND],[{**STRAND,'No. strands':10}])
    with pytest.raises(ValueError):require_final_pe([])
    with pytest.raises(ValueError):require_final_pe([STRAND],[{**STRAND,'Pe_eff_final/strand_kN':90.}])
    assert evaluate_girder_prestress_station([STRAND],x_m=10,span_length_m=20).pe_eff_final_eff_kN==1000


@pytest.mark.parametrize('mode,eligible,expected', [('auto_precomp_preview',True,700.),('auto_precomp_preview',False,0.),('total_only',True,0.)])
def test_stage_moment_is_allocated_never_double_counted(mode,eligible,expected):
    pre,post,note=allocation(total_moment=1200,locked_moment=700,mode=mode,eligible=eligible)
    assert pre==expected and pre+post==1200
    assert note==(STAGED_NOTE if expected else TOTAL_NOTE)


def test_service_compression_profile_never_loosens_existing():
    assert compression_limit('permanent',27,45,code='AASHTO LRFD')==20.25
    assert compression_limit('permanent',19,45,code='AASHTO LRFD')==19
    assert compression_limit('total_service',27,45,code='AASHTO LRFD')==27
    assert compression_limit('permanent',27,45,code='ACI 318')==27


def test_actual_component_stress_path_and_hand_calculation():
    # Hypothetical sectional properties, but actual production stress kernels.
    pre=GirderSectionBasis('precast_gross',500000.,700.,1.5e11,1500.)
    comp=GirderSectionBasis('composite_transformed',800000.,1000.,3e11,1800.)
    state={'section_parameters':{'Ebeam_MPa':32000,'Edeck_MPa':28000},BEAM_GIRDER_SLS_AUTO_LOAD_SETTINGS_KEY:{}}
    env=scoped_functions('concrete_pmm_pro/ui/analysis_page.py',{'_final_service_composite_split_rows','_component_stress_limits','_service_comp1_preview_limit_summary'},
        {**globals(),'st':SimpleNamespace(session_state=state),'_analysis_float_or_zero':lambda v:float(v or 0),
         '_girder_sls_span_length_from_session':lambda rows:20.,'_girder_sls_auto_load_breakdown':lambda stage:SimpleNamespace(total_kN_m=20.,component_label='SW + wet deck'),
         'workflow_project_design_code_from_session':lambda state:'AASHTO LRFD','_girder_fc_for_sls_limit_preview':lambda stage:45.})
    df=pd.DataFrame([{'Station x (m)':10.,'N (kN)':100.,'Mx (kN-m)':1500.,'Pe stage (kN)':1000.,'yps eff (mm)':100.,'SLS force content':'total_external','SLS stage split':'auto_precomp_preview','SLS load role':'permanent','Case Name':'S1C','CSI source row':4}])
    out=env['_final_service_composite_split_rows'](df,SimpleNamespace(bases={'precast_gross':pre,'composite_transformed':comp}))
    assert len(out)==4 and out['Locked-in Mx (kN-m)'].eq(1000).all() and out['Composite Mx (kN-m)'].eq(500).all()
    for _,r in out.iterrows():
        y=r['y from bottom (mm)']; scale=r['Stress scale']; girder=r['Concrete component']=='Precast beam'
        post=(-100e3/comp.area_mm2+500e6*(comp.centroid_y_from_bottom_mm-y)/comp.ix_mm4)*scale
        locked=1000e6*(pre.centroid_y_from_bottom_mm-y)/pre.ix_mm4 if girder else 0
        ps=-1000e3/pre.area_mm2+1000e3*(100-pre.centroid_y_from_bottom_mm)*(pre.centroid_y_from_bottom_mm-y)/pre.ix_mm4 if girder else 0
        assert r['Total stress (MPa)']==pytest.approx(post+locked+ps)
    fn=env['_component_stress_limits'];assert fn(out,'Precast beam',beam_limits=(27,2.0),deck_fc_MPa=35)[:2]==(20.25,2.0)
    assert fn(out,'CIP / topping',beam_limits=(27,2.0),deck_fc_MPa=35)[0]==pytest.approx(15.75)
    df['SLS stage split']='total_only';out2=env['_final_service_composite_split_rows'](df,SimpleNamespace(bases={'precast_gross':pre,'composite_transformed':comp}))
    assert out2['Locked-in Mx (kN-m)'].eq(0).all() and out2['Composite Mx (kN-m)'].eq(1500).all()

@pytest.mark.parametrize('real',[False,True])
def test_scoped_compact_analysis_all_cases_and_graphs(real,monkeypatch):
    """Actual station/stress/component kernels with controlled non-UI inputs.

    The stage and profile selectors are supplied as fixtures, not browser or
    Streamlit execution. No claim of validating the user's girder design.
    """
    from concrete_pmm_pro.ui import igird_sls53_results as results, csi_reference_analysis
    from concrete_pmm_pro import ui
    from concrete_pmm_pro.serviceability.girder_stress import run_basic_girder_service_stress
    from concrete_pmm_pro.serviceability.girder_prestress import run_girder_prestress_stress_effect
    from concrete_pmm_pro.serviceability.girder_sls_load_components import simple_span_udl_shear_kN
    from concrete_pmm_pro.visualization.igird_sls53 import stress_figure
    path=os.environ.get('CSP105_REAL_SLS_XLSX') if real else None
    if real and not path:pytest.skip('Private workbook not supplied')
    span=25. if real else 20.
    frame,errors=sls.parse_files([Upload(path=path)],case_roles=True,stage_split='auto_precomp_preview',span_m=span)
    assert not errors
    pre=GirderSectionBasis('precast_gross',500000.,700.,1.5e11,1500.)
    comp=GirderSectionBasis('composite_transformed',800000.,1000.,3e11,1800.)
    bases=SimpleNamespace(bases={'precast_gross':pre,'composite_transformed':comp},labels={'precast_gross':'Precast','composite_transformed':'Composite'})
    state={'section_parameters':{'deck_fc_MPa':35.,'Ebeam_MPa':32000,'Edeck_MPa':28000},'girder_strand_layout_table':[STRAND],BEAM_GIRDER_SLS_AUTO_LOAD_SETTINGS_KEY:{}}
    names={'_girder_full_length_sls_stage_rows','_girder_sls_stage_pe_value_from_station','_final_service_composite_split_rows','_component_stress_limits','_service_comp1_preview_limit_summary','_final_service_component_decision_rows','_girder_sls_demand_utilization'}
    env=scoped_functions('concrete_pmm_pro/ui/analysis_page.py',names,{**globals(),**locals(), 'st':SimpleNamespace(session_state=state),
        '_analysis_float_or_zero':lambda v:float(v or 0),'_beam_sls_stage_label_for_analysis':lambda s:s,
        '_is_railway_u_girder_active_for_sls_material_routing':lambda:False,'_girder_sls_stage_rows_with_auto_station_grid':lambda stage,rows,span:rows,
        '_girder_sls_span_length_from_session':lambda rows:span,'_girder_sls_auto_load_breakdown':lambda stage:SimpleNamespace(total_kN_m=20.,component_label='SW + wet deck'),
        '_beam_sls_load_basis_key':lambda row,names:'composite_transformed','_beam_girder_system_settings_for_analysis':lambda:SimpleNamespace(),
        'workflow_project_design_code_from_session':lambda state:'AASHTO LRFD','_girder_fc_for_sls_limit_preview':lambda stage:45., '_GIRDER_DISPLAY_ZERO_TOLERANCE_MPA':.0005})
    ap=SimpleNamespace(**{k:env[k] for k in names},st=env['st'],_beam_sls_load_rows_from_session_state=lambda:state[sls.TABLE_KEY].to_dict('records'),
        _beam_sls_rows_for_stage=lambda rows,stage:[r for r in rows if r['Stage']==stage],_girder_sls_stage_rows_with_auto_station_grid=lambda stage,rows,span:rows,
        _girder_sls_diagram_limit_summary=lambda stage:(27.,2.,'QA profile'),_girder_stage_limit_profile_for_diagram=lambda stage:SimpleNamespace(limit_profile_key='QA'),
        _final_service_deck_fc_from_session=lambda:35.,_analysis_float_or_zero=env['_analysis_float_or_zero'],_girder_sls_tension_limit_trace_for_graph=lambda stage,df:([0.,span],[2.,2.],''),workflow_project_code_label_from_session=lambda state:'AASHTO LRFD QA')
    monkeypatch.setattr(ui,'analysis_page',ap,raising=False)
    monkeypatch.setattr(results,'prepare',lambda:(span,[('Service','Service stage',None)],bases))
    sls.replace_stage(state,frame,stage='Service stage')
    for member in sls.members(frame):
        sls.activate_member(state,member)
        result=results.calculate();cases=result['stages']['Service stage']['cases']
        assert len(cases)==3 and sum(len(c['raw']) for c in cases.values())==len(frame)//2
        for c in cases.values():
            raw,split=c['raw'],c['split'];assert len(split)==len(raw)*4
            assert raw['Station x (m)'].min()==0 and raw['Station x (m)'].max()==span
            assert raw['Auto Mx (kN-m)'].eq(0).all() and raw['Pe stage (kN)'].eq(1000).all()
            assert (split['Locked-in Mx (kN-m)']+split['Composite Mx (kN-m)']).tolist()==pytest.approx(split['External total Mx (kN-m)'].tolist())
            assert len(split['CSI source row'].unique())==len(raw)
            assert all(r['Status'] in {'REVIEW','Preview FAIL'} for r in c['checks'])
            assert c['limits']['Precast beam']['compression']==(20.25 if raw.iloc[0]['CSI output case']=='S1C' else 27.)
            from concrete_pmm_pro.visualization.igird_sls53 import stress_coverage_message
            for component in ('Precast beam','CIP / topping'):
                fig=stress_figure(c,stage='Service stage',component=component,span_m=span)
                for t in [t for t in fig.data if t.name in {'Top fiber','Bottom fiber'}]:
                    assert min(t.x)==0 and max(t.x)==span and len(t.x)==len(raw)
                    expected=split.loc[(split['Concrete component']==component)&split['Fiber'].str.startswith(t.name.split()[0])].sort_values(['Station x (m)','CSI source row'],kind='stable')
                    assert list(t.x)==expected['Station x (m)'].tolist()
                    assert list(t.y)==pytest.approx(expected['Total stress (MPa)'].tolist())
                assert fig.layout.meta['sls_plot_rows']['finite_top']==len(raw)
                assert fig.layout.meta['sls_plot_rows']['finite_bottom']==len(raw)
                assert not stress_coverage_message(fig)[1]
        assert results.current(state) is result
    # If loss values change, stale snapshot cannot be used. New analysis blocks.
    state['girder_strand_layout_table']=[{**STRAND,'Pe_eff_final/strand_kN':0}]
    assert results.current(state) is None
    with pytest.raises(ValueError):results.calculate()
    assert results.current(state) is None
