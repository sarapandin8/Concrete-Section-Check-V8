"""Read-only presentation contracts. Historical evidence is replayed, not recalculated."""
import copy
import json
import math
from pathlib import Path
import unittest

from concrete_pmm_pro.ui import igird_lifting_review136 as review

ROOT = Path(__file__).resolve().parents[1]

def check(status='Preview FAIL', demand='Tension', actual=4.245, limit=3.480,
          dc=1.220, x=23.5, case='AUTO-LIFT'):
    return {'Stage':'Lifting stage','Status':status,'Controls':demand,'Actual stress (MPa)':actual,
            'Limit stress (MPa)':limit,'Utilization':dc,'Station x (m)':x,'Fiber':'Top','Case Name':case}

def stage_with(*rows):
    # Deliberate non-governing case first; status continues to cover all cases.
    return {'summary':{**rows[0],'Status':'Preview FAIL' if any('FAIL' in r['Status'] for r in rows) else rows[0]['Status']},
            'checks':list(rows),'cases':{r['Case Name']:{} for r in rows}}

class LiftingReview136(unittest.TestCase):
    def test_pdf_failure_summary(self):
        data=stage_with(check())
        before=copy.deepcopy(data)
        decision=review.lifting_decision(data)
        self.assertEqual(decision['status'],'Preview FAIL')
        self.assertAlmostEqual(decision['excess'],.765)
        self.assertEqual(decision['row']['Station x (m)'],23.5)
        self.assertEqual(data,before)

    def test_passing_graph_case_does_not_hide_other_failure(self):
        data=stage_with(check('Preview PASS',actual=1,dc=.287,case='PASS CASE'),check())
        decision=review.lifting_decision(data)
        self.assertEqual(decision['row']['Case Name'],'AUTO-LIFT')
        self.assertEqual(decision['cases'],2)
        self.assertEqual(decision['failed_checks'],1)

    def test_compression_signed_values(self):
        d=review.lifting_decision(stage_with(check(demand='Compression',actual=-24,limit=-20,dc=1.2)))
        self.assertEqual(d['excess'],4)
        self.assertEqual(d['actual'],-24)
        self.assertEqual(d['limit'],-20)

    def test_zero_allowable_infinite_ratio_and_missing(self):
        d=review.lifting_decision(stage_with(check(actual=2,limit=0,dc='∞')))
        self.assertEqual(d['excess'],2)
        self.assertEqual(review.priority(d['row']),(True,math.inf))
        self.assertIsNone(review.lifting_decision(stage_with(check(actual=None)))['excess'])

    def test_review_never_implies_exceedance_or_approval(self):
        d=review.lifting_decision(stage_with(check(status='REVIEW',actual=2,dc=.6)))
        self.assertEqual(d['status'],'REVIEW')
        self.assertIsNone(d['excess'])

    def test_initial_view_selects_failure_but_respects_requested_stage(self):
        rows=[check(),{'Stage':'Service stage','Status':'REVIEW','Utilization':.7}]
        r={'summary':rows,'stages':{x['Stage']:{} for x in rows}}
        self.assertEqual(review.default_stage(r),'Lifting stage')
        self.assertEqual(review.default_stage(r,'Service stage'),'Service stage')
        rows[0]['Status']='Preview PASS'
        self.assertEqual(review.default_stage(r),'Service stage')

    def test_actual_saved_25m_auxiliary_evidence(self):
        evidence=json.loads((ROOT/'qa/evidence/igird_auxrebar113/actual_25m_auxiliary_screen.json').read_text())
        row=next(r for r in evidence['summaries'] if r['stage']=='Lifting stage')
        before=copy.deepcopy(row)
        actions=review.auxiliary_actions(row,final_fc=45)
        self.assertIn('Adding ordinary bars alone',actions[0])
        self.assertIn('45.37 MPa',actions[1])
        self.assertIn('36.00 MPa',actions[1])
        self.assertIn('Above specified final',actions[1])
        self.assertIn('anchorage',actions[-1])
        self.assertEqual(row,before)

    def test_steel_deficit_and_grade_unknown(self):
        r=dict(conditional_dc=.95,potential_steel_sufficient=False,recorded_development_sufficient=False,
               low_tension_zone_classification_review=1, max_additional_area_mm2=514,deficit_x_m=23.5)
        a=review.auxiliary_actions(r)
        self.assertIn('514 mm²',a[0])
        self.assertIn('23.500',a[0])
        r['max_additional_area_mm2']=None
        self.assertIn('steel grade',review.auxiliary_actions(r)[0])

    def test_near_end_is_not_preferred_over_in_range(self):
        trial=[{'status':'NEAR-END REVIEW'},{'status':'CONDITIONAL REVIEW'}]
        self.assertIs(review.first_screen_option(trial),trial[1])
        self.assertIs(review.first_screen_option(trial[:1]),trial[0])
        self.assertIsNone(review.first_screen_option([{'status':'SCREEN EXCEEDS'}]))

    def test_trial_cards_replay_actual_near_end_evidence(self):
        evidence=json.loads((ROOT/'qa/evidence/igird_strengthfirst115/actual_screen_summary.json').read_text())
        trials=evidence['actual_Left_Exterior_Girder']['candidates']
        for trial in trials:
            trial['near_end']=trial['a_m'] < 1.25
        best=review.first_screen_option(trials)
        self.assertEqual(best['status'],'NEAR-END REVIEW')
        cards=review.lifting_trial_cards(best,1.5,.95,45)
        self.assertEqual([c['value'] for c in cards],['0.850 m','≥ 45 MPa','0.949'])
        closest=review.lowest_strength_in_range(trials)
        self.assertEqual(closest['a_m'],1.25)
        self.assertEqual(closest['rounded_targets']['Lifting stage'],48)
        self.assertEqual(closest['status'],'SCREEN EXCEEDS')

    def test_rejected_trial_at_cap_uses_cap_dc_not_hypothetical_dc(self):
        trial={'a_m':1.25,'near_end':False,'status':'SCREEN EXCEEDS',
               'rounded_targets':{'Lifting stage':48},'lifting_dc_at_target':.946,
               'lifting_dc_at_cap':.977}
        cards=review.lifting_trial_cards(trial,1.5,.95,45,at_cap=True)
        self.assertEqual(cards[1]['value'],'≥ 48 MPa')
        self.assertEqual(cards[1]['status'],'danger')
        self.assertIn('exceeds cap',cards[1]['detail'])
        self.assertEqual(cards[2]['value'],'0.977')
        self.assertIn('45 MPa (cap)',cards[2]['detail'])
        self.assertEqual(cards[2]['status'],'warning')
        self.assertIsNone(review.lowest_strength_in_range([dict(trial,near_end=True)]))

    def test_folding_and_scoping_contract(self):
        ui=ROOT/'concrete_pmm_pro/ui'
        workspace=(ui/'igird_sls53_workspace.py').read_text()
        aux=(ui/'igird_auxrebar113.py').read_text()
        opts=(ui/'igird_strengthfirst115.py').read_text()
        self.assertIn('igird_auxrebar113.render(result, stage=stage)',workspace)
        self.assertIn("if stage == 'Lifting stage':\n        from . import igird_strengthfirst115",workspace)
        self.assertIn("stage not in STAGES:return",aux)
        self.assertIn("'Auxiliary reinforcement / Code basis and station audit',expanded=False",aux)
        self.assertIn("'Alternative search settings',expanded=False",opts)
        self.assertIn("'All evaluated positions / Calculation basis',expanded=False",opts)
        self.assertIn("Near-end research only",opts)

if __name__=='__main__':unittest.main()
