"""Regression: verified inline payload, never media HTTP fetch."""
import base64, gzip, hashlib, importlib.util, json, shutil, subprocess, tempfile, unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[1]
MODULE=ROOT/'concrete_pmm_pro/ui/file_save150.py'
def load_module(stub):
    spec=importlib.util.spec_from_file_location('file_save_under_test',MODULE)
    mod=importlib.util.module_from_spec(spec)
    with patch.dict('sys.modules',{'streamlit':stub}): spec.loader.exec_module(mod)
    return mod

class FileSave151Tests(unittest.TestCase):
    def test_gzip_roundtrip_and_cache(self):
        calls=[]
        st=SimpleNamespace(components=SimpleNamespace(v2=SimpleNamespace(component=lambda *a,**k: lambda **kw:calls.append(kw))),caption=lambda *a:None)
        m=load_module(st)
        self.assertEqual(m.project_filename(r'C:\projects\I Girder 25m.json'),'I Girder 25m.json')
        self.assertEqual(m.project_filename('/tmp/สะพาน.json'),'สะพาน.json')
        data=b'{"value":"'+b'1234567890'*(49*1024*1024//10)+b'"}'
        cache={}
        kwargs=dict(filename='bridge.json',mime=m.JSON_MIME,key='project',label='Save Project',picker_id='project',cache=cache,cache_key='payload')
        self.assertTrue(m.render_save_as(data,**kwargs))
        p=calls[0]['data']
        self.assertEqual(gzip.decompress(base64.b64decode(p['base64'])),data)
        self.assertEqual(p['sha256'],hashlib.sha256(data).hexdigest())
        with patch.object(m.gzip,'compress',side_effect=AssertionError('Repeated compression')):
            self.assertTrue(m.render_save_as(data,**kwargs))
        self.assertTrue(m.render_save_as(b'{}',**kwargs))
        self.assertEqual(calls[-1]['data']['sha256'],hashlib.sha256(b'{}').hexdigest())
    def test_large_payload_falls_back_without_stale_cache(self):
        captions=[]
        m=load_module(SimpleNamespace(caption=captions.append))
        cache={'payload':{'sha256':'stale'}}
        with patch.object(m,'MAX_WIRE_BYTES',2):
            self.assertFalse(m.render_save_as(b'word',filename='Report.docx',mime=m.DOCX_MIME,key='report',label='Save Report',picker_id='report',cache=cache,cache_key='payload'))
        self.assertNotIn('payload',cache)
        self.assertIn('standard Download',captions[-1])
    def test_client_writes_exact_bytes_without_fetch(self):
        node=shutil.which('node')
        if not node: self.skipTest('Node unavailable')
        m=load_module(SimpleNamespace())
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)
            (path/'save.mjs').write_text(m.JS)
            shutil.copyfile(ROOT/'tests/file_save150_browser.mjs',path/'runner.mjs')
            # Real DOCX ZIP package and 49 MiB JSON fixture.
            from docx import Document
            from io import BytesIO
            d=Document();d.add_paragraph('Word repair regression');buf=BytesIO();d.save(buf)
            word=buf.getvalue()
            project=b'{"value":"'+b'a'*(49*1024*1024)+b'"}'
            samples=[]
            for data,name,mime in [(word,'Report.docx',m.DOCX_MIME),(project,'Bridge.json',m.JSON_MIME)]:
                payload=m.prepare_payload(data,filename=name,mime=mime)
                samples.append({**payload,'extension':'.'+name.split('.')[-1],'description':'File','label':'Save As','picker_id':'test','download_label':'Download'})
            (path/'payload.json').write_text(json.dumps(samples))
            r=subprocess.run([node,str(path/'runner.mjs')],capture_output=True,text=True,timeout=60)
            self.assertEqual(r.returncode,0,r.stderr)
            self.assertIn('verified payload scenarios passed',r.stdout)
    def test_integration(self):
        app=(ROOT/'app.py').read_text()
        report=(ROOT/'concrete_pmm_pro/ui/bg40_report.py').read_text()
        self.assertIn('project_to_json(project).encode',app)
        self.assertIn('"Download Backup JSON"',app)
        self.assertIn("browser_ready = render_save_as(saved['docx']",report)
        self.assertIn("render_standard_download(saved['docx'])",report)
        self.assertIn("source_signature(state, metadata)",report)
        self.assertNotIn('fetch(',load_module(SimpleNamespace()).JS)

if __name__=='__main__': unittest.main()
