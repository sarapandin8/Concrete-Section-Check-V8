from dataclasses import asdict
from io import BytesIO
from docx import Document
import pandas as pd
import pytest
from concrete_pmm_pro.serviceability.girder_sls_load_components import (
    system_settings_from_mapping, project_lifting_mapping, two_point_lifting_moment_kNm,
    two_point_lifting_shear_kN, project_lifting_max_m)
from concrete_pmm_pro.serviceability.igird_stageopt112 import lifting_ratios, lifting_variant
from concrete_pmm_pro.serviceability.girder_prestress_losses import (
    GirderLossStrandGroupInput, GirderApproximateLossInput,
    RefinedAashtoManualCoefficientInput, calculate_approximate_prestress_loss,
    calculate_refined_aashto_time_dependent_loss)
from concrete_pmm_pro.reporting.bg40_data import Chapter, CalculationReport, source_signature
from concrete_pmm_pro.reporting.igird_loss_trace141 import loss_trace, INPUT_KEY
from concrete_pmm_pro.reporting.report_models import ReportMetadata
from concrete_pmm_pro.reporting.report_volumes137 import main_volume
from concrete_pmm_pro.reporting.bg40_word import build_bg40_word_report


def test_absolute_distance_survives_resize_and_legacy_migration():
    s = system_settings_from_mapping(project_lifting_mapping({'span_length_m':25.,'lifting_point_ratio':.06},i_girder=True))
    assert s.lifting_distance_m == .55
    assert s.lifting_point_ratio == pytest.approx(.022)
    for length in (15., 20., 25., 40., 60.):
        resized = system_settings_from_mapping({**s.as_metadata(),'span_length_m':length})
        assert resized.lifting_distance_m == .55
        assert resized.lifting_point_ratio*length == pytest.approx(.55)
        assert all(0<r*length<=.550000001 for r in lifting_ratios(resized,length,[.05,.1]))
    with pytest.raises(ValueError,match='0.55'):
        system_settings_from_mapping({**s.as_metadata(),'lifting_distance_m':.551})
    assert system_settings_from_mapping(project_lifting_mapping({'span_length_m':25.,'lifting_point_ratio':.06}, i_girder=False)).lifting_point_ratio==.06
    assert system_settings_from_mapping(project_lifting_mapping({'span_length_m':25.,'lifting_point_ratio':.02},i_girder=True)).lifting_distance_m == .5


@pytest.mark.parametrize('L',[20.,25.,40.,60.])
def test_udl_lifting_independent_equilibrium(L):
    a=.55; w=24.
    r=a/L
    M=lambda x:two_point_lifting_moment_kNm(w,x,L,r)
    V=lambda x:two_point_lifting_shear_kN(w,x,L,r)
    assert M(0)==pytest.approx(0)
    assert M(L)==pytest.approx(0,abs=1e-9)
    assert M(a)==pytest.approx(-w*a*a/2)
    assert M(L-a)==pytest.approx(M(a))
    assert M(L/2)==pytest.approx(w*L*L/8-w*L*a/2)
    assert V(a+1e-7)-V(a-1e-7)==pytest.approx(w*L/2,abs=1e-5)
    assert V(L-a+1e-7)-V(L-a-1e-7)==pytest.approx(w*L/2,abs=1e-5)
    assert V(L)==pytest.approx(0,abs=1e-9)


def test_legacy_force_only_report_is_honest():
    c=Chapter(4,'Prestress Losses')
    s={'girder_strand_layout_table':[{'Active':True,'Group ID':'A','No. Strands':5,'Area/Strand_mm2':100,
                    'Pe_transfer/strand_kN':120.,'Pe_construction/strand_kN':115.,'Pe_eff_final/strand_kN':100.}]}
    loss_trace(c,s)
    assert len(c.tables)==1
    assert any('not a code-component' in x.reference for x in c.calculations)
    assert any('16.667%' in x.result for x in c.calculations)
    assert any('no substitution inferred' in x.substitution for x in c.calculations)
    assert '5.9.3.2.3a' in c.calculations[0].reference


@pytest.mark.parametrize('refined',[False,True])
def test_stored_loss_chapter_survives_compact_main(refined):
    common=dict(groups=(GirderLossStrandGroupInput('A',5,100.,150.,135.),),
        section_area_mm2=500000.,section_Ix_mm4=1e11,centroid_y_from_bottom_mm=600.,
        fci_MPa=36.,fc_MPa=45.,Eci_MPa=30000.)
    if refined:
        inp=RefinedAashtoManualCoefficientInput(**common,Ec_MPa=32000.,delta_fcdf_MPa=1.)
        out=calculate_refined_aashto_time_dependent_loss(inp)
        basis='AASHTO LRFD refined'
    else:
        inp=GirderApproximateLossInput(**common,humidity_percent=70.)
        out=calculate_approximate_prestress_loss(inp)
        basis='AASHTO LRFD approximate'
    state={'girder_prestress_code_loss_result_table':out.result_dataframe(),
           'girder_prestress_code_loss_result_basis':basis,
           INPUT_KEY:{'basis':basis,'inputs':asdict(inp)}}
    if refined:state['girder_prestress_refined_loss_interval_table']=out.interval_dataframe()
    c=Chapter(4,'Prestress Losses',status='REVIEW')
    loss_trace(c,state)
    assert c.tables and len(c.tables[0].data)<=10
    assert all(x.reference and x.substitution and x.result for x in c.calculations)
    assert any('30000' in x.substitution.replace(',','') for x in c.calculations)
    if refined:
        assert any('5.9.3.4.2' in x.reference for x in c.calculations)
        assert any('5.9.3.4.3' in x.reference for x in c.calculations)
        assert any('gain' in n for n in c.notes)
    else:
        assert any('5.9.3.3' in x.reference for x in c.calculations)
    report=CalculationReport(ReportMetadata(project_name='QA'),'AASHTO LRFD 9th',[c],pd.DataFrame(),pd.DataFrame(),'test','REVIEW',[])
    report.signature=source_signature(state,report.metadata)
    main=main_volume(report)
    assert len(main.chapters[0].calculations)==len(c.calculations)
    assert len(main.chapters[0].tables)==1
    word=build_bg40_word_report(main,state,include_figures=False,include_appendices=False,compact=True)
    doc=Document(BytesIO(word))
    assert any('Chapter 4' in p.text for p in doc.paragraphs)
    assert len(doc.tables)>0
