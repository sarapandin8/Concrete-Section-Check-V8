"""Isolated native release gate for current Deck workflow; never installs or deploys.
Run with Python 3.12 and the repository's requirements. No Streamlit stubs or
replacement images. Engineering acceptance and manual browser/Word review are separate.
"""
from __future__ import annotations
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from xml.etree import ElementTree as ET
from zipfile import ZipFile, ZIP_DEFLATED
from hashlib import sha256

ROOT = Path(__file__).resolve().parents[1]
RELEASE = 'SLAB.NATIVE125'
NODES = (
    'tests/test_slab_project74.py::test_actual_app_restores_ready_inputs_without_excel_then_clear_survives_save_load',
    'tests/test_slab_project74.py::test_import_refreshes_sidebar_download_before_the_user_saves_the_project',
    'tests/test_slab_shell56_ui.py::test_actual_calculate_filters_stale_inputs_and_json_restore',
    'tests/test_slab_design66_ui.py::test_proposal_is_folded_and_read_only_through_filters_and_report',
    'tests/test_slab_design66_ui.py::test_ballast_form_reuses_existing_proposal_and_keeps_navigation',
    'tests/test_slab_native125_ui.py::test_native_integrated_deck_word',
)


def dependencies():
    from qa.report_chartparity100_native import preflight
    installed, issues = preflight()
    if sys.version_info[:2] != (3, 12):
        issues.append('Expected isolated Python 3.12; found '+sys.version.split()[0])
    if installed.get('pandas') != '2.2.3':
        issues.append('Expected pandas 2.2.3 on Python 3.12')
    return installed, issues


def junit_result(path, expected):
    """Only exact executed passes count; skipped or absent tests are blockers."""
    root = ET.parse(path).getroot()
    cases = list(root.iter('testcase'))
    failed = sum(c.find('failure') is not None or c.find('error') is not None for c in cases)
    skipped = sum(c.find('skipped') is not None for c in cases)
    names = [(c.get('classname','').split('.')[-1],c.get('name')) for c in cases]
    wanted = [(Path(n.split('::')[0]).stem,n.rsplit('::',1)[1]) for n in expected]
    return {'executed':len(cases),'failed':failed,'skipped':skipped,
            'expected':len(wanted),'identities_match':sorted(names)==sorted(wanted),
            'pass': sorted(names)==sorted(wanted) and not failed and not skipped}



def audit_word(path):
    """Independent structural check of native download, never a visual approval."""
    from docx import Document
    from PIL import Image
    from io import BytesIO
    with ZipFile(path) as z:
        if z.testzip() is not None or len(z.namelist())!=len(set(z.namelist())):
            raise ValueError('Invalid Word ZIP')
    d=Document(path)
    if len(d.inline_shapes)!=5 or not d._element.xpath('.//m:oMath'):
        raise ValueError('Expected five native figures and editable equations')
    body=' '.join(p.text for p in d.paragraphs)
    if 'REVIEW REQUIRED' not in body or 'Preview FAIL' not in body:
        raise ValueError('Engineering review / failure labels missing')
    sizes=[]
    for pic in d.inline_shapes:
        rid=pic._inline.graphic.graphicData.pic.blipFill.blip.embed
        with Image.open(BytesIO(d.part.related_parts[rid].blob)) as im:
            if im.format!='PNG' or im.width<1200 or im.height<400:
                raise ValueError('Unexpected report image format or resolution')
            sizes.append(list(im.size));im.verify()
    return {'embedded_figures':len(sizes),'image_sizes_px':sizes,'sha256':sha256(path.read_bytes()).hexdigest(), 'visual_review':'PENDING'}


def run_child(args, log, *, timeout=1200, env=None):
    with log.open('wb') as output:
        try:
            return subprocess.run(args,cwd=ROOT,stdout=output,stderr=subprocess.STDOUT,
                                  timeout=timeout,env=env).returncode
        except subprocess.TimeoutExpired:
            output.write(b'\nTIMEOUT: child did not finish.\n')
            return 124


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out',type=Path,default=ROOT/'QA_NATIVE125_OUTPUT')
    parser.add_argument('--preflight-only',action='store_true')
    args=parser.parse_args(argv)
    args.out.mkdir(parents=True,exist_ok=True)
    out=Path(tempfile.mkdtemp(prefix='run_',dir=args.out.resolve()))
    summary={'release':RELEASE,'timestamp_utc':datetime.now(timezone.utc).isoformat(),
             'python':sys.version,'executable':sys.executable,'native_tests':'NOT RUN',
             'engineering_acceptance':False,'stable_approval':False,'real_project_verified':False,
             'manual_browser_word_review':'PENDING','scope':'Synthetic fixture; native scoped UI / Word acceptance only'}
    rc=2
    try:
        manifest=(ROOT/'CURRENT_RELEASE.json').read_bytes()
        milestone=json.loads(manifest)['milestone']
        if not isinstance(milestone,str) or not milestone:raise ValueError('Invalid release manifest')
        summary.update(release=milestone,gate_procedure=RELEASE,release_manifest_sha256=sha256(manifest).hexdigest())
        installed,issues=dependencies();summary.update(installed=installed,blockers=issues)
        if issues:summary['status']='BLOCKED — dependencies'
        else:
            check=run_child([sys.executable,'-m','pip','check'],out/'pip_check.log',timeout=60)
            if check:summary.update(status='BLOCKED — pip check',pip_check_exit=check)
            else:
                # Run renderer smoke in child so a renderer hang cannot freeze the gate.
                smoke=run_child([sys.executable,'-m','qa.native_release125_smoke',str(out)],out/'smoke.log',timeout=180)
                summary['smoke_exit']=smoke
                if smoke:summary['status']='BLOCKED — native smoke'
                elif args.preflight_only:summary['status']='PREFLIGHT PASS — native tests not run';rc=0
                else:
                    env={**os.environ,'CSP125_NATIVE_OUT':str(out),'PYTHONDONTWRITEBYTECODE':'1'}
                    code=run_child([sys.executable,'-m','pytest','-q','-p','no:cacheprovider',f'--junitxml={out / "native.xml"}',*NODES],out/'native.log',env=env)
                    result=junit_result(out/'native.xml',NODES) if (out/'native.xml').is_file() else {'pass':False,'error':'Missing JUnit evidence'}
                    summary.update(native_tests=result,native_exit=code)
                    artifact=out/'Deck_Slab_Design_REVIEW.docx'
                    if code==0 and result['pass'] and artifact.is_file():
                        summary['word_audit']=audit_word(artifact)
                        summary.update(status='PASS — scoped native acceptance; manual and engineering gates pending',word_sha256=summary['word_audit']['sha256']);rc=0
                    else:summary['status']='FAIL — native acceptance';rc=1
    except Exception as exc:
        summary.update(status='BLOCKED — gate error',error=f'{type(exc).__name__}: {exc}')
    (out/'QA_GATE_RESULT.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2),encoding='utf-8')
    package=out.with_suffix('.zip')
    with ZipFile(package,'x',ZIP_DEFLATED) as z:
        for p in sorted(out.rglob('*')):
            if p.is_file():z.write(p,p.relative_to(out).as_posix())
    print(json.dumps(summary,ensure_ascii=False,indent=2));print(f'QA evidence: {package}')
    return rc

if __name__=='__main__':raise SystemExit(main())
