"""Graph-only user-specified cut-end zeros; actual strength remains untouched."""
import os, json, math, unittest
from pathlib import Path
import pandas as pd
import plotly.graph_objects as go
from concrete_pmm_pro.visualization.igird_cut_zero133 import close_cut_ends
from concrete_pmm_pro.visualization.span_coverage import show_span, uls_series, coverage_note
from concrete_pmm_pro.visualization.igird_endcapacity132 import decision, endpoint_review


class CutZeroTests(unittest.TestCase):
    def test_close_asymmetric_real_end_values(self):
        f=go.Figure([go.Scatter(name="Mux Max C1",x=[0.,25.],y=[219.0359,.4748]),
                     go.Scatter(name="φMn",x=[0.,.325,24.1125,25.],y=[215.,2200.,5900.,math.nan],
                                customdata=[["U1A"]]*4,connectgaps=False)])
        show_span(f,25,select=uls_series)
        orig_note=coverage_note(f); raw=f.data[0].to_plotly_json()
        close_cut_ends(f,length=25)
        self.assertEqual(f.data[0].to_plotly_json(),raw)
        self.assertEqual(list(f.data[1].y),[None,2200.,5900.,None])
        c=[t for t in f.data if t.name=="Cut-end closure (0)"]
        self.assertEqual([list(t.x) for t in c],[[0.,.325],[24.1125,25.]])
        self.assertEqual([list(t.y) for t in c],[[0.,2200.],[5900.,0.]])
        self.assertTrue(all(t.line.dash=="dot" for t in c))
        self.assertEqual(f.layout.meta["cut_zero_plot133"]["original_ends"][0]["ends"],[
            {"x_m":0.,"calculated_phiMn_kNm":215.},{"x_m":25.,"calculated_phiMn_kNm":None}])
        self.assertEqual(coverage_note(f),orig_note)
        before=len(f.data);close_cut_ends(f,length=25);self.assertEqual(len(f.data),before)

    def test_do_not_bridge_missing_near_end_or_midspan(self):
        f=go.Figure(go.Scatter(name="φMn",x=[0.,1.,2.,4.,5.],y=[0.,None,100.,None,1.]))
        close_cut_ends(f,length=5)
        c=[t for t in f.data if t.name=="Cut-end closure (0)"]
        self.assertEqual([list(t.x) for t in c],[[0.],[5.]])
        self.assertEqual(list(f.data[0].y),[None,None,100.,None,None])

    def test_no_capacity_no_closure(self):
        f=go.Figure(go.Scatter(name="Demand Mux",x=[0,25],y=[0,10]))
        close_cut_ends(f,length=25);self.assertEqual(len(f.data),1)
        self.assertNotIn("cut_zero_plot133",f.layout.meta or {})

    def test_distinct_occurrences_and_negative_direction(self):
        f=go.Figure([go.Scatter(name="φMn",x=[.3,24.1],y=[-100,-200],customdata=[["Min C1"]]*2),
                     go.Scatter(name="φMn",x=[.4,24.2],y=[110,210],customdata=[["Max C2"]]*2)])
        close_cut_ends(f,length=25)
        c=[t for t in f.data if t.name=="Cut-end closure (0)"]
        self.assertEqual([list(t.y) for t in c],[[0.,-100.],[-200.,0.],[0.,110.],[210.,0.]])
        self.assertEqual(sum(t.showlegend is not False for t in c),1)

    def test_zero_end_convention_does_not_clear_failure(self):
        source=pd.DataFrame({"Case Name":["A","A","A"],"Station x (m)":[0.,12.,25.]})
        result=pd.DataFrame({"Case":["A"]*3,"Station x (m)":[0.,12.,25.],
            "Capacity kN-m":[250.,1000.,math.nan],"Utilization value":[.1,.5,math.inf],
            "Status":["REVIEW","REVIEW","FAIL"],"Numerical status":["PASS","PASS","NO EQUILIBRIUM"]})
        before=result.copy(deep=True)
        fig=go.Figure(go.Scatter(name="φMn",x=result["Station x (m)"],y=result["Capacity kN-m"]))
        close_cut_ends(fig,length=25)
        pd.testing.assert_frame_equal(result,before)
        self.assertEqual(decision(result)["status"],"FAIL")
        self.assertEqual(endpoint_review(source,result,length=25).iloc[1]["No equilibrium"],1)

    @unittest.skipUnless(os.getenv("CSP109_REAL_PROJECT_JSON"),"Private original project not bundled")
    def test_actual_source_station_coordinates_with_illustrative_capacity(self):
        data=json.loads(Path(os.environ["CSP109_REAL_PROJECT_JSON"]).read_text())
        raw=pd.DataFrame(data["metadata"]["workflow_load_tables"]["igird_uls_member_bank"])
        raw=raw.loc[raw["Case Name"].str.startswith("BOBJ1 / Left Exterior Girder /") & raw["Case Name"].str.contains("/ U1A /") & raw["Case Name"].str.contains("/ Max /")]
        fig=go.Figure()
        for case, group in raw.groupby("Case Name"):
            x=sorted(pd.to_numeric(group["Station x (m)"]).tolist())
            # Chart geometry only. Artificial interior values; not a solver replay.
            y=[math.nan if v==25 else 1000. for v in x]
            fig.add_trace(go.Scatter(name="φMn",x=x,y=y,customdata=[[case]]*len(x)))
        close_cut_ends(fig,length=25)
        c=fig.layout.meta["cut_zero_plot133"]["connections"]
        self.assertTrue(all(a["connected"] for a in c))
        self.assertTrue(any(a["x"][-1]==25. and a["y"][-1]==0. for a in c))
        self.assertTrue(any(a["x"][0]==0. and a["y"][0]==0. for a in c))
