"""Read-only coverage, chart status and scope behavior (no solver)."""
import json
import math
import os
from pathlib import Path
import unittest

import pandas as pd
import plotly.graph_objects as go
from concrete_pmm_pro.visualization.igird_endcapacity132 import (
    endpoint_review, annotate_end_review, assessment_frames, decision, summary_row)
from concrete_pmm_pro.visualization.span_coverage import show_span, uls_series, coverage_note


def inputs():
    source = pd.DataFrame({"Case Name": ["A"]*4, "Station x (m)": [0., .325, 24.1125, 25.]})
    result = pd.DataFrame({"Case": ["A"]*4, "Station x (m)": [0., .325, 24.1125, 25.],
        "Capacity kN-m": [0., 100., 100., math.nan], "Utilization value": [0., .3, .6, math.inf],
        "Status": ["REVIEW","PASS","PASS","FAIL"], "Numerical status": ["PASS","PASS","PASS","NO EQUILIBRIUM"]})
    return source, result


class EndReviewTests(unittest.TestCase):
    def test_end_coverage_and_whole_fail(self):
        source, result = inputs()
        before = result.copy(deep=True)
        table = endpoint_review(source, result, length=25)
        self.assertEqual(table["Numeric φMn"].tolist(), [1,0])
        self.assertEqual(table["No equilibrium"].tolist(), [0,1])
        self.assertEqual(table["End-region status"].tolist(), ["REVIEW — end-region acceptance open","FAIL — stored check"])
        bundle = {"section": {"flexure_preview_df": result, "Be_strength_verified": True},
                  "interface": {"interface_status": "PASS"}}
        row = summary_row("G",bundle,length=25,separate_ends=True,source=source)
        self.assertEqual(row["Overall"],"FAIL")
        self.assertEqual(row["Section"],"PASS")
        self.assertEqual(row["Max available D/C"],"0.600")
        pd.testing.assert_frame_equal(result,before)

    def test_source_gap_and_supplemental_never_close_cut(self):
        source, result = inputs()
        result = result.iloc[:3].copy()
        extra = pd.DataFrame([{"Case":"A","Station x (m)":25.,"Capacity kN-m":100.,"Status":"PASS","Station type":"CAPACITY DIAGRAM"}])
        result = pd.concat([result, extra],ignore_index=True)
        table = endpoint_review(source,result,length=25)
        self.assertEqual(table.iloc[1]["Missing"],1)
        self.assertEqual(table.iloc[1]["Numeric φMn"],0)
        self.assertTrue(table.iloc[1]["End-region status"].startswith("BLOCKED"))

    def test_rounding_and_duplicate_source_identity(self):
        source, result = inputs()
        result.loc[3,"Station x (m)"] = 24.99999
        result["Governing x"] = "25.000 m"
        self.assertEqual(endpoint_review(source,result,length=25).iloc[1]["Missing"],1)
        source = pd.concat([source,source.iloc[[0]]],ignore_index=True)
        self.assertEqual(endpoint_review(source,result,length=25).iloc[0]["Ambiguous"],2)

    def test_missing_native_endpoint_never_passes(self):
        source, result = inputs()
        source=source.iloc[1:3];result=result.iloc[1:3]
        bundle={"section":{"flexure_preview_df":result,"Be_strength_verified":True},"interface":{"interface_status":"PASS"}}
        self.assertEqual(summary_row("G",bundle,length=25,source=source)["Overall"],"REVIEW")
        self.assertEqual(summary_row("G",bundle,length=25,separate_ends=True)["Overall"],"REVIEW")

    def test_finite_cut_capacity_does_not_certify_end_region(self):
        source,result=inputs()
        result.loc[3,["Capacity kN-m","Utilization value","Status","Numerical status"]]=[100.,.1,"PASS","PASS"]
        result.loc[0,"Status"]="PASS"
        bundle={"section":{"flexure_preview_df":result,"Be_strength_verified":True},"interface":{"interface_status":"PASS"}}
        self.assertEqual(decision(result)["status"],"PASS")
        self.assertEqual(summary_row("G",bundle,length=25,source=source)["Overall"],"REVIEW")

    def test_finite_exceedance_included_even_when_status_inconsistent(self):
        source, result=inputs()
        result.loc[3,["Capacity kN-m","Utilization value","Status","Numerical status"]]=[1.,2.,"REVIEW","REVIEW"]
        self.assertEqual(decision(result)["status"],"FAIL")
        self.assertEqual(endpoint_review(source,result,length=25).iloc[1]["Strength exceeded"],1)
        bundle={"section":{"flexure_preview_df":result,"Be_strength_verified":True},"interface":{"interface_status":"PASS"}}
        self.assertEqual(summary_row("G",bundle,length=25,separate_ends=True)["Overall"],"FAIL")

    def test_missing_capacity_pass_label_is_not_pass(self):
        _,result=inputs()
        result.loc[3,["Status","Numerical status"]]=["PASS","PASS"]
        result.loc[0,"Status"]="PASS"
        self.assertEqual(decision(result)["status"],"REVIEW")

    def test_plot_original_path_unchanged_and_compact_demand_coverage(self):
        source,result=inputs()
        fig=go.Figure([go.Scatter(name="Mux Max C1",x=[0.,25.],y=[1.,2.]),
                       go.Scatter(name="φMn",x=[0.,.325,24.1125,25.],y=[0.,100.,100.,None],connectgaps=False)])
        before=[t.to_plotly_json() for t in fig.data]
        show_span(fig,25,select=uls_series)
        table=endpoint_review(source,result,length=25)
        for x in (0., 12.5, 25.):
            fig.add_annotation(name="flexure_unavailable_label", x=x, y=.96, text="gap")
        annotate_end_review(fig,table);annotate_end_review(fig,table)
        self.assertEqual([t.to_plotly_json() for t in fig.data],before)
        self.assertEqual(fig.layout.xaxis.range,(0.,25.))
        self.assertEqual(len([a for a in fig.layout.annotations if a.name=="physical-cut-review132"]),0)
        self.assertEqual([a.x for a in fig.layout.annotations if a.name=="flexure_unavailable_label"],[12.5])
        self.assertEqual(len(fig.layout.meta["physical_cut_review132"]),2)
        self.assertIn("Resistance: x=0–24.1125 m",coverage_note(fig))
        self.assertEqual(fig.layout.meta["span_coverage"]["series"][0]["series"],"Demand")

    @unittest.skipUnless(os.getenv("CSP109_REAL_PROJECT_JSON"),"Private original project not bundled")
    def test_real_json_original_end_rows_no_solver(self):
        data=json.loads(Path(os.environ["CSP109_REAL_PROJECT_JSON"]).read_text())
        raw=pd.DataFrame(data["metadata"]["workflow_load_tables"]["igird_uls_member_bank"])
        raw=raw.loc[raw["Case Name"].str.startswith("BOBJ1 / Left Exterior Girder /")]
        self.assertEqual(len(raw),464)
        table=endpoint_review(raw,pd.DataFrame(),length=25)
        self.assertEqual(table["Original rows"].tolist(),[8,8])
        self.assertEqual(table["Missing"].tolist(),[8,8])
        p=data["section_parameters"];self.assertEqual(p["igird_end_sections"]["right_end_x_m"],25.)
        self.assertEqual(p["deck_long_rebar_bottom_end_m"],20.)
        right=raw.loc[pd.to_numeric(raw["Station x (m)"]).eq(25)]
        self.assertEqual(sum(right["Case Name"].str.contains("/ Max /")),4)
