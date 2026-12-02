"""Download an already-verified report from the browser's prepared bytes.

No source read, HTTP request, solver or Python callback runs on click. The
standard Streamlit media download remains available for larger documents.
"""
import base64

import streamlit as st

DOCX_MIME = 'application/vnd.openxmlformats-officedocument.wordprocessingml.document'
DOCX_NAME = 'Concrete_Section_Pro_Calculation_Report_BG40.docx'
MAX_BROWSER_BYTES = 16 * 1024 * 1024

HTML = '''<div class="download"><a class="download-button" aria-disabled="true">Preparing download…</a>
<div class="download-status" role="status" aria-live="polite">Loading the prepared file into this browser…</div></div>'''
CSS = '''
.download {font-family:Arial,sans-serif; width:100%; box-sizing:border-box;}
.download-button {display:block;box-sizing:border-box;width:100%;padding:.64rem 1rem;
 border-radius:8px;background:#1769e0;color:#fff;text-align:center;text-decoration:none;
 font-size:15px;font-weight:700;line-height:1.25;cursor:pointer;}
.download-button:hover {background:#1059c3;}
.download-button:focus-visible {outline:3px solid #79b5ff;outline-offset:2px;}
.download-button[aria-disabled="true"] {opacity:.6;pointer-events:none;}
.download-status {font-size:12px;line-height:1.4;color:#5d6978;margin:.38rem 0 0;}
'''
JS = '''export default function(component) {
  const {data, parentElement} = component;
  const link = parentElement.querySelector('.download-button');
  const status = parentElement.querySelector('.download-status');
  let url;
  try {
    const raw = atob(data.base64);
    const bytes = new Uint8Array(raw.length);
    for (let i=0; i<raw.length; i++) bytes[i] = raw.charCodeAt(i);
    url = URL.createObjectURL(new Blob([bytes], {type:data.mime}));
    link.href = url;
    link.download = data.filename;
    link.textContent = 'Download Word report (.docx)';
    link.removeAttribute('aria-disabled');
    status.textContent = 'Ready · ' + data.size_label;
    link.onclick = () => {
      status.textContent = 'Download started · check your browser Downloads.';
    };
  } catch (error) {
    status.textContent = 'Use Standard download in Additional download below.';
  }
  return () => {
    link.onclick = null;
    link.removeAttribute('href');
    if (url) URL.revokeObjectURL(url);
  };
}'''


def _component():
    # Only constant trusted code is registered. File bytes travel as data,
    # never as executable HTML/JS, and nothing is sent to external services.
    return st.components.v2.component('csp_prepared_report_download88',
        html=HTML, css=CSS, js=JS, isolate_styles=True)


def render_browser_download(saved):
    data = saved['docx']
    if len(data) > MAX_BROWSER_BYTES:
        return False
    payload = saved.get('_browser_download88')
    if payload is None:
        payload = {'base64':base64.b64encode(data).decode('ascii'),
            'filename':DOCX_NAME, 'mime':DOCX_MIME,
            'size_label':f'{len(data)/1024**2:.2f} MB'}
        saved['_browser_download88'] = payload
    _component()(data=payload, key='bg40_88_browser_download',
                 width='stretch', height='content')
    return True


@st.fragment
def render_standard_download(data):
    st.download_button('Standard download Word report (.docx)', data,
        file_name=DOCX_NAME, mime=DOCX_MIME, key='bg40_80_download',
        width='stretch', on_click='ignore')
