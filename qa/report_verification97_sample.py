"""Build a scoped report-only visual fixture. No native figure export claimed."""
from pathlib import Path
from unittest.mock import patch
import pandas as pd
from tests.test_report_verification97 import report,source
from concrete_pmm_pro.reporting.workflow_reports import equations, control, serviceability
from concrete_pmm_pro.reporting.bg40_word import build_bg40_word_report,build_evidence_zip
from concrete_pmm_pro.reporting.report_models import ReportMetadata
from tests.test_rc_pmm_solver import _sample_analysis_input
from concrete_pmm_pro.core.models import LoadCase
from concrete_pmm_pro.serviceability import run_gross_section_sls_stress_check,ServiceabilitySettings


def run(directory):
    out=Path(directory);out.mkdir(parents=True,exist_ok=True)
    r=report();r.workflow_label='Bridge Beam Girder';r.metadata=ReportMetadata(report_title='Calculation Report — Verification QA',project_name='Hypothetical test inputs',note='Synthetic shear rows; SLS computed by the existing section solver. Not for design use.',revision='QA97');r.chapters=[r.chapters[6],r.chapters[7]]
    r0=report();model=_sample_analysis_input();model.load_cases=[LoadCase(name='SLS QA',Pu_N=500000,Mux_Nmm=80000000,load_type='SLS')];summary=run_gross_section_sls_stress_check(model,ServiceabilitySettings(enabled=True));serviceability(r0,{'serviceability_summary':summary},False)
    c=r.chapters[0];c.title='ULS Shear — Stored Example';c.status='FAIL';row=source().iloc[0].to_dict();control(r,'Shear','FAIL',row,'Synthetic shear QA',r.code,analysis_utilization='Strength 0.500; Detailing 1.800',decision_reason='Hypothetical detailing failure');equations(c,row,'Shear | Analysis governing row',r.code);c.table('Stored shear rows',source(),'Synthetic QA fixture');r.chapters[1]=r0.chapters[7];r.chapters[1].title='SLS Stress — Calculated Example';r.controls=pd.concat([r.controls,r0.controls],ignore_index=True);r.raw_tables.update(r0.raw_tables);r.raw_tables['Synthetic shear source']=source();r.status='FAIL';r.warnings=['QA only; figures intentionally omitted in this document.']
    with patch('concrete_pmm_pro.reporting.bg40_word.source_signature',return_value='qa'):
        b=build_bg40_word_report(r,{},include_figures=False,compact=True)
    (out/'Verification_Example.docx').write_bytes(b)
    (out/'Verification_Evidence.zip').write_bytes(build_evidence_zip(r,b))

if __name__=='__main__':
    import sys
    run(sys.argv[1])
