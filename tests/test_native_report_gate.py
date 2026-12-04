"""Independent archive-gate tests; synthetic images, not a native export."""
import json
from io import BytesIO
from zipfile import ZipFile, ZIP_DEFLATED
from unittest.mock import patch
import pytest
from docx import Document
from PIL import Image
from qa import native_report_gate as gate


def package():
    doc=Document(); doc.core_properties.identifier=f'CSP:{gate.RELEASE}:signature-1'
    register=[]; images={}
    for i in (1,2):
        b=BytesIO(); Image.new('RGB',(10,12),'red' if i==1 else 'blue').save(b,format='PNG'); raw=b.getvalue()
        pic=doc.add_picture(BytesIO(raw)); pic._inline.docPr.set('descr',f'Figure 7.{i}: Chart {i}')
        register.append({'number':f'7.{i}','title':f'Chart {i}','status':'EMBEDDED','image_sha256':gate.digest(raw),'spec':{'native_figure':True},'analysis_figure_sha256':'a'*64,'print_figure_sha256':'a'*64})
        images[f'figures/Figure_7_{i}.png']=raw
    b=BytesIO(); doc.save(b); word=b.getvalue()
    return word, {'Calculation_Report_BG40.docx':word,'Provenance.json':json.dumps({'version':gate.RELEASE,'signature':'signature-1','word_sha256':gate.digest(word),'solver_recalculation':False,'status':'FAIL'}).encode(),'Figure_Register.json':json.dumps(register).encode(),**images}


def archive(data):
    buf=BytesIO()
    with ZipFile(buf,'w',ZIP_DEFLATED) as z:
        for name,value in data.items(): z.writestr(name,value)
    return buf.getvalue()


def test_good_pair_preserves_engineering_fail():
    word,data=package(); result=gate.audit_pair(word,archive(data),expected_native=2,exact=True)
    assert result['native_figures']==result['embedded_figures']==2
    assert result['engineering_status']=='FAIL' and result['visual_review']=='PENDING'


@pytest.mark.parametrize('fault,match',[
    ('word','Word payload mismatch'),('version','Wrong report version'),('signature','source signature mismatch'),('image','PNG differs'),('hash','image hash mismatch'),('figure','Unknown or repeated'),('figure_digest','Native figure digest mismatch'),('missing','Missing/unembedded'),('extra','Unregistered evidence image'),('duplicate','Duplicate figure identity'),('solver','no-solver declaration')])
def test_mismatches_rejected(fault,match):
    word,data=package(); rows=json.loads(data['Figure_Register.json']); prov=json.loads(data['Provenance.json'])
    if fault=='word':data['Calculation_Report_BG40.docx']=b'wrong'
    if fault=='version':prov['version']='older'
    if fault=='signature':prov['signature']='different'
    if fault=='image':data['figures/Figure_7_1.png']=data['figures/Figure_7_2.png']
    if fault=='hash':rows[0]['image_sha256']='0'*64
    if fault=='figure':rows[0]['title']='wrong'
    if fault=='figure_digest':rows[0]['print_figure_sha256']='b'*64
    if fault=='missing':rows[0]['status']='MISSING'
    if fault=='extra':data['figures/extra.png']=b'bad'
    if fault=='duplicate':rows[0]['number']=rows[1]['number']
    if fault=='solver':prov['solver_recalculation']=True
    data['Figure_Register.json']=json.dumps(rows).encode();data['Provenance.json']=json.dumps(prov).encode()
    with pytest.raises(ValueError,match=match):gate.audit_pair(word,archive(data),expected_native=2)


def test_native_count_gate():
    word,data=package()
    with pytest.raises(ValueError,match='native figure count'):gate.audit_pair(word,archive(data),expected_native=3)


def test_blocked_preflight_creates_fresh_zip_each_run(tmp_path):
    with patch('qa.report_chartparity100_native.preflight',return_value=({},['missing runtime'])),patch.object(gate,'smoke',side_effect=AssertionError('must not run')):
        assert gate.main(['--out',str(tmp_path)])==2
        assert gate.main(['--out',str(tmp_path)])==2
    outputs=list(tmp_path.glob('*.zip'));assert len(outputs)==2
    for path in outputs:
        with ZipFile(path) as z:
            assert z.namelist()==['QA_GATE_RESULT.json']
            result=json.loads(z.read('QA_GATE_RESULT.json'))
            assert result['status']=='BLOCKED — runtime' and result['stable_approval'] is False


def test_smoke_failure_never_runs_child(tmp_path):
    with patch('qa.report_chartparity100_native.preflight',return_value=({},[])),patch.object(gate,'smoke',side_effect=RuntimeError('render failed')),patch.object(gate,'run_case',side_effect=AssertionError('must not run')):
        assert gate.main(['--out',str(tmp_path)])==2
    with ZipFile(next(tmp_path.glob('*.zip'))) as z:
        result=json.loads(z.read('QA_GATE_RESULT.json'));assert result['status']=='BLOCKED — native smoke failed'


def test_one_failure_does_not_hide_other_case(tmp_path):
    with patch('qa.report_chartparity100_native.preflight',return_value=({},[])),patch.object(gate,'smoke',return_value={'status':'PASS'}),patch.object(gate,'run_case',side_effect=[ValueError('bad'),{'status':'PASS — report-button integration only'}]) as runner:
        assert gate.main(['--out',str(tmp_path)])==1
        assert runner.call_count==2
    with ZipFile(next(tmp_path.glob('*.zip'))) as z:
        result=json.loads(z.read('QA_GATE_RESULT.json'));assert result['status']=='FAIL — integration' and result['tests']['igirder']['status'].startswith('PASS')
