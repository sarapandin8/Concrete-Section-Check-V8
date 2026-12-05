"""Source coverage and presentation checks. No fake capacity/solver results."""
import unittest, os, json
from pathlib import Path
import pandas as pd
import plotly.graph_objects as go
from concrete_pmm_pro.visualization.igird_shear_span133 import gaps, zone_diagram_demands, annotate_layout, ACTIONS
from concrete_pmm_pro.visualization.span_coverage import show_span, coverage_note
from concrete_pmm_pro.analysis.igird_modelsync109 import resize_template_zones, SHEAR, ZONES

def schedule():
    return pd.DataFrame([dict(Active=True,Zone=z,x_start_m=a,x_end_m=b,Spacing_mm=s,
       Note='Template zone — verify') for z,a,b,s in zip(ZONES,[0,1.5,6,14,18.5],[1.5,6,14,18.5,20],[70,100,200,100,70])])

class FullSpanTests(unittest.TestCase):
    def test_strict_axis_preserves_outside_source(self):
        fig=go.Figure(go.Scatter(name="Top fiber",x=[-1,0,15,25,26],y=[7,1,None,3,8]))
        before=fig.data[0].to_plotly_json()
        show_span(fig,25,strict_model_span=True)
        self.assertEqual(fig.layout.xaxis.range,(0,25))
        self.assertEqual(fig.data[0].to_plotly_json(),before)
        self.assertIn('2 station(s) outside model span',coverage_note(fig))
        self.assertIn('1 unavailable station(s)',coverage_note(fig))
    def test_schedule_gap_and_annotations(self):
        z=schedule()
        self.assertEqual(gaps(z,25),[(20,25)])
        fig=go.Figure(go.Scatter(x=[0,19.675],y=[200,250],name='±φTn'))
        before=fig.data[0].to_plotly_json()
        annotate_layout(fig,z,length=25);annotate_layout(fig,z,length=25)
        self.assertEqual(fig.layout.meta['shear_layout133']['gaps'],[(20,25)])
        self.assertEqual(fig.data[0].to_plotly_json(),before)
        self.assertEqual(sum(s.type=='rect' for s in fig.layout.shapes),1)
    def test_samples_bracketed_same_case_only(self):
        source=pd.DataFrame([{'Case Name':case,'Station x (m)':x,**{k:x*2+offset for k in ACTIONS}}
                            for case,offset in [('A',0),('B',100)] for x in (0.,10.,25.)])
        before=source.copy(deep=True)
        sampled=zone_diagram_demands(source,schedule(),length=25)
        pd.testing.assert_frame_equal(source,before)
        added=sampled[sampled['__Zone sample'].eq(True)]
        self.assertTrue(any(abs(added['Station x (m)']-19.999999)<1e-9))
        self.assertTrue(all(added['Station x (m)']<=20))
        for _,r in added.iterrows():
            self.assertAlmostEqual(r['Vuy'],2*r['Station x (m)']+(100 if r['Case Name']=='B' else 0))
        self.assertTrue(any(abs(added['Station x (m)']-1.500001)<1e-9))
    def test_no_extrapolation_or_ambiguous_case(self):
        src=pd.DataFrame([{'Case Name':'A','Station x (m)':x,**{k:x for k in ACTIONS}} for x in (3.,17.)])
        a=zone_diagram_demands(src,schedule(),length=25)
        self.assertTrue(a['Station x (m)'].between(3,17).all())
        src=pd.concat([src,src.iloc[[0]].assign(Vuy=999)],ignore_index=True)
        pd.testing.assert_frame_equal(src,zone_diagram_demands(src,schedule(),length=25))
    def test_resize_template_preserves_steel_and_custom_layout(self):
        z=schedule();state={SHEAR:z.copy()}
        self.assertTrue(resize_template_zones(state,20.,25.))
        self.assertEqual(gaps(state[SHEAR],25),[])
        self.assertEqual(state[SHEAR]['x_end_m'].tolist(),[1.5,6.,19.,23.5,25.])
        self.assertEqual(state[SHEAR]['Spacing_mm'].tolist(),z['Spacing_mm'].tolist())
        self.assertEqual(state[SHEAR]['Note'].tolist(),z['Note'].tolist())
        custom=z.copy();custom.loc[0,'Note']='Drawing schedule'
        state={SHEAR:custom};self.assertFalse(resize_template_zones(state,20.,25.))
        pd.testing.assert_frame_equal(state[SHEAR],custom)
    @unittest.skipUnless(os.getenv('CSP109_REAL_PROJECT_JSON'),'Private original JSON not bundled')
    def test_actual_json_source_and_zone_coverage(self):
        d=json.loads(Path(os.environ['CSP109_REAL_PROJECT_JSON']).read_text());m=d['metadata']
        span=m['beam_girder_system_settings']['span_length_m']
        self.assertEqual(span,25)
        z=pd.DataFrame(m[SHEAR]);self.assertEqual(gaps(z,span),[(20.,25.)])
        src=pd.DataFrame(m['workflow_load_tables']['igird_uls_member_bank'])
        self.assertEqual(len(src),928)
        samples=zone_diagram_demands(src,z,length=span)
        self.assertGreater(len(samples),len(src))
        self.assertEqual(samples['Case Name'].nunique(),32)
        self.assertEqual((samples['Station x (m)'].min(),samples['Station x (m)'].max()),(0.,25.))
        s=pd.DataFrame(m['workflow_load_tables']['igird_sls_member_bank'])
        self.assertEqual(len(s),348)
        sx=pd.to_numeric(s['Station x (m)']);self.assertEqual((sx.min(),sx.max()),(0.,25.))
        for g in m['girder_deflect70_input']['girders']:
            x=[r['Girder Distance'] for r in g['rows']]
            self.assertEqual((min(x),max(x)),(0.,20.)) # stale external deflection, must not rescale

    @unittest.skipUnless(os.getenv('CSP109_REAL_PROJECT_JSON'),'Private original JSON not bundled')
    def test_stale_service_deflection_does_not_block_calculated_stages(self):
        from concrete_pmm_pro.serviceability import girder_deflect70 as engine
        from concrete_pmm_pro.visualization.girder_deflect70 import figure
        m=json.loads(Path(os.environ['CSP109_REAL_PROJECT_JSON']).read_text())['metadata']
        state={'girder_deflect70_input':m['girder_deflect70_input']}
        # Synthetic calculated stage curves, actual imported service source.
        source=pd.DataFrame([{'Stage':stage,'Curve':'Illustrative test curve','Station x (m)':x,'Deflection (mm)':v}
            for stage in engine.STAGES[:2] for x,v in [(0.,0.),(12.5,1.),(25.,0.)]])
        with self.assertRaisesRegex(ValueError,'imported Girder Distance'):
            engine.calculate(state,source,25.)
        result=engine.calculate(state,source,25.,allow_partial_service=True)
        self.assertFalse(result['service_available'])
        self.assertEqual(len(result['service_span_issues']),2)
        self.assertEqual(result['girders'],[])
        self.assertEqual(set(result['curves'].Stage),set(engine.STAGES[:2]))
        self.assertEqual(figure(result,engine.STAGES[2]).layout.xaxis.range,(0.,25.))
