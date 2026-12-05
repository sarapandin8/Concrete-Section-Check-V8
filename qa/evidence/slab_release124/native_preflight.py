"""Fail-closed deployment dependency and renderer smoke check (no stub)."""
import importlib
import importlib.metadata
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[3]))

required={'streamlit':'1.61.0','starlette':'1.3.1','plotly':'5.24.1','kaleido':'0.2.1','python-docx':'1.2.0','pyarrow':None,'osqp':None}
errors=[]
for distribution, pin in required.items():
    try:
        version=importlib.metadata.version(distribution)
        print(f'{distribution}: {version}')
        if pin and version!=pin:errors.append(f'{distribution}: expected {pin}, found {version}')
    except importlib.metadata.PackageNotFoundError:errors.append(f'{distribution}: unavailable')
if errors:
    print('NATIVE PREFLIGHT BLOCKED — '+'; '.join(errors));sys.exit(2)
try:
    import streamlit
    from streamlit.testing.v1 import AppTest
    import plotly.graph_objects as go
    from concrete_pmm_pro.reporting.figure_export import static_image_export_session,plotly_figure_to_png_bytes
    from docx import Document
    from io import BytesIO
    with static_image_export_session():
        image, *_=plotly_figure_to_png_bytes(go.Figure(go.Scatter(x=[0,1],y=[0,1])),scale=1)
    if not image or not image.startswith(b'\x89PNG\r\n\x1a\n'):raise RuntimeError('Production PNG renderer unavailable')
    d=Document();d.add_picture(BytesIO(image));out=BytesIO();d.save(out);assert len(Document(BytesIO(out.getvalue())).inline_shapes)==1
except Exception as exc:
    print('NATIVE PREFLIGHT BLOCKED — '+str(exc));sys.exit(2)
print('NATIVE DEPENDENCY / PNG / WORD SMOKE PASS — not full app acceptance')
