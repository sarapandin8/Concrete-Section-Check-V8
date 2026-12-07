"""Verified browser Save As using component-carried bytes, not a media URL."""
from __future__ import annotations

import base64
import gzip
import hashlib
import logging
from pathlib import PureWindowsPath
import re

import streamlit as st

LOGGER = logging.getLogger(__name__)
PROJECT_NAME_KEY = "_csp_loaded_project_filename150"
PROJECT_DEFAULT = "concrete_section_pro_project.json"
JSON_MIME = "application/json"
MAX_WIRE_BYTES = 32 * 1024**2
MAX_RAW_BYTES = 128 * 1024**2
DOCX_MIME = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"

HTML = '''
<div class="save-action">
  <button type="button" class="save-button" disabled>Save As…</button>
  <a class="save-download" hidden>Download</a>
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
.save-download {display:block;margin-top:.4rem;text-decoration:none;text-align:center;padding:.64rem;background:#1769e0;color:white;border-radius:8px;font-weight:700;}
.save-download[hidden] {display:none;}
.save-status {overflow-wrap:anywhere;font-size:12px;line-height:1.4;
 color:var(--st-text-color,#5d6978);margin:.38rem 0 0;}
'''
JS = r'''export default function(component) {
  const {data, parentElement} = component;
  const button = parentElement.querySelector('.save-button');
  const link = parentElement.querySelector('.save-download');
  const status = parentElement.querySelector('.save-status');
  let active = true, busy = false, blob, objectURL;
  const cryptoOK = window.isSecureContext && window.crypto && window.crypto.subtle;
  const supported = cryptoOK && typeof window.showSaveFilePicker === 'function';
  button.textContent = data.label;
  button.disabled = true;
  link.hidden = true;
  const message = (text) => { if (active) status.textContent = text; };
  message('Preparing verified file…');
  // Identical bytes to the already-generated server artifact. No media URL,
  // no HTTP fetch or proxy routing; component data travels on Streamlit's
  // existing connection. Prepare before enabling the user-gesture picker.
  async function prepare() {
    try {
      if (!cryptoOK) throw Error('Browser verification unavailable');
      const raw = atob(data.base64);
      let bytes = new Uint8Array(raw.length);
      for (let i=0; i<raw.length; i++) bytes[i] = raw.charCodeAt(i);
      if (data.encoding === 'gzip') {
        if (typeof DecompressionStream !== 'function') throw Error('Browser decompression unavailable');
        const stream = new Blob([bytes]).stream().pipeThrough(new DecompressionStream('gzip'));
        bytes = new Uint8Array(await new Response(stream).arrayBuffer());
      } else if (data.encoding !== 'identity') throw Error('Unknown file encoding');
      if (bytes.byteLength !== data.size) throw Error('File size does not match (expected '+data.size+', received '+bytes.byteLength+')');
      const hash = Array.from(new Uint8Array(await window.crypto.subtle.digest('SHA-256', bytes)),
        b => b.toString(16).padStart(2, '0')).join('');
      if (hash !== data.sha256) throw Error('File integrity check failed');
      if (!active) return;
      blob = new Blob([bytes], {type:data.mime});
      if (data.download_label) {
        objectURL = URL.createObjectURL(blob);
        link.href = objectURL;
        link.download = data.filename;
        link.textContent = data.download_label;
        link.hidden = false;
      }
      button.disabled = !supported;
      message(supported ? 'Verified · '+data.size_label+' · choose a new or existing file'
        : 'Native Save As unavailable in this browser. Use Download.');
    } catch (error) {
      message('File not ready: '+String(error.message || error.name)+' · Use standard Download.');
    }
  }
  button.onclick = async () => {
    if (!active || busy || !supported || !blob) return;
    busy = true; button.disabled = true;
    let writer, phase = 'picker';
    try {
      const handle = await window.showSaveFilePicker({
        id: data.picker_id, suggestedName: data.filename, excludeAcceptAllOption: true,
        types: [{description: data.description, accept: {[data.mime]: [data.extension]}}]
      });
      if (!active) return;
      phase = 'write';
      if (!handle.name.toLowerCase().endsWith(data.extension)) throw Error('Choose a '+data.extension+' file');
      message('Saving verified file…');
      writer = await handle.createWritable({keepExistingData:false, mode:'exclusive'});
      if (!active) { await writer.abort(); return; }
      await writer.write(blob);
      if (!active) { await writer.abort(); return; }
      phase = 'commit';
      await writer.close();
      writer = undefined;
      message('Saved successfully · '+handle.name);
    } catch (error) {
      if (writer) { try { await writer.abort(); } catch (_) {} }
      if (!active) return;
      if (phase === 'picker' && error.name === 'AbortError') message('Save cancelled. No file written.');
      else message((phase === 'commit' ? 'Save could not be confirmed. Check the destination. ' :
        'Save unsuccessful. ')+String(error.message || error.name)+' · Retry or use Download.');
    } finally {
      busy = false;
      if (active) button.disabled = !supported || !blob;
    }
  };
  prepare();
  return () => {
    active = false; button.onclick = null;
    if (objectURL) URL.revokeObjectURL(objectURL);
    blob = undefined;
  };
}'''

