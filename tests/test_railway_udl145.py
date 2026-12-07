import pytest
from io import BytesIO
from docx import Document
from PIL import Image
from concrete_pmm_pro.analysis.railway_udl145 import DEFAULT, derive, config
from concrete_pmm_pro.reporting.railway_udl145_word import append_section, diagram
from concrete_pmm_pro.reporting.bg40_template import document

def basis(width=3.3):
    return dict(method='equivalent_udl',railway_udl=DEFAULT.copy(),track_width_m=width,nominal_pressure_kpa=30.,ballast_mm=300.)

def test_25m_calculations():
    d=derive(basis())
    assert d['blank_m']==pytest.approx(6.4)
    assert d['static_kn']==pytest.approx(1990.4)
    assert d['dynamic_kn']==pytest.approx(2468.096)
    assert d['q_eq']==pytest.approx(29.91631515)
    assert d['physical_width_m']==pytest.approx(2.15)
    assert d['physical_length_m']==pytest.approx(.422)
    assert d['physical_area_m2']==pytest.approx(.9073)
    assert d['q_applied_uls']==45

def test_width_separate_from_ballast():
    d=derive(basis(3.9))
    assert d['q_eq']==pytest.approx(2468.096/(25*3.9))
    assert d['applied_kn']==pytest.approx(2925)
    assert d['ratio']>1
    b=basis();b['ballast_mm']=600
    assert derive(b)['q_eq']==pytest.approx(derive(basis())['q_eq'])
    assert derive(b)['physical_width_m']!=derive(basis())['physical_width_m']

def test_legacy_and_validation():
    assert derive({}) is None
    assert derive({**basis(),'method':'imported'}) is None
    for k,v in [('length_m',5),('dynamic_factor',.99),('axle_count',3.5),('gauge_mm',2200)]:
        with pytest.raises(ValueError):config({**DEFAULT,k:v})
    with pytest.raises(ValueError):derive(basis(0))

def test_native_word_content():
    doc=document(); assert append_section(doc,basis(3.9))
    f=BytesIO();doc.save(f);d=Document(BytesIO(f.getvalue()))
    p=' '.join(x.text for x in d.paragraphs);t=' '.join(c.text for table in d.tables for r in table.rows for c in r.cells)
    assert '25.31 kN/m²' in p and '29.92' in p and '45.00 kN/m²' in p
    assert 'EN 1991-2:2003' in p and '3.900' in t
    assert len(d.inline_shapes)==1
    doc=document();assert not append_section(doc,{})
    doc=document();assert append_section(doc,basis(),include_figures=False);assert not doc.inline_shapes
    assert Image.open(BytesIO(diagram(derive(basis())))).size==(1500,790)

def test_sdl_table_central_ballast_and_legacy():
    from concrete_pmm_pro.analysis import railway_sdl145 as s
    b=basis();b['railway_udl']['sdl']=s.DEFAULT.copy()
    d=s.derive(derive(b))
    assert d['track_sdl_kpa']==pytest.approx(6.9393939394)
    assert d['side_sdl_kpa']==pytest.approx(13.3333333333)
    assert d['centre_sdl_kpa']==pytest.approx(9)
    assert d['centre_line']==pytest.approx(15.3)
    assert d['layout_width_m']==pytest.approx(11)
    assert any('0.45 × 20 = 9.00' in eq for _,eq in s.trace(d))
    assert s.derive(derive({**b,'ballast_mm':600}))['centre_sdl_kpa']==9
    legacy={k:v for k,v in s.DEFAULT.items() if k not in ('centre_mode','centre_ballast_depth_m')}
    old=basis();old['railway_udl']['sdl']=legacy
    assert s.derive(derive(old))['centre_sdl_kpa'] is None
    legacy['centre_confirmed']=True;legacy['centre_kpa']=3
    assert s.derive(derive(old))['centre_sdl_kpa']==3
    for k,v in [('centre_ballast_depth_m',-1),('centre_ballast_depth_m',float('nan')),('centre_mode','bogus')]:
        with pytest.raises(ValueError):s.config({**s.DEFAULT,k:v})
    doc=document();assert append_section(doc,b)
    texts=' '.join(p.text for p in doc.paragraphs)
    assert 'EN 1991-1-1:2002' in texts and '6.94 kN/m²' in texts

    assert '9.00 kN/m²' in texts and len(doc.inline_shapes)==2
    from concrete_pmm_pro.reporting.railway_sdl146_figure import diagram as zone_diagram
    assert Image.open(BytesIO(zone_diagram(d))).size==(1600,590)
    doc=document();assert append_section(doc,b,include_figures=False);assert not doc.inline_shapes

def test_variable_geometry_and_asymmetric_track_loads():
    from concrete_pmm_pro.analysis import railway_sdl145 as s
    b=basis(); b['railway_udl'].update(length_m=30,sdl=s.DEFAULT.copy(),
        layout=dict(deck_width_m=10,girder_cl_m=[1,2.2,3.6,5.2,7,8.7],split_after=3))
    d=derive(b); sd=s.derive(d)
    assert len(d['tracks'])==2
    assert [t['width_m'] for t in d['tracks']]==pytest.approx([2.6,3.5])
    assert d['dynamic_kn']==pytest.approx((800+64*(30-6.4))*1.24)
    assert d['q_eq']==pytest.approx(d['dynamic_kn']/(30*2.6))
    assert d['total_applied_kn']==pytest.approx(30*30*(2.6+3.5))
    assert [z[1] for z in s.zones(sd)]==pytest.approx([1,2.6,1.6,3.5,1.3])
    assert [z[2] for z in s.zones(sd)]==pytest.approx([18,6+3.1/2.6,9,6+3.1/3.5,18/1.3])
    assert sd['total_sdl_kn']==pytest.approx(sum(z[1]*z[2]*30 for z in s.zones(sd)))
    b['railway_udl']['track_count']=1;b['railway_udl']['layout']['single_track']=2
    d=derive(b);sd=s.derive(d)
    assert d['total_applied_kn']==pytest.approx(3150)
    assert d['q_eq']==pytest.approx(d['dynamic_kn']/105)
    assert [z[3] for z in s.zones(sd)]==[0,0,0,30,0]
    doc=document();assert append_section(doc,b)
    assert '6 girders' in ' '.join(p.text for p in doc.paragraphs)
    assert len(doc.inline_shapes)==2

def test_variable_geometry_validation():
    from concrete_pmm_pro.analysis.railway_geometry147 import config
    g=dict(deck_width_m=11,girder_cl_m=[1.35,2.45,3.55,4.65,6.35,7.45,8.55,9.65],split_after=4)
    assert config(g)['split_after']==4
    for bad in [dict(deck_width_m=9),dict(girder_cl_m=[1,2,2,3]),dict(split_after=7),dict(girder_cl_m='x,2,3,4'),dict(girder_cl_m=[0,1,2,3])]:
        with pytest.raises(ValueError):config({**g,**bad})
