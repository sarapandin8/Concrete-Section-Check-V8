"""Orchestration tests only, not native acceptance."""
from pathlib import Path
from unittest.mock import patch
from xml.etree import ElementTree as ET
from zipfile import ZipFile
from io import BytesIO
import json
import pytest
from qa import native_release125 as gate


def evidence(tmp_path,mode='valid'):
    root=ET.Element('testsuites');suite=ET.SubElement(root,'testsuite')
    for index,node in enumerate(gate.NODES):
        if index==0 and mode=='missing':continue
        file,name=node.split('::');c=ET.SubElement(suite,'testcase',classname=Path(file).stem,name=name)
        if index==0:
            if mode in ('skipped','failure','error'):ET.SubElement(c,mode)
            if mode=='wrong_module':c.set('classname','wrong')
            if mode=='wrong_name':c.set('name','wrong')
    path=tmp_path/'junit.xml';ET.ElementTree(root).write(path);return path

@pytest.mark.parametrize('mode',['valid','missing','skipped','failure','error','wrong_module','wrong_name'])
def test_exact_executed_passes(tmp_path,mode):
    assert gate.junit_result(evidence(tmp_path,mode),gate.NODES)['pass']==(mode=='valid')


def read_summary(root):
    zips=list(root.glob('run_*.zip'));assert len(zips)==1
    with ZipFile(zips[0]) as z:
        assert z.testzip() is None
        return json.loads(z.read('QA_GATE_RESULT.json'))


def test_missing_dependencies_fail_closed_and_evidence(tmp_path):
    with patch.object(gate,'dependencies',return_value=({'streamlit':None},['missing'])),patch.object(gate,'run_child',side_effect=AssertionError('must not run child')):
        assert gate.main(['--out',str(tmp_path)])==2
    s=read_summary(tmp_path);assert s['status'].startswith('BLOCKED') and not s['stable_approval'] and s['native_tests']=='NOT RUN'

@pytest.mark.parametrize('stage',['pip','smoke','preflight','no_xml','skipped','no_word','bad_word'])
def test_no_unverified_native_pass(tmp_path,stage):
    def child(args,log,**kw):
        if 'check' in args:return 1 if stage=='pip' else 0
        if 'qa.native_release125_smoke' in args:return 124 if stage=='smoke' else 0
        if stage!='no_xml':
            path=evidence(log.parent,'skipped' if stage=='skipped' else 'valid');path.rename(log.parent/'native.xml')
        if stage=='bad_word':(log.parent/'Deck_Slab_Design_REVIEW.docx').write_bytes(b'invalid')
        return 0
    with patch.object(gate,'dependencies',return_value=({},[])),patch.object(gate,'run_child',side_effect=child):
        args=['--out',str(tmp_path)]+(['--preflight-only'] if stage=='preflight' else [])
        rc=gate.main(args)
    s=read_summary(tmp_path);assert not s['stable_approval'] and not s['engineering_acceptance']
    if stage=='preflight':assert rc==0 and s['native_tests']=='NOT RUN' and s['status'].startswith('PREFLIGHT PASS')
    else:assert rc!=0 and not s['status'].startswith('PASS')


def make_word(path,*,count=5,labels=True,large=True):
    from docx import Document
    from docx.oxml import OxmlElement
    from PIL import Image
    d=Document();d.add_paragraph('REVIEW REQUIRED — Preview FAIL' if labels else 'PASS')
    d.paragraphs[-1]._p.append(OxmlElement('m:oMath'))
    b=BytesIO();Image.new('RGB',(1200,420) if large else (10,10),'blue').save(b,format='PNG')
    for _ in range(count):d.add_picture(BytesIO(b.getvalue()))
    d.save(path)

@pytest.mark.parametrize('mode',['valid','missing','labels','tiny'])
def test_word_structural_audit(tmp_path,mode):
    path=tmp_path/'report.docx';make_word(path,count=4 if mode=='missing' else 5,labels=mode!='labels',large=mode!='tiny')
    if mode=='valid':assert gate.audit_word(path)['embedded_figures']==5
    else:
        with pytest.raises(ValueError):gate.audit_word(path)


def test_successful_orchestration_still_needs_manual_and_engineering_review(tmp_path):
    def child(args,log,**kw):
        if 'pytest' in args:
            evidence(log.parent).rename(log.parent/'native.xml')
            make_word(log.parent/'Deck_Slab_Design_REVIEW.docx')
        return 0
    with patch.object(gate,'dependencies',return_value=({},[])),patch.object(gate,'run_child',side_effect=child):
        assert gate.main(['--out',str(tmp_path)])==0
    s=read_summary(tmp_path)
    assert s['status'].startswith('PASS — scoped') and s['native_tests']['pass']
    assert s['word_audit']['embedded_figures']==5 and len(s['word_sha256'])==64
    assert not s['engineering_acceptance'] and not s['stable_approval'] and s['manual_browser_word_review']=='PENDING'


def test_gate_evidence_identifies_current_release_not_historical_procedure(tmp_path):
    from hashlib import sha256
    manifest=(gate.ROOT/'CURRENT_RELEASE.json').read_bytes()
    with patch.object(gate,'dependencies',return_value=({},['missing'])):
        assert gate.main(['--out',str(tmp_path)])==2
    s=read_summary(tmp_path)
    assert s['release']==json.loads(manifest)['milestone']
    assert s['gate_procedure']==gate.RELEASE
    assert s['release_manifest_sha256']==sha256(manifest).hexdigest()
