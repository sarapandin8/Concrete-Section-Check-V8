"""Material source parity, legacy compatibility and report evidence."""
from dataclasses import asdict, replace
from io import BytesIO
import os
from pathlib import Path

import pandas as pd
import pytest
from docx import Document
from concrete_pmm_pro.data.girder_strand_properties import (
    GIRDER_FPY_MPA, GIRDER_FPU_MPA, GIRDER_EP_MPA, GIRDER_STRAND_SIZE_PROPERTIES,
    recorded_refined_material_issue,
)
from concrete_pmm_pro.data.prestress_tendon_products import get_tendon_product
from concrete_pmm_pro.ui import prestress_page as ps, analysis_page as ap
from concrete_pmm_pro.analysis.igird_flexure_development import strand_families
from concrete_pmm_pro.analysis.igird_station36_steel import strand_ties
from concrete_pmm_pro.serviceability.girder_prestress_losses import (
    GirderLossStrandGroupInput, RefinedAashtoManualCoefficientInput,
    calculate_refined_aashto_time_dependent_loss,
)
from concrete_pmm_pro.serviceability.igird_loss_span110 import issue
from concrete_pmm_pro.reporting.bg40_data import build_calculation_report
from concrete_pmm_pro.reporting.report_volumes137 import main_volume
from concrete_pmm_pro.reporting.bg40_word import build_bg40_word_report
from concrete_pmm_pro.io.project_io import project_from_json, apply_project_to_session_state


@pytest.mark.parametrize("label", list(GIRDER_STRAND_SIZE_PROPERTIES))
def test_same_catalog_values_in_layout_loss_flexure_tie(label):
    p = ps._strand_size_properties(label)
    assert (p["fpy_mpa"], p["fpu_mpa"], p["ep_mpa"]) == (1670.,1860.,195000.)
    table = pd.DataFrame([{"Active": True, "Group ID": "A", "Strand Size": label,
        "No. Strands": 2, "Area/Strand_mm2": p["area_mm2"], "y_mm_from_bottom": 100.,
        "Pe_transfer/strand_kN": 120., "Pe_construction/strand_kN": 110.,
        "Pe_eff_final/strand_kN": 100., "Left debond m": 0., "Right debond m": 0.,
        "Strand x positions mm":"-50,50"}])
    group = ps._girder_approximate_loss_groups_from_tables(table, pd.DataFrame(), fpj_ratio=.75)[0]
    assert group.Ep_MPa == GIRDER_EP_MPA and group.fpu_MPa == GIRDER_FPU_MPA
    assert group.fpj_MPa == pytest.approx(.75*GIRDER_FPU_MPA)
    element = strand_families(table,y_min_mm=0.,span_m=25.,stage="final",settings={})[0].element
    assert (element.fpy_mpa,element.fpu_mpa,element.ep_mpa) == (GIRDER_FPY_MPA,GIRDER_FPU_MPA,GIRDER_EP_MPA)
    ties = strand_ties(table,x_m=12.5,span_m=25.,y_min_mm=0.,depth_mm=1200.,fy_tie_MPa=1000.,settings={})
    assert all(t["tie_stress_ceiling_MPa"]==GIRDER_FPY_MPA for t in ties)
    assert ap._GIRDER_STRAND_FPY_MPA_DEFAULT == GIRDER_FPY_MPA
    assert get_tendon_product("Tendon 6-12").fpy_MPa == 1580.  # PT unchanged


def test_historical_mismatch_review_not_relabelled():
    state = {"section_preset_key":"parametric_i_girder",
        "girder_prestress_code_loss_result_input_snapshot":{"basis":"AASHTO LRFD refined",
         "inputs":{"fpy_MPa":1580.}}}
    assert "1580" in recorded_refined_material_issue(state)
    assert "Recalculate" in issue(state)
    assert state["girder_prestress_code_loss_result_input_snapshot"]["inputs"]["fpy_MPa"] == 1580.
    state["girder_prestress_code_loss_result_input_snapshot"]["inputs"]["fpy_MPa"] = GIRDER_FPY_MPA
    assert issue(state) is None
    state.pop("girder_prestress_code_loss_result_input_snapshot")
    assert issue(state) is None  # unknown provenance is not a proven mismatch


def test_refined_relaxation_change_is_real():
    group = GirderLossStrandGroupInput("A", 10,98.7,100.,.75*1860*98.7/1000)
    inp = RefinedAashtoManualCoefficientInput((group,),500000.,1e11,500.,36.,45.,30000.,32000.)
    new = calculate_refined_aashto_time_dependent_loss(inp)
    old = calculate_refined_aashto_time_dependent_loss(replace(inp,fpy_MPa=1580.))
    assert inp.fpy_MPa == GIRDER_FPY_MPA
    assert new.result_dataframe().iloc[0]["ES loss MPa"] == pytest.approx(old.result_dataframe().iloc[0]["ES loss MPa"])
    assert new.result_dataframe().iloc[0]["LT loss MPa"] < old.result_dataframe().iloc[0]["LT loss MPa"]
    assert new.result_dataframe().iloc[0]["Pe_eff_final/strand_kN"] > old.result_dataframe().iloc[0]["Pe_eff_final/strand_kN"]


def test_original_json_report_and_refined_builder(monkeypatch):
    path = os.environ.get("CSP109_REAL_PROJECT_JSON")
    if not path: pytest.skip("Original private JSON not distributed")
    state={}
    apply_project_to_session_state(project_from_json(Path(path).read_text()),state)
    before = state["girder_strand_layout_table"].copy(deep=True)
    # Simulate the obsolete input being stored as a UI setting.
    state["girder_prestress_code_loss_settings"] = {"fpy_MPa":1580.}
    monkeypatch.setattr(ps.st,"session_state",state)
    settings = ps._girder_code_loss_settings_from_session()
    assert settings["fpy_MPa"] == GIRDER_FPY_MPA
    inp = ps._build_girder_refined_aashto_loss_input(geometry=state["section_geometry"],
          strand_table=before, force_table=pd.DataFrame(), settings={**settings,"fpy_MPa":1580.})
    assert inp is not None and inp.fpy_MPa == GIRDER_FPY_MPA
    assert all(g.Ep_MPa == GIRDER_EP_MPA and g.fpu_MPa == GIRDER_FPU_MPA for g in inp.groups)
    out=calculate_refined_aashto_time_dependent_loss(inp)
    state["girder_prestress_code_loss_result_input_snapshot"]={"basis":"AASHTO LRFD refined","inputs":asdict(inp)}
    state["girder_prestress_code_loss_result_basis"]="AASHTO LRFD refined"
    state["girder_prestress_code_loss_result_table"]=out.result_dataframe()
    state["girder_prestress_refined_loss_interval_table"]=out.interval_dataframe()
    report=main_volume(build_calculation_report(state))
    table=next(t.data for t in report.chapters[0].tables if t.title.startswith("1.2a"))
    assert table.iloc[0].tolist()==[12.7,98.7,1860.,1670.,195000.,183.58]
    assert any("1670" in c.substitution.replace(",","") for c in report.chapters[3].calculations)
    doc=Document(BytesIO(build_bg40_word_report(report,state,include_figures=False,include_appendices=False,compact=True)))
    contents=" ".join(c.text for t in doc.tables for row in t.rows for c in row.cells).replace(",","")
    assert "1670" in contents and "195000" in contents
    pd.testing.assert_frame_equal(before,state["girder_strand_layout_table"])
