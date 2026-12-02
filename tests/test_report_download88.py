"""Prepared browser downloads and concise source labels without lost identity."""
import base64
from io import BytesIO
import json
import os
from pathlib import Path
import subprocess
from unittest.mock import patch
from zipfile import ZipFile

from docx import Document
import pandas as pd
import pytest

from concrete_pmm_pro.reporting.compact_report import compact_rows
from concrete_pmm_pro.reporting.report_text import ReportText, compact_existing_word, concise_parameters, parameter_rows, redundant_span_table
from concrete_pmm_pro.ui import report_download as download
from test_report_runtime83 import report_app
from concrete_pmm_pro.ui import bg40_report as ui


def case(name='U1A', step='Max', side='After', file='Loads.xlsx', member='Interior Girder 2'):
    return (f'BOBJ1 / {member} / {file} [cf179883] / BOBJ1 / {member} / '
            f'{name} / Combination / Bridge Object Girder Forces / {step} / {side} / set 1')


def test_long_cases_keep_distinct_source_case_step_and_station_side():
    formatter=ReportText()
    assert formatter.shorten(case())=='U1A · Max/After · set 1 [S01]'
    assert 'Min/Before' in formatter.shorten(case(step='Min',side='Before'))
    assert '[S01]' in formatter.shorten(case(name='U2A'))
    assert '[S02]' in formatter.shorten(case(file='Other.xlsx'))
    assert '[S03]' in formatter.shorten(case(member='Left Exterior Girder'))
    assert formatter.records()[0]['File']=='Loads.xlsx'
    assert formatter.records()[0]['SHA256']=='cf179883'
    assert formatter.shorten('Unfamiliar case / preserve full identity')=='Unfamiliar case / preserve full identity'


def test_governing_note_has_bounded_length_for_hundreds_of_source_groups():
    rows=pd.DataFrame({'Case':[case()]*368, 'Status':['FAIL']*184+['REVIEW']*184,
                       'Utilization':range(368)})
    result,note=compact_rows(rows)
    assert len(note)<60 and '368' in note and 'Loads.xlsx' not in note
    assert set(result.Status)=={'FAIL','REVIEW'}
    assert result.Utilization.max()==367


def test_source_metadata_is_concise_but_actual_actions_and_source_gates_remain():
    text='Source file = Loads.xlsx; Source Mux kN-m = 5123.11; Source coupling = CONCURRENT — DECLARED'
    assert concise_parameters(text)=='Source Mux kN-m = 5123.11; Source coupling = CONCURRENT — DECLARED'
    rows=pd.DataFrame({'Parameter':['Source file','Source SHA256','Source Mux kN-m','Source coupling'],
                       'Value':['Loads.xlsx','abc',5123.11,'CONCURRENT — DECLARED']})
    kept=parameter_rows(rows)
    assert list(kept.Parameter)==['Source Mux kN-m','Source coupling']
    assert kept.Value.iloc[0]==5123.11
    assert redundant_span_table('5.1 ULS actions for Interior Girder')
    assert redundant_span_table('Shear + Torsion along span for Interior Girder')
    assert not redundant_span_table('10.1 Deck component checks')


def test_cleaning_existing_word_preserves_math_media_styles_and_failures(tmp_path):
    from test_word_report_export import _one_pixel_png
    from docx.oxml import OxmlElement
    original=Document();original.add_paragraph('Report status: FAIL')
    original.add_paragraph('Governing rows: 48 of 368. Each case/stage/status group is retained; '+case()*30)
    original.add_paragraph('Source: stored analysis')
    p=original.add_paragraph(case());math=OxmlElement('m:oMath');run=OxmlElement('m:r');text=OxmlElement('m:t')
    text.text='D/C = 123.456789 / 234.567890';run.append(text);math.append(run);p._p.append(math)
    original.add_picture(BytesIO(_one_pixel_png()))
    table=original.add_table(rows=1,cols=3)
    for cell,value in zip(table.rows[0].cells,[case(),'1.23456789012345','FAIL']):cell.text=value
    src=tmp_path/'before.docx';dst=tmp_path/'after.docx';original.save(src)
    compact_existing_word(src,dst);actual=Document(dst)
    assert len(actual.inline_shapes)==len(original.inline_shapes)==1
    assert [x.text for x in actual._element.xpath('.//m:t')]==[text.text]
    assert actual.tables[0].cell(0,1).text=='1.23456789012345'
    assert actual.tables[0].cell(0,2).text=='FAIL'
    assert 'Governing results: 48/368 rows.' in [p.text for p in actual.paragraphs]
    assert not any(p.text.startswith('Governing rows:') for p in actual.paragraphs)
    with ZipFile(src) as a,ZipFile(dst) as b:
        for name in a.namelist():
            if name.startswith('word/media/') or name in {'word/styles.xml','word/theme/theme1.xml'}:
                assert a.read(name)==b.read(name)


