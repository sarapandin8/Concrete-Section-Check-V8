"""Local Save As via the browser, with no extra base64 copy on the server.

Use the same session-tracked media storage as Streamlit's download_button.
The pinned Streamlit runtime adapter is optional: ordinary downloads remain
available if the runtime or browser cannot provide a native file picker.
"""
from __future__ import annotations

import hashlib
import logging
from pathlib import PureWindowsPath
import re

import streamlit as st

LOGGER = logging.getLogger(__name__)
PROJECT_NAME_KEY = "_csp_loaded_project_filename150"
PROJECT_DEFAULT = "concrete_section_pro_project.json"
JSON_MIME = "application/json"
DOCX_MIME = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"

HTML = '''
<div class="save-action">
  <button type="button" class="save-button" disabled>Save As…</button>
  <div class="save-status" role="status" aria-live="polite">Preparing file action…</div>
</div>'''
CSS = '''
.save-action {font-family:Arial,sans-serif;width:100%;box-sizing:border-box;}
.save-button {box-sizing:border-box;width:100%;padding:.64rem .65rem;
 border:1px solid #1769e0;border-radius:8px;background:#1769e0;color:white;
 font-size:14px;font-weight:700;line-height:1.25;cursor:pointer;}
.save-button:hover:not(:disabled) {background:#1059c3;}
.save-button:focus-visible {outline:3px solid #79b5ff;outline-offset:2px;}
.save-button:disabled {opacity:.6;cursor:default;}
.save-status {overflow-wrap:anywhere;font-size:12px;line-height:1.4;
 color:var(--st-text-color,#5d6978);margin:.38rem 0 0;}
'''
JS = r'''export default function(component) {
  const {data, parentElement} = component;
  const button = parentElement.querySelector('.save-button');
  const status = parentElement.querySelector('.save-status');
  let active = true, busy = false, controller;
  const supported = window.isSecureContext && typeof window.showSaveFilePicker === 'function'
    && window.crypto && window.crypto.subtle;
  button.textContent = data.label;
  button.disabled = !supported;
  status.textContent = supported
    ? 'Choose a new or existing file · ' + data.size_label
    : 'Native Save As is unavailable in this browser. Use Download instead.';

  const message = (text) => { if (active) status.textContent = text; };
  button.onclick = async () => {
    if (!active || busy || !supported) return;
    busy = true; button.disabled = true;
    let writer, phase = 'picker';
    controller = new AbortController();
    try {
      // Must be the first awaited call in the actual user click handler.
      // The native dialog supplies confirmation for replacement.
      const handle = await window.showSaveFilePicker({
        id: data.picker_id,
        suggestedName: data.filename,
        excludeAcceptAllOption: true,
        types: [{description: data.description, accept: {[data.mime]: [data.extension]}}]
      });
      if (!active) return;
      phase = 'fetch';
      if (!handle.name.toLowerCase().endsWith(data.extension)) throw Error('Choose a ' + data.extension + ' file');
      message('Checking the prepared file…');
      const url = new URL(data.url, window.location.origin);
      if (url.origin !== window.location.origin) throw Error('Unexpected file origin');
      const response = await fetch(url, {credentials: 'same-origin', redirect: 'error',
        cache: 'no-store', signal: controller.signal});
      if (!response.ok) throw Error('File no longer available (HTTP ' + response.status + ')');
      const bytes = await response.arrayBuffer();
      if (bytes.byteLength !== data.size) throw Error('File size does not match');
      const hash = Array.from(new Uint8Array(await window.crypto.subtle.digest('SHA-256', bytes)),
        b => b.toString(16).padStart(2, '0')).join('');
      if (hash !== data.sha256) throw Error('File integrity check failed');
      if (!active) return;
      phase = 'write';
      message('Saving verified file…');
      // Browser writes to a staging file; close commits the replacement.
      writer = await handle.createWritable({keepExistingData:false, mode:'exclusive'});
      if (!active) { await writer.abort(); writer = undefined; return; }
      await writer.write(bytes);
      if (!active) { await writer.abort(); writer = undefined; return; }
      phase = 'commit';
      await writer.close();
      writer = undefined;
      message('Saved successfully · ' + handle.name);
    } catch (error) {
      if (writer) { try { await writer.abort(); } catch (_) {} }
      if (!active) return;
      if (phase === 'picker' && error.name === 'AbortError') {
        message('Save cancelled. No file written.');
      } else {
        const detail = String(error.message || error.name || 'Unknown error');
        message((phase === 'commit' ? 'Save could not be confirmed. Check the destination. '
          : 'Save unsuccessful. ') + detail + ' · Retry or use Download.');
      }
    } finally {
      busy = false;
      controller = undefined;
      if (active) button.disabled = false;
    }
  };
  return () => {
    active = false;
    button.onclick = null;
    if (controller) controller.abort();
  };
}'''

_renderer = None

def _component():
    global _renderer
    if _renderer is None:
        _renderer = st.components.v2.component("csp_local_save150", html=HTML, css=CSS,
                                               js=JS, isolate_styles=True)
    return _renderer


def project_filename(name):
    """Keep the uploaded basename, never infer a local directory."""
    base = PureWindowsPath(str(name or "")).name.strip()
    base = re.sub(r'[<>:"/\\|?*\x00-\x1f]', '_', base)
    if not base.lower().endswith(".json") or base.lower() == ".json":
        return PROJECT_DEFAULT
    return base


def _media_url(data: bytes, mime: str, filename: str, key: str) -> str:
    # Same API used internally by st.download_button (pinned Streamlit).
    from streamlit import runtime
    from streamlit.runtime.scriptrunner import get_script_run_ctx
    if not runtime.exists() or get_script_run_ctx() is None:
        raise RuntimeError("No active Streamlit session")
    url = runtime.get_instance().media_file_mgr.add(
        data, mime, "csp_save150:" + key, file_name=filename, is_for_static_download=True)
    if not re.fullmatch(r"/media/[a-zA-Z0-9_.-]+", url):
        raise RuntimeError("Unexpected Streamlit media URL")
    prefix = str(st.get_option("server.baseUrlPath") or "").strip("/")
    return ("/" + prefix if prefix else "") + url


def render_save_as(data: bytes, *, filename: str, mime: str, key: str,
                   label: str, picker_id: str) -> bool:
    """Mount metadata only; file payload uses ordinary Streamlit media transport."""
    try:
        extension = "." + filename.rsplit(".", 1)[-1].lower()
        description = {".json": "Project JSON", ".docx": "Word document",
                       ".zip": "ZIP archive"}[extension]
        url = _media_url(data, mime, filename, key)
        _component()(key=key, width="stretch", height="content", data={
            "url": url, "sha256": hashlib.sha256(data).hexdigest(), "size": len(data),
            "filename": filename, "mime": mime, "extension": extension,
            "description": description, "label": label, "picker_id": picker_id,
            "size_label": f"{len(data)/1024**2:.2f} MB",
        })
        return True
    except Exception:
        LOGGER.exception("Native Save As unavailable; using normal download")
        st.caption("Native Save As unavailable. Use Download instead.")
        return False
