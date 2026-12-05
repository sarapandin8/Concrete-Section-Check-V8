"""Native-only current Deck report button test. No synthetic PNG renderer.
The only injected UI input is a synthetic Service Excel file (AppTest cannot upload).
"""
from copy import deepcopy
from io import BytesIO
from pathlib import Path
from unittest.mock import patch
import os


def test_native_integrated_deck_word():
    import streamlit as st
    from docx import Document
    from PIL import Image
    from concrete_pmm_pro.analysis import slab_review68 as review, slab_integrated122 as integrated, slab_crack121 as crack, slab_advisor118 as advisor, slab_shell56 as field
    from concrete_pmm_pro.reporting import slab_report123 as report
    from test_slab_top65_ui import app,clean
    from test_slab_crack121 import make_service
    from concrete_pmm_pro.io.slab_shell_import import BANK_KEY
    import pandas as pd
    test=app();upload=make_service();original=deepcopy(test.session_state[BANK_KEY].tables['forces'])
    uploader=st.file_uploader;downloads=[];download=st.download_button
    def service_file(label,*args,**kwargs):
        return upload if kwargs.get('key')=='slab_shell55_crack121_upload' else uploader(label,*args,**kwargs)
    def capture(*args,**kwargs):
        if kwargs.get('key')=='slab_shell55_report123_download':
            downloads.append(kwargs.get('data',args[1] if len(args)>1 else None))
        return download(*args,**kwargs)
    with patch.object(st,'file_uploader',side_effect=service_file):
        clean(test)
        test.button(key='slab_shell55_aashto62_calculate').click();clean(test)
        test.radio(key='slab_shell55_shear64_group').set_value('Reinforcement');clean(test)
        test.checkbox(key='slab_shell55_crack121_basis').check();clean(test)
        test.button(key='slab_shell55_integrated122_run').click();clean(test)
    saved=test.session_state[report.KEY];r=test.session_state[review.RESULT_KEY]
    assert saved['study']['complete_coverage'] and saved['study']['trials'][0]['sls_dc']>1
    assert saved['study']['trials'][0]['status']=='Preview FAIL'
    assert report.current(test.session_state.filtered_state) is not None
    sig=report.artifact_signature(r,saved,str(test.session_state.filtered_state.get('project_name') or 'Project not recorded'))
    test.session_state['_nav_active_workspace']='Report / QA'
    def forbidden(*a,**kw):raise AssertionError('Report invoked a solver')
    with patch.object(review,'calculate',side_effect=forbidden),patch.object(integrated,'search',side_effect=forbidden),patch.object(crack,'evaluate',side_effect=forbidden),patch.object(advisor,'evaluate',side_effect=forbidden),patch.object(field,'section_check',side_effect=forbidden),patch.object(st,'download_button',side_effect=capture):
        clean(test);test.button(key='slab_shell55_report123_prepare').click();test.run(timeout=240)
        assert not test.exception,[e.message for e in test.exception]
        artifact=test.session_state[report.ARTIFACT]
        assert artifact['signature']==sig and downloads and downloads[-1]==artifact['bytes']
        doc=Document(BytesIO(artifact['bytes']))
        assert len(doc.inline_shapes)==5 and doc._element.xpath('.//m:oMath')
        assert 'REVIEW REQUIRED' in ' '.join(p.text for p in doc.paragraphs)
        assert 'Preview FAIL' in ' '.join(p.text for p in doc.paragraphs)
        for inline in doc.inline_shapes:
            rid=inline._inline.graphic.graphicData.pic.blipFill.blip.embed
            im=Image.open(BytesIO(doc.part.related_parts[rid].blob));im.verify()
            assert im.width>=1200 and im.height>=400
        out=os.environ.get('CSP125_NATIVE_OUT')
        if out: (Path(out)/'Deck_Slab_Design_REVIEW.docx').write_bytes(artifact['bytes'])
        pd.testing.assert_frame_equal(test.session_state[BANK_KEY].tables['forces'],original)
        p=deepcopy(test.session_state['section_parameters']);p['deck_fc_MPa']=40.
        test.session_state['section_parameters']=p;clean(test)
        assert report.ARTIFACT not in test.session_state
        assert not any(b.key=='slab_shell55_report123_prepare' for b in test.button)