def test_browser_payload_is_prepared_once_and_large_reports_use_native_download():
    saved={'docx':b'PK\x00\x01test-byte-payload'}
    component=lambda **kwargs:None
    with patch.object(download,'_component',return_value=component):
        assert download.render_browser_download(saved)
        payload=saved['_browser_download88']
        assert base64.b64decode(payload['base64'])==saved['docx']
        with patch.object(download.base64,'b64encode',side_effect=AssertionError('Repeated conversion')):
            assert download.render_browser_download(saved)
    with patch.object(download,'MAX_BROWSER_BYTES',2):
        assert not download.render_browser_download(saved)


def test_registered_component_reopens_in_distinct_streamlit_runtimes_without_rebuilding():
    for _ in range(2):
        app=report_app({ui.ARTIFACT_KEY:{'signature':'current','docx':b'ui-report','evidence':None,
            'figures':[],'status':'FAIL','chapters':10}})
        with patch.object(ui,'source_signature',return_value='current'), \
             patch.object(ui,'build_workflow_report',side_effect=AssertionError('Hidden rebuild')):
            app.run(timeout=120)
            assert not app.exception,[e.message for e in app.exception]
            assert any(d.key=='bg40_80_download' for d in app.get('download_button'))
            assert app.session_state[ui.ARTIFACT_KEY]['_browser_download88']
            assert app.get('form') and app.get('bidi_component')


def test_javascript_blob_contains_exact_bytes_and_click_never_triggers_backend(tmp_path):
    node=os.environ['CODEX_PRIMARY_RUNTIME_NODE']
    module=tmp_path/'download.mjs';module.write_text(download.JS)
    payload=bytes(range(256))*16384  # 4 MiB, similar to the user's Word file
    data=tmp_path/'data.json';data.write_text(json.dumps({'base64':base64.b64encode(payload).decode(),
        'filename':download.DOCX_NAME,'mime':download.DOCX_MIME,'size_label':'4 MB'}))
    runner=tmp_path/'verify.mjs';runner.write_text('''
import render from './download.mjs';
import {readFileSync} from 'node:fs';
import {createHash} from 'node:crypto';
const data=JSON.parse(readFileSync(process.argv[2], 'utf8'));
const link={removeAttribute(name){delete this[name];}};const status={};
const before=performance.now();
const cleanup=render({data,parentElement:{querySelector(s){return s==='.download-button'?link:status;}},
 setTriggerValue(){throw new Error('Unexpected server rerun');},setStateValue(){throw new Error('Unexpected server rerun');}});
const preparedMs=performance.now()-before;
if(!link.href?.startsWith('blob:')||link.download!==data.filename)throw new Error('Missing prepared link');
const clickStart=performance.now();link.onclick();const clickMs=performance.now()-clickStart;
const result=Buffer.from(await (await fetch(link.href)).arrayBuffer());
const expected=Buffer.from(data.base64,'base64');
if(!result.equals(expected)||!status.textContent.startsWith('Download started'))throw new Error('Invalid download');
cleanup();if(link.href)throw new Error('Unreleased browser URL');
console.log(JSON.stringify({bytes:result.length,sha256:createHash('sha256').update(result).digest('hex'),preparedMs,clickMs,backendCallbacks:0}));
''')
    result=subprocess.run([node,str(runner),str(data)],check=True,capture_output=True,text=True)
    assert json.loads(result.stdout)['bytes']==len(payload)
