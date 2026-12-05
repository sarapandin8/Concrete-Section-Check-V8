"""Replay the exact distributed files through production import/analysis APIs.
No UI, native renderer, or real project acceptance is implied.
"""
from pathlib import Path
from io import BytesIO
from hashlib import sha256
import json,sys
import pandas as pd
from concrete_pmm_pro.io import slab_shell_import as imp, project_io as project
from concrete_pmm_pro.analysis import slab_review68 as review, slab_integrated122 as integrated, slab_crack121 as crack, slab_detailopt129 as construct
from concrete_pmm_pro.reporting import slab_report123 as report

ROOT=Path(__file__).resolve().parents[3]
FIX=ROOT/'UAT131'/'fixtures'

def file(name):
    f=BytesIO((FIX/name).read_bytes());f.name=name;return f

def replay():
    s={};project.apply_project_to_session_state(project.project_from_json((FIX/'01_QA_Project_Inputs.json').read_text(encoding='utf-8')),s)
    assert imp.current_package(s) is None, 'Blank fixture must require manual import'
    u=file('02_QA_ULS_and_Geometry.xlsx');package=imp.parse_files([u]);assert package.ready,package.errors
    s[imp.BANK_KEY]=package;s[imp.PENDING_KEY]=package.signature
    original=package.tables['forces'].copy(deep=True)
    r=review.calculate(s);s[review.RESULT_KEY]=r
    p=s['section_parameters'];f=file('03_QA_Service.xlsx');rows,cov=crack.service_rows(package,f.getvalue(),f.name)
    assert len(r['rows'])==64 and len(rows)==16
    q=integrated.search(r,rows,cov,p,construction=construct.DEFAULT)
    b=q['trials'][0];assert q['complete_coverage'] and b['uls_dc']<1<b['sls_dc'] and not b['eligible']
    assert all(t['status']=='REVIEW REQUIRED' for t in q['trials'] if t['eligible'])
    sig=(integrated.VERSION,r['fingerprint'],sha256(f.getvalue()).hexdigest(),2,True,1.,None,(),construct.DEFAULT)
    saved={'signature':sig,'study':q,'zone':None,'service_filename':f.name};s[report.KEY]=saved
    assert report.current(s) is not None
    # Source mismatch and report stale guards exercised on the actual UAT inputs.
    miss=file('04_QA_Service_Missing_Corner.xlsx');mr,mc=crack.service_rows(package,miss.getvalue(),miss.name)
    bad=integrated.search(r,mr,mc,p,construction=construct.DEFAULT)
    assert not bad['complete_coverage'] and not any(t['eligible'] for t in bad['trials'])
    try:crack.service_rows(package,u.getvalue(),u.name)
    except ValueError as e:rejected=str(e)
    else:raise AssertionError('ULS accepted as service')
    pd.testing.assert_frame_equal(original,package.tables['forces'],check_exact=True)
    saved_text=project.project_to_json(project.project_from_session_state(s));restored={}
    project.apply_project_to_session_state(project.project_from_json(saved_text),restored)
    assert imp.current_package(restored) is not None and report.current(restored) is None and report.KEY not in restored
    rr=review.calculate(restored);pd.testing.assert_frame_equal(r['rows'],rr['rows'],check_exact=True)
    old=p['deck_fc_MPa'];p['deck_fc_MPa']=40.;assert report.current(s) is None;p['deck_fc_MPa']=old
    cc=construct.compare(r,q,None,construct.DEFAULT)
    return {'scope':'Synthetic QA files replayed via production APIs; not native UI or independent design validation',
      'release':integrated.VERSION,'project_name':s['project_name'],'fixture_sha256':{x.name:sha256(x.read_bytes()).hexdigest() for x in sorted(FIX.iterdir()) if x.is_file()},
      'source':{'elements':len(r['geometry'].elements),'uls_records':len(r['rows']),'service_records':len(rows),'uls_cases':sorted(r['rows'].OutputCase.unique().tolist()),'sls_cases':sorted(rows.OutputCase.unique().tolist()),'thickness_mm':sorted(r['rows']['Thickness (mm)'].unique().tolist()),'excluded_uls':int(r['excluded_rows']),'complete_coverage':q['complete_coverage']},
      'settings':{'target':1.,'exposure_class':2,'construction_preferences':list(construct.DEFAULT),'zoning':False},
      'baseline':{'uls_dc':float(b['uls_dc']),'sls_dc':float(b['sls_dc']),'status':b['status']},
      'catalogue':{'trials':len(q['trials']),'within_numeric_limits':sum(t['eligible'] for t in q['trials']),'construction_matches':int(cc['Preferences met'].sum()) if not cc.empty else 0},
      'negative_control':{'service_records':len(mr),'missing_corners':int(mc['Missing corners'].sum()),'complete_coverage':bad['complete_coverage'],'eligible':sum(t['eligible'] for t in bad['trials']),'uls_as_service_rejection':rejected},
      'guards':{'source_unchanged':True,'stale_material_blocks_report':True,'save_load_uls_restored':True,'save_load_service_study_not_restored':True,'recomputed_native_rows_equal':True},'native_ui':'NOT RUN','engineering_acceptance':False}

if __name__=='__main__':print(json.dumps(replay(),ensure_ascii=False,indent=2))
