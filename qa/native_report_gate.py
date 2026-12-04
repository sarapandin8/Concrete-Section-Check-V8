"""One-command native export gate for current release. QA only; no install/deploy.

Uses the existing native report-button tests in separate processes, then
independently audits the actual Word / Evidence pair. Visual and full Analysis
UI review remain manual release gates. Output is always a new run directory.
"""
from __future__ import annotations
import argparse
from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
import posixpath
import struct
import subprocess
import sys
import tempfile
import traceback
from xml.etree import ElementTree as ET
from zipfile import ZipFile, ZIP_DEFLATED
from io import BytesIO

RELEASE = 'REPORT.LOSSPARITY104'
ROOT = Path(__file__).resolve().parents[1]
CASES = {
    'portal': ('qa.report_chartparity100_native', 'QA_Report100_Result.json', 'CSP100_Portal_Frame_CIP_From_App.docx', 'CSP100_Portal_Frame_CIP_Evidence.zip', 15),
    'igirder': ('qa.report_igirdparity101_native', 'QA_Report101_Result.json', 'CSP101_I_Girder_ULS_From_App.docx', 'CSP101_I_Girder_ULS_Evidence.zip', 16),
}
NS = {'wp':'http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing',
      'a':'http://schemas.openxmlformats.org/drawingml/2006/main',
      'r':'http://schemas.openxmlformats.org/officeDocument/2006/relationships',
      'dc':'http://purl.org/dc/elements/1.1/'}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(data):
    return sha256(data).hexdigest()


def png_size(data):
    require(len(data) >= 33 and data[:8] == b'\x89PNG\r\n\x1a\n' and data[8:16] == b'\x00\x00\x00\rIHDR', 'Not a PNG image')
    width, height = struct.unpack('>II', data[16:24])
    require(width > 0 and height > 0, 'Invalid PNG dimensions')
    return width, height


def zip_members(archive):
    names = archive.namelist()
    require(len(names) == len(set(names)), 'Duplicate ZIP member names')
    require(archive.testzip() is None, 'ZIP CRC failure')
    return set(names)


def audit_pair(word_bytes, evidence_bytes, *, expected_native, exact=False):
    """Independent read-only audit; no imports of the production exporter."""
    with ZipFile(BytesIO(word_bytes)) as word, ZipFile(BytesIO(evidence_bytes)) as evidence:
        zip_members(word); names = zip_members(evidence)
        require(evidence.read('Calculation_Report_BG40.docx') == word_bytes, 'Evidence Word payload mismatch')
        prov = json.loads(evidence.read('Provenance.json'))
        require(prov.get('word_sha256') == digest(word_bytes), 'Provenance Word hash mismatch')
        require(prov.get('version') == RELEASE and prov.get('signature'), 'Wrong report version or missing signature')
        require(prov.get('solver_recalculation') is False, 'Report provenance missing no-solver declaration')
        core = ET.fromstring(word.read('docProps/core.xml'))
        require(core.findtext('dc:identifier', namespaces=NS) == f"CSP:{RELEASE}:{prov['signature']}", 'Word source signature mismatch')
        register = json.loads(evidence.read('Figure_Register.json'))
        require(isinstance(register, list) and register, 'Empty figure register')
        require(all(row.get('status') == 'EMBEDDED' for row in register), 'Missing/unembedded report figure')
        by_identity = {f"Figure {row['number']}: {row['title']}": row for row in register}
        require(len(by_identity) == len(register) == len({row['number'] for row in register}), 'Duplicate figure identity')
        rel = ET.fromstring(word.read('word/_rels/document.xml.rels'))
        targets = {item.get('Id'): item.get('Target') for item in rel if item.get('TargetMode') != 'External'}
        doc = ET.fromstring(word.read('word/document.xml'))
        seen = set(); images = set(); native = 0; nonnative = []
        for pic in doc.findall('.//wp:inline', NS):
            props = pic.find('wp:docPr', NS); blip = pic.find('.//a:blip', NS)
            require(props is not None and blip is not None, 'Unregistered inline object')
            identity = props.get('descr', '')
            require(identity in by_identity and identity not in seen, 'Unknown or repeated Word figure identity')
            row = by_identity[identity]; seen.add(identity)
            target = targets.get(blip.get(f"{{{NS['r']}}}embed"))
            require(bool(target), 'Missing embedded Word image relationship')
            path = posixpath.normpath(target.lstrip('/') if target.startswith('/') else posixpath.join('word', target))
            require(path.startswith('word/media/'), 'Unexpected image path')
            image = word.read(path); png_size(image)
            evidence_path = 'figures/Figure_' + str(row['number']).replace('.', '_') + '.png'
            require(evidence_path not in images, 'Duplicate evidence image path')
            images.add(evidence_path)
            require(image == evidence.read(evidence_path), 'Evidence PNG differs from Word image')
            require(digest(image) == row.get('image_sha256'), 'Registered image hash mismatch')
            is_native = bool((row.get('spec') or {}).get('native_figure'))
            if is_native:
                a, b = row.get('analysis_figure_sha256'), row.get('print_figure_sha256')
                require(isinstance(a, str) and len(a) == 64 and all(c in '0123456789abcdef' for c in a) and a == b, 'Native figure digest mismatch')
                native += 1
            else:
                nonnative.append(identity)
        require(seen == set(by_identity), 'Word is missing registered images')
        require(images == {name for name in names if name.startswith('figures/') and not name.endswith('/')}, 'Unregistered evidence image')
        require(native == expected_native if exact else native >= expected_native, 'Unexpected native figure count')
        return {'word_sha256': digest(word_bytes), 'embedded_figures': len(seen), 'native_figures': native,
                'other_figures_requiring_parity_review': nonnative, 'source_signature': prov['signature'],
                'engineering_status': prov.get('status'), 'visual_review': 'PENDING'}