_renderer = None

def _component():
    global _renderer
    if _renderer is None:
        _renderer = st.components.v2.component("csp_local_save151", html=HTML, css=CSS,
                                               js=JS, isolate_styles=True)
    return _renderer


def project_filename(name):
    """Keep the uploaded basename, never infer a local directory."""
    base = PureWindowsPath(str(name or "")).name.strip()
    base = re.sub(r'[<>:"/\\|?*\x00-\x1f]', '_', base)
    if not base.lower().endswith(".json") or base.lower() == ".json":
        return PROJECT_DEFAULT
    return base


def prepare_payload(data: bytes, *, filename: str, mime: str, cache=None, cache_key=None):
    """Prefer light gzip for JSON; retain only a bounded encoded cache."""
    if len(data) > MAX_RAW_BYTES:
        raise ValueError("File exceeds browser preparation limit")
    digest = hashlib.sha256(data).hexdigest()
    previous = cache.get(cache_key) if cache is not None else None
    if isinstance(previous, dict) and previous.get("sha256") == digest and previous.get("filename") == filename and previous.get("mime") == mime and previous.get("encoding") in ("identity", "gzip"):
        return previous
    packed = gzip.compress(data, compresslevel=1, mtime=0) if mime == JSON_MIME else data
    encoding = "gzip" if mime == JSON_MIME else "identity"
    if 4*((len(packed)+2)//3) > MAX_WIRE_BYTES:
        raise ValueError("File exceeds browser preparation limit")
    result = {"base64": base64.b64encode(packed).decode("ascii"), "encoding": encoding,
              "sha256": digest, "size": len(data), "filename": filename, "mime": mime,
              "size_label": f"{len(data)/1024**2:.2f} MB"}
    if cache is not None:
        cache[cache_key] = result
    return result


def render_save_as(data: bytes, *, filename: str, mime: str, key: str,
                   label: str, picker_id: str, cache=None, cache_key=None,
                   download_label=None) -> bool:
    """Prepare a single verified payload for native Save As and optional Blob download."""
    try:
        extension = "." + filename.rsplit(".", 1)[-1].lower()
        description = {".json": "Project JSON", ".docx": "Word document",
                       ".zip": "ZIP archive"}[extension]
        payload = prepare_payload(data, filename=filename, mime=mime, cache=cache, cache_key=cache_key)
        _component()(key=key, width="stretch", height="content", data={
            **payload, "extension": extension, "description": description,
            "label": label, "picker_id": picker_id, "download_label": download_label,
        })
        return True
    except Exception:
        if cache is not None:
            cache.pop(cache_key, None)
        LOGGER.exception("Native Save As unavailable; using normal download")
        st.caption("Native Save As unavailable for this file. Use standard Download.")
        return False
