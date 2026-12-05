"""Explicit preview and replacement of I-girder strand table."""
import pandas as pd
from concrete_pmm_pro.serviceability import igird_mastergrid115 as grid


def render(geometry,span,debond_model):
    from . import prestress_page as p
    st=p.st
    with st.expander('Automatic strand layout · aligned master grid',expanded=False):
        st.caption('Bottom row defines all vertical strand columns. Upper rows retain only symmetric positions that fit the concrete boundary. Cover is clear to strand surface; haunch and hole clearance checked. No automatic sleeve design or rebar-clash certification.')
        c=st.columns(3)
        with c[0]:
            size=st.selectbox('Strand size',p.GIRDER_STRAND_SIZE_OPTIONS,key='mastergrid115_size')
            count=st.number_input('Bottom row strands',min_value=1,max_value=100,value=9,step=1,key='mastergrid115_count')
            n=st.number_input('Number of rows',min_value=1,max_value=50,value=5,step=1,key='mastergrid115_rows')
        props=p._strand_size_properties(size)
        with c[1]:
            dx=st.number_input('Horizontal pitch (mm)',min_value=1.,value=55.,step=5.,key='mastergrid115_dx')
            dy=st.number_input('Vertical pitch (mm)',min_value=1.,value=55.,step=5.,key='mastergrid115_dy')
        with c[2]:
            cover=st.number_input('Minimum boundary clear cover (mm)',min_value=0.,value=40.,step=5.,key='mastergrid115_cover')
            bottom=st.number_input('Bottom clear cover (mm)',min_value=0.,value=45.,step=5.,key='mastergrid115_bottom')
        try:
            rows=grid.generate(geometry,first_count=count,rows=n,pitch_x=dx,pitch_y=dy,side_cover=cover,bottom_cover=bottom,diameter=props['diameter_mm'],minimum_spacing=props['recommended_min_spacing_mm'],minimum_edge_cl=props['recommended_edge_cl_mm'])
        except ValueError as exc:
            st.warning(str(exc));return
        proposed=pd.DataFrame([{'Active':True,'Group ID':f'Row {r["row"]}','Layer':f'Row {r["row"]}', 'Strand Size':size,'No. Strands':len(r['xs']),'Row center x_mm':0.,'Strand x positions mm':p._format_explicit_x_positions(r['xs']),'y_mm_from_bottom':r['y_mm'],'Left debond m':0.,'Right debond m':0.,'Debonded strand nos':'','Debond pattern mm':'','Note':'Auto master grid; fully bonded starter; losses pending'} for r in rows])
        proposed=p._normalize_girder_strand_layout_table(proposed,span_length_m=span,debond_model=debond_model,geometry=geometry)
        proposed=p._apply_computed_girder_strand_spacing(proposed,geometry)
        st.caption(f'{sum(len(r["xs"]) for r in rows)} strands · {len(rows)} aligned rows · geometry preview only')
        st.dataframe(pd.DataFrame([{'Row':r['row'],'Strands':len(r['xs']),'Elevation (mm)':r['y_mm'],'X positions (mm)':p._format_explicit_x_positions(r['xs']),'Min clear cover (mm)':r['clear_mm']} for r in rows]),hide_index=True,width='stretch')
        st.plotly_chart(p._plot_girder_strand_cross_section_layout(proposed,geometry),key='mastergrid115_preview',use_container_width=True)
        st.warning('Apply replaces the entire existing strand table, including sleeve selections and stage-force inputs, with a fully bonded starter. Review rebar clashes, strand spacing/cover, end plate, debonding and calculate/apply losses before analysis.')
        if st.button('Replace layout with this grid',key='mastergrid115_apply'):
            p._persist_girder_strand_layout_table(proposed)
            grid.mark_review(st.session_state)
            st.session_state.pop('girder_strand_layout_editor',None)
            st.rerun()