def write_json(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding='utf-8')


def smoke(out):
    """Check executable renderer, not just installed distribution metadata."""
    import plotly.graph_objects as go
    from concrete_pmm_pro.reporting.figure_export import plotly_figure_to_png_bytes, static_image_export_session
    import streamlit.testing.v1  # noqa: F401
    import pyarrow
    import osqp  # noqa: F401
    import pandas as pd
    from docx import Document
    fig = go.Figure(go.Scatter(x=[0, 1], y=[1, 0])).update_layout(width=400, height=300)
    with static_image_export_session():
        image, warnings = plotly_figure_to_png_bytes(fig, timeout_seconds=40, scale=1)
    require(image is not None, 'Native renderer failed: ' + '; '.join(warnings))
    require(png_size(image) == (400, 300), 'Unexpected renderer dimensions')
    table = pyarrow.Table.from_pandas(pd.DataFrame({'x':[1,2]}))
    require(table.num_rows == 2, 'Arrow conversion failed')
    d = Document(); d.add_picture(BytesIO(image)); buf = BytesIO(); d.save(buf)
    require(len(Document(BytesIO(buf.getvalue())).inline_shapes) == 1, 'Word image roundtrip failed')
    (out/'RuntimeSmoke.png').write_bytes(image)
    return {'status':'PASS', 'native_png_size':[400,300], 'arrow_roundtrip':True, 'word_image_roundtrip':True}


def run_case(key, out):
    module, result_name, word_name, evidence_name, count = CASES[key]
    out.mkdir()
    # The child uses the same Python environment, with no fallback renderer.
    with (out/'console.log').open('wb') as log:
        child = subprocess.run([sys.executable, '-m', module, '--out', str(out)], cwd=ROOT, stdout=log, stderr=subprocess.STDOUT)
    result = json.loads((out/result_name).read_text(encoding='utf-8')) if (out/result_name).is_file() else {}
    require(child.returncode == 0 and str(result.get('status', '')).startswith('PASS'), f"Native test failed: exit={child.returncode}; {result.get('status','no result JSON')}")
    require(result.get('native_renderer') is True and result.get('download_payload_matches') is True and result.get('evidence_matches') is True, 'Native report-button evidence incomplete')
    audited = audit_pair((out/word_name).read_bytes(), (out/evidence_name).read_bytes(), expected_native=count, exact=False)
    require(audited['word_sha256'] == result.get('docx_sha256') and audited['embedded_figures'] == result.get('embedded_figures'), 'Child result does not match exported artifacts')
    return {'status':'PASS — report-button integration only', 'runner':result, 'artifact_audit':audited}


def main(argv=None):
    from qa.report_chartparity100_native import preflight
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, default=ROOT/'QA_NATIVE_REPORT_OUTPUT')
    parser.add_argument('--case', choices=('both', *CASES), default='both')
    parser.add_argument('--preflight-only', action='store_true')
    args = parser.parse_args(argv)
    args.out.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')
    out = Path(tempfile.mkdtemp(prefix=f'run_{stamp}_', dir=args.out.resolve()))
    summary = {'release':RELEASE, 'python':sys.version, 'executable':sys.executable,
               'timestamp_utc':stamp, 'tests':{}, 'full_analysis_ui_verified':False,
               'full_document_visual_review':'PENDING', 'stable_approval':False}
    installed, issues = preflight(); summary.update(installed=installed, blockers=issues)
    rc = 2
    if issues:
        summary['status'] = 'BLOCKED — runtime'
    elif args.preflight_only:
        summary['status'] = 'PREFLIGHT PASS — export not run'
    else:
        try:
            summary['runtime_smoke'] = smoke(out)
        except Exception:
            summary.update(status='BLOCKED — native smoke failed', smoke_error=traceback.format_exc())
        else:
            for key in CASES if args.case == 'both' else (args.case,):
                try:
                    summary['tests'][key] = run_case(key, out/key)
                except Exception:
                    summary['tests'][key] = {'status':'FAIL — integration', 'error':traceback.format_exc()}
            passed = all(str(test['status']).startswith('PASS') for test in summary['tests'].values())
            summary['status'] = 'PASS — scoped report-button gate; visual review pending' if passed else 'FAIL — integration'
            rc = 0 if passed else 1
    write_json(out/'QA_GATE_RESULT.json', summary)
    package = out.with_suffix('.zip')
    with ZipFile(package, 'x', ZIP_DEFLATED) as z:
        for path in sorted(out.rglob('*')):
            if path.is_file(): z.write(path, path.relative_to(out).as_posix())
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    print(f'RETURN THIS QA ZIP: {package}')
    return rc

if __name__ == '__main__':
    raise SystemExit(main())
