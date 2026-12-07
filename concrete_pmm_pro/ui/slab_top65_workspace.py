"""One calculation command, four existing mats, one selected engineering plot."""
from __future__ import annotations

import hashlib
import pandas as pd
import streamlit as st

from concrete_pmm_pro.analysis import slab_top65 as engine
from concrete_pmm_pro.analysis import slab_shear64 as accepted, slab_aashto63 as sections, slab_punching64 as punching
from concrete_pmm_pro.analysis import slab_shell56 as inputs
from concrete_pmm_pro.io.slab_shell_import import current_package
from concrete_pmm_pro.ui.commercial import render_page_header, render_metric_cards
from concrete_pmm_pro.ui.slab_aashto63_workspace import number, _trace, _audit, _case_studies
from concrete_pmm_pro.ui.slab_shear64_workspace import _areas, _interface, _punching, _automatic_punching_inputs
from concrete_pmm_pro.ui.slab_interface64 import linked_results
from concrete_pmm_pro.visualization import slab_top65 as plots
from concrete_pmm_pro.visualization.slab_shell56 import ALL_CASES, element_envelope
from concrete_pmm_pro.visualization.slab_print72 import export_config

GROUPS = ['Reinforcement', 'One-way shear', 'Punching shear']


def _render_sdl_schedule(sd):
    from concrete_pmm_pro.analysis import railway_sdl145 as sdl
    from concrete_pmm_pro.reporting.railway_sdl146_figure import diagram
    st.markdown('**Unfactored area loads to enter in CSiBridge**')
    st.image(diagram(sd), use_container_width=True)
    if sd.get('bands'):
        start=0.; rows=[]
        for band in sd['bands']:
            end=start+band['width']
            rows.append({'Zone':band['name'],'From edge (m)':round(start,4),'To edge (m)':round(end,4),
                'Width (m)':round(band['width'],4),'SDL (kN/m²)':None if band['q'] is None else round(band['q'],4),
                'Train LL (kN/m²)':band['ll'],'SDL (kN/m)':None if band['line'] is None else round(band['line'],4)})
            start=end
        st.dataframe(pd.DataFrame(rows),hide_index=True,width='stretch')
        if sd['total_sdl_kn'] is not None:
            st.caption(f"Full-length SDL resultant = {sd['total_sdl_kn']:,.2f} kN over {sd['length_m']:g} m (all zones).")
    else:
        st.dataframe(pd.DataFrame([
        {'Zone':name,'Width (m)':w,'SDL (kN/m²)':q,'Train LL (kN/m²)':ll}
        for name,w,q,ll in sdl.zones(sd)]),hide_index=True,width='stretch')
    st.markdown('**SDL calculation trace (unfactored)**')
    for label, equation in sdl.trace(sd):
        st.markdown(f"**{label}** — {equation}")
    st.caption(sdl.REFERENCE+' Match the 2-track zone widths and actual net ballast quantity to CSI geometry. Net ballast area and side concrete area inputs are per track and per side respectively; enter actual quantities (equal component quantities assumed for both sides). '
        'Barrier/local walkway effects may require actual line or patch loads. Excludes deck self-weight and OCS. '
        'Recorded load basis only; no changes to imported CSI forces.')


def _render_rail_loads(d):
    st.markdown('**Train live load — unfactored pressure including entered dynamic factor**')
    if d.get('tracks'):
        st.caption(f"{d['length_m']:g} m full-length strip · {len(d['layout']['girder_cl_m'])} I-girders · deck width {d['layout']['deck_width_m']:g} m")
        st.dataframe(pd.DataFrame([{'Track':t['track'],'Girder C/L':t['label'],'Width (m)':round(t['width_m'],4),
            'Force-equivalent (kN/m²)':round(t['q_eq'],4),'Entered CSI q (kN/m²)':t['applied_kpa'],
            'Force ratio':None if not t['loaded'] else round(t['ratio'],4),'Loaded':t['loaded']}
            for t in d['tracks']]),hide_index=True,width='stretch')
    st.info(f"Maximum loaded-track force-equivalent q = {d['q_eq']:.2f} kN/m²; entered CSI q = {d['applied_kpa']:.2f} kN/m²; minimum loaded-track ratio = {d['ratio']:.3f}. Physical ballast width = {d['physical_width_m']:.3f} m. Load idealization remains REVIEW.")
    st.caption('Preview only. Apply SDL separately, apply train LL only to loaded tracks, and verify actual axle load cases. No automatic change to CSI model or imported forces.')


def _load_form(package, error):
    try:
        basis = engine.load_basis(st.session_state)
    except ValueError as exc:
        st.warning(str(exc))
        basis = engine.DEFAULT_BASIS.copy()
    from concrete_pmm_pro.analysis import railway_udl145 as rail
    params = st.session_state.get('section_parameters') or {}
    defaults = {**rail.DEFAULT, 'length_m': float(params.get('girder_length_mm') or 25000)/1000, 'slab_mm': float(params.get('Tslab_mm') or 300)}
    cfg = basis.get('railway_udl') or defaults
    from concrete_pmm_pro.analysis import railway_sdl145 as sdl
    old_sdl = cfg.get('sdl')
    auto = st.session_state.get('beam_girder_sls_auto_load_settings') or (st.session_state.get('project_metadata') or {}).get('beam_girder_sls_auto_load_settings', {})
    sdl_defaults = {**sdl.DEFAULT, 'side_concrete_area_m2': float(auto.get('barrier_sidewalk_total_area_both_sides_m2',1.5))/2, 'side_gamma': float(auto.get('barrier_sidewalk_unit_weight_kN_m3',24.))}
    scm = {**sdl_defaults, **(old_sdl or {})}
    saved_layout=cfg.get('layout') or {}
    example_positions=[1.35,2.45,3.55,4.65,6.35,7.45,8.55,9.65]
    st.caption('Design uses imported CSI shell forces as supplied. Ensure CSI combinations already include SDL and required load factors. No additional UDL/SDL input is required for slab checks.')
    if basis['method']=='equivalent_udl' and engine.basis_status(st.session_state,basis)!='SOURCE MATCHED':
        st.warning('Recorded train-load basis is not matched to the current import. Slab checks still use the imported forces; re-record the actual CSI load basis only if applicable.')
    run = st.button('Calculate Top slab', type='primary', use_container_width=True,
        key='slab_shell55_aashto62_calculate', disabled=package is None or error is not None)
    with st.expander('Load Calculator for CSiBridge (Optional)', expanded=False):
        st.info('Pre-analysis load calculator / optional report documentation only. Nothing here is added to imported shell forces. Skip this section if your CSI combinations already include the required loads.')
        with st.form('slab_shell55_rail148_optional_form'):
            st.caption('To document the actual load basis in Word, select the CSI load model and record the settings against the current import. Preview does not save or run the slab checks.')
            method = st.selectbox('Load model used in CSI', list(engine.METHODS),
                index=list(engine.METHODS).index(basis['method']), format_func=engine.METHODS.get,
                key='slab_shell55_top65_method')
            a, b, c = st.columns(3)
            with a:
                ballast = st.number_input('Ballast below sleeper (mm)', min_value=0., value=basis['ballast_mm'], step=25.,
                    key='slab_shell55_top65_ballast', help='Vertical depth from the underside of the sleeper to the loaded surface above the top slab. Analysis metadata only; not added to the RC section depth.')
            with b:
                width = st.number_input('Equivalent CSI strip width / track (m)', min_value=.01, value=basis['track_width_m'], step=.1,
                    key='slab_shell55_top65_width', help='Enter actual loaded width from the centreline of the outer girder to the centreline of the inner girder supporting this track. Match the actual assigned CSI area.')
            with c:
                pressure = st.number_input('Applied CSI train UDL (kN/m²)', min_value=.01, value=30. if basis['method']=='imported' and basis.get('railway_udl') is None else basis['nominal_pressure_kpa'], step=1.,
                    key='slab_shell55_top65_pressure', help='Record the nominal pressure actually chosen for the CSI model. 30 is a starting example for the original 25 m project only; choose the pressure after reviewing the calculated force-equivalent values.')
            enabled = st.checkbox('Record U20 railway load derivation in Word report', value=basis.get('railway_udl') is not None, key='slab_shell55_rail145_enabled')
            st.caption('For equivalent UDL only. The nominal applied pressure above is the actual CSI value (including impact, before ULS factor); the calculation below never overwrites it.')
            cols = st.columns(3)
            inputs_rail = {}
            labels = {
                'length_m':'Loaded length (m)', 'slab_mm':'Deck slab (mm)',
                'sleeper_length_mm':'Sleeper length (mm)', 'sleeper_width_mm':'Sleeper width (mm)',
                'sleeper_spacing_mm':'Sleeper spacing (mm)', 'gauge_mm':'Track gauge (mm)',
                'axle_kn':'U20 axle force (kN)', 'axle_count':'Number of axles',
                'axle_spacing_m':'Axle spacing (m)', 'end_gap_m':'End gap each side (m)',
                'line_kn_m':'U20 line UDL (kN/m)', 'dynamic_factor':'Dynamic factor (project)',
                'uls_factor':'ULS factor (example)', 'track_count':'Loaded tracks (case)'}
            for i,(k,label) in enumerate(labels.items()):
                with cols[i%3]:
                    integer = k in ('axle_count','track_count')
                    inputs_rail[k] = st.number_input(label, min_value=1 if integer else (0. if k=='end_gap_m' else 1. if k=='dynamic_factor' else .01),
                        value=int(cfg[k]) if integer else float(cfg[k]), step=1 if integer else .1, key='slab_shell55_rail145_'+k)
            st.markdown('**Bridge load geometry — C/L to C/L**')
            layout_mode=st.selectbox('Width calculation method', ['girder','manual'],
                index=0 if saved_layout or basis.get('railway_udl') is None else 1,
                format_func=lambda x:'Girder C/L geometry (two tracks)' if x=='girder' else 'Legacy equal manual widths',
                key='slab_shell55_rail147_layout_mode')
            st.caption('Girder mode uses the full loaded length above, not bearing-to-bearing length. Enter actual deck width and all girder offsets from one deck edge in increasing order. The initial 11 m / 8 girder values are editable examples, not automatically verified CSI geometry. Manual width fields are ignored in girder mode.')
            a,b,c=st.columns(3)
            with a:
                deck=st.number_input('Total deck width (m)',min_value=.01,value=float(saved_layout.get('deck_width_m',11.)),step=.1,key='slab_shell55_rail147_deck_width')
            with b:
                split=st.number_input('Girders supporting Track 1',min_value=2,max_value=98,value=int(saved_layout.get('split_after',4)),step=1,key='slab_shell55_rail147_split')
            with c:
                single=st.selectbox('Track loaded if case has 1 track',[1,2],index=int(saved_layout.get('single_track',1))-1,key='slab_shell55_rail147_single')
            positions=st.text_input('All girder C/L offsets from edge (m); comma-separated',
                value=', '.join(f'{x:g}' for x in saved_layout.get('girder_cl_m',example_positions)),key='slab_shell55_rail147_positions')
            inputs_rail['layout']=dict(deck_width_m=deck,girder_cl_m=positions,split_after=split,single_track=single) if layout_mode=='girder' else None
            st.markdown('**Superimposed dead load (SDL)**')
            use_sdl = st.checkbox('Include SDL derivation and zone schedule', value=old_sdl is not None or basis.get('railway_udl') is None, key='slab_shell55_rail145_sdl_enabled')
            st.caption('Enter net ballast cross-sectional area per track, including crib/shoulder where present. 0 uses a preliminary rectangular blanket over the CSI strip; not a surveyed quantity. Side area is per side. Central ballast depth is independent of ballast below the sleeper. Existing manual central SDL records are retained until changed.')
            scols=st.columns(3); sdl_inputs={}
            sdl_labels={'ballast_gamma':'Ballast unit weight (kN/m³)','ballast_net_area_m2':'Net ballast section (m²; 0 = trial)',
                'rail_line_kn_m':'Two rails (kN/m/track)', 'sleeper_line_kn_m':'Sleepers + fastenings (kN/m/track)',
                'side_concrete_area_m2':'Barrier / walkway area per side (m²)', 'side_gamma':'Side concrete unit weight (kN/m³)',
                'side_width_m':'Side strip width (m; manual mode only)', 'centre_width_m':'Central strip width (m; manual mode only)', 'centre_ballast_depth_m':'Central ballast depth (m)'}
            for j,(k,label) in enumerate(sdl_labels.items()):
                with scols[j%3]:
                    sdl_inputs[k]=st.number_input(label,min_value=.01 if k in ('ballast_gamma','side_gamma','side_width_m','centre_width_m') else 0.,value=float(scm[k]),step=.1,key='slab_shell55_rail145_sdl_'+k)
            sdl_inputs['centre_mode']=st.selectbox('Central SDL method', ['ballast','manual'],
                index=0 if scm['centre_mode']=='ballast' else 1,
                format_func=lambda x: 'Ballast depth × unit weight' if x=='ballast' else 'Manual / legacy SDL',
                key='slab_shell55_rail146_centre_mode')
            c1,c2=st.columns(2)
            with c1:
                sdl_inputs['centre_kpa']=st.number_input('Manual central SDL (kN/m²; manual mode only)',min_value=0.,
                    value=float(scm['centre_kpa']),step=.1,key='slab_shell55_rail145_sdl_centre_kpa')
            with c2:
                sdl_inputs['centre_confirmed']=st.checkbox('Confirm manual SDL (manual mode only)',value=scm['centre_confirmed'],key='slab_shell55_rail145_sdl_centre_confirmed')
            inputs_rail['sdl']=sdl_inputs if use_sdl else None
            preview = st.form_submit_button('Calculate / preview loads for CSiBridge (no import needed)', key='slab_shell55_rail145_preview')
            record = st.form_submit_button('Record actual CSI load basis (optional report)', key='slab_shell55_rail148_record',
                disabled=package is None)
            st.caption('Use Preview before CSI analysis. Record only after importing the analysis that actually used these settings. Then Calculate Top slab to refresh its report. No shell-force scaling or additional load application.')
        values = {'method': method, 'ballast_mm': ballast, 'track_width_m': width,
                  'nominal_pressure_kpa': pressure, 'railway_udl': inputs_rail if enabled and method=='equivalent_udl' else None}
        if record and package is not None:
            try:
                basis = engine.save_load_basis(st.session_state, values)
                st.success('Actual CSI load basis recorded for this import. Calculate Top slab to refresh the report.')
            except ValueError as exc:
                st.error(str(exc))
        # Preview is an independent, session-only calculation, not project metadata.
        # Never interpret populated but unsubmitted form defaults as adopted loads.
        if preview:
            st.session_state.pop('slab_shell55_rail148_preview_data',None)
            try:
                d = rail.derive({**values,'method':'equivalent_udl','railway_udl':inputs_rail})
                if d is not None:
                    st.session_state['slab_shell55_rail148_preview_data']=(d,sdl.derive(d))
            except ValueError as exc:
                st.error(str(exc))
        captured = st.session_state.get('slab_shell55_rail148_preview_data')
        if captured is not None:
            d, sd = captured
            st.caption('Last submitted load preview — not the imported force basis. Submit Preview again after changing inputs.')
            _render_rail_loads(d)
            if d['ratio']<.999: st.warning('Entered pressure is below the specified case force-equivalent pressure.')
            if sd:
                _render_sdl_schedule(sd)
            st.caption(rail.REFERENCE+' '+rail.SCOPE)
    return run, basis


def _cards(result):
    summary = result['summary'].set_index('Check')
    cards = []
    for label, title in [('Direct N–M · transverse', 'Transverse N–M'),
                         ('Direct N–M · longitudinal', 'Longitudinal N–M'),
                         ('Shear · transverse', 'One-way transverse'),
                         ('Shear · longitudinal', 'One-way longitudinal')]:
        row = summary.loc[label]
        cards.append({'title': title+' · D/C', 'value': number(row['Max D/C']),
            'detail': f'{row.Status} · {row.Case} / {row.Step}',
            'status': 'danger' if row.Status == 'FAIL' else 'warning' if row.Status == 'REVIEW' else 'ready'})
    render_metric_cards(cards)


def _mats(result):
    table = result['mat_envelopes']
    columns = ['Mat', 'Bar (mm)', 'Spacing (mm)', 'Section N–M D/C',
        'Tension-side shear tie D/C', 'Temperature D/C', 'Spacing D/C', 'Known checks']
    st.dataframe(table[columns], hide_index=True, width='stretch',
        column_config={c: st.column_config.NumberColumn(format='%.3f') for c in columns if 'D/C' in c})
    st.caption('N–M uses both physical mats. Top / bottom identify negative / positive bending cases; axial-dominant tension appears in both. Shear tie uses its actual tension mat. These checks do not add the two mats or U-dowels as slab Vs.')


def _proposal(result):
    proposal = result.get('reinforcement_proposal')
    if not isinstance(proposal, dict):
        return
    with st.expander('Suggested bar spacing · not applied', expanded=False):
        st.caption(f"Verification: {proposal['status']} · {proposal['trials']} trial(s) · "
            f"known reinforcement ratios {'within limits' if proposal['known_rebar_checks_satisfied'] else 'still exceed limits'}. "
            'Diameters and covers are held at the existing values.')
        columns = ['Mat', 'Bar (mm)', 'Current spacing (mm)', 'Proposed spacing (mm)',
            'Section N–M D/C', 'Tension-side shear tie D/C', 'Temperature D/C', 'Known checks']
        st.dataframe(proposal['mats'][columns], hide_index=True, width='stretch',
            column_config={c: st.column_config.NumberColumn(format='%.3f') for c in columns if 'D/C' in c})
        st.caption('The current charts and Summary use the applied project inputs. To use this proposal, revise the existing longitudinal / Slab mesh spacings and Calculate again. Proposals use the same retained vectors and support-face scope; they do not resolve shell coupling, anchorage or missing sources.')
        if proposal['concrete_shear_has_failures']:
            st.info('One-way concrete shear still exceeds its limit with the proposed bars. Review slab depth, concrete strength or the analysed load/support model. In-plane mesh is not added as slab Vs.')
        st.dataframe(proposal['shear'][['Check', 'Status', 'Max D/C', 'Case', 'Step', 'X (m)', 'Y (m)']],
            hide_index=True, width='stretch')


def _code_review(result):
    review=result.get('code_review')
    if not isinstance(review,dict):
        return
    st.info('Sectional shear / tie results apply outside finite girder and diaphragm reaction footprints. Local transfer inside those footprints remains REVIEW; its original slab-only indices are retained below. This is not a shear exemption or a complete deck PASS.')
    with st.expander('AASHTO applicability / Local transfer review', expanded=False):
        vectors=review['governing_vectors']
        columns=['Direction','Check','Region','Review status','D/C','OutputCase','X (m)','Y (m)']
        st.dataframe(vectors[columns],hide_index=True,width='stretch',
            column_config={'D/C':st.column_config.NumberColumn(format='%.3f')})
        st.caption('Local transfer rows retain the original sectional indices; their design status is REVIEW. The source masks and all eight concurrent actions are unchanged. Sectional numerical maxima and unresolved local-transfer regions must both be assessed.')
        st.markdown('**Governing tension-side shear ties**')
        ties=vectors.loc[vectors.Check.eq('tie')]
        columns=['Direction','Region','X (m)','Y (m)','M term (kN/m)','N term (kN/m)',
            'V term (kN/m)','Tie demand (kN/m)','Tie capacity (kN/m)','D/C']
        st.dataframe(ties[columns],hide_index=True,width='stretch')
        st.latex(r'T_{req}=\max[0,\;T_M+T_N+T_V],\quad T_M={|M_u|\over\phi_f d_v},\;T_N={N_u\over2\phi_c},\;T_V={|V_u|\over\phi_v}\cot\theta')
        st.caption('Tension positive, compression negative. Demand/capacity in kN/m. The existing four physical mats supply As fy; no U-dowel or second-mat shear credit is added.')
        st.markdown('**Code options and their evidence**')
        st.dataframe(review['eligibility'],hide_index=True,width='stretch')
        st.caption('AASHTO LRFD 2020: 5.7.1.2 / 5.7.3.1 local load paths, 5.7.3.5 maximum-moment limit, 5.7.3.2 support sections, 5.7.3.4.2-7 aggregate. No maximum-moment cap or dv shift is applied from force ratios or nominal UDL metadata alone.')
        st.markdown('**Selected signed section cuts · comparison only**')
        cuts=review['section_cuts']
        if len(cuts):
            columns=['Direction','Origin region','OutputCase','Section coordinate (m)','Cut side','Width (m)',
                'Source coverage','Available width (m)','Sectional shear D/C','Sectional tie D/C','Status']
            st.dataframe(cuts[[c for c in columns if c in cuts]],hide_index=True,width='stretch')
        for error in review['cut_errors']:
            st.caption(error)
        st.latex(r'R_{cut}=\int_a^b r(w)\,dw,\qquad r_{strip}=R_{cut}/(b-a)')
        st.caption('Signed line integration of all eight native components, at the same case/step. Width is at most 1 m and stops at physical contact boundaries; actual clipped width is reported. FE-edge sides remain separate. Any missing or excluded source gives incomplete coverage and no numeric sectional check. These selected cuts do not establish a full strip envelope or external-load equilibrium; they never replace charts, Summary or design status.')


def _coverage(result, link, analysis_engine=engine):
    with st.expander('Code scope / Details / Report', expanded=False):
        st.dataframe(result['reinforcement_summary'], hide_index=True, width='stretch')
        st.dataframe(result['clear_spacing'], hide_index=True, width='stretch')
        table = result['code_coverage'].copy()
        mask = table.Check.eq('Slab–girder interface / U-dowels')
        table.loc[mask, 'Coverage'] = 'LINKED · '+link['status']
        st.dataframe(table, hide_index=True, width='stretch')
        st.caption('AASHTO LRFD 9th Edition (2020). Required development lengths are references, not proof of available anchorage. Nxy/Mxy interaction, simultaneous biaxial shear, local D-regions, actual anchorage, fatigue and SLS remain separate checks. Agreed exclusions define the reviewed scope; they are not a code shear exemption.')
        link_signature = hashlib.sha256((link['status']+link['rows'].to_json(orient='split')).encode()).hexdigest()
        if st.button('Prepare compact Top slab report', key='slab_shell55_top65_prepare_report'):
            st.session_state['slab_shell55_top65_report'] = (result['fingerprint'], link_signature,
                analysis_engine.report_zip(result, interface=link))
        payload = st.session_state.get('slab_shell55_top65_report')
        if payload and len(payload) == 3 and payload[:2] == (result['fingerprint'], link_signature):
            st.download_button('Download Top slab report', payload[2], file_name='Top_Slab_'+analysis_engine.VERSION.replace('.', '-')+'_Report.zip',
                mime='application/zip', key='slab_shell55_top65_download_report')


def render(*, analysis_engine=engine):
    engine = analysis_engine
    render_page_header('Top slab · Reinforcement',
        'AASHTO LRFD 9th Edition (2020) · CSI shell forces · existing top / bottom mats',
        icon='SL', kicker='Analysis / Deck slab', badge=engine.VERSION, accent='blue')
    st.caption('Code-based ULS sections · eight concurrent shell components retained · imported forces ×1.00.')
    group = st.radio('Review group', GROUPS, horizontal=True, key='slab_shell55_shear64_group')
    if group == 'Punching shear':
        automatic_review = st.empty()
        from concrete_pmm_pro.ui.slab_track77_workspace import inputs as track_inputs
        track_inputs()
        _areas(expanded=False)
    package = current_package(st.session_state)
    error = None
    try:
        inputs.steel_from_state(st.session_state)
        punching.config(st.session_state)
    except ValueError as exc:
        error = str(exc)
    run, basis = _load_form(package, error)
    if st.button('Shell import / required files', key='slab_shell55_aashto62_import'):
        st.session_state['_nav_active_workspace'] = 'Loads'
        st.session_state['_nav_loads_subpage'] = 'Slab Shell Results'
        st.rerun()
    if package is None:
        st.info('Import the four complete Excel export sets in Loads → Slab Shell Results. The same tables are used for the new equivalent-train-load analysis.')
    if error:
        st.warning(error)
    result = engine.current(st.session_state)
    if run:
        bar = st.progress(0., text='Checking native shell inputs…')
        try:
            # Generic import provenance can be refreshed automatically. A declared
            # train-load model must never be silently re-bound to a different export.
            if basis['method']=='imported':
                engine.save_load_basis(st.session_state, basis)
            with st.spinner('Calculating AASHTO Top slab checks…'):
                result = engine.calculate(st.session_state,
                    progress=lambda value, text: bar.progress(value, text=text),
                    reuse=accepted.current(st.session_state))
            st.session_state[engine.RESULT_KEY] = result
            if 'top65_result' in result:
                from concrete_pmm_pro.analysis import slab_top65
                st.session_state[slab_top65.RESULT_KEY] = result['top65_result']
            if 'design66_result' in result:
                from concrete_pmm_pro.analysis import slab_design66
                st.session_state[slab_design66.RESULT_KEY] = result['design66_result']
            st.session_state[accepted.RESULT_KEY] = result['shear_result']
            st.session_state[sections.RESULT_KEY] = result['base_result']
            for key in ('slab_shell55_top65_report', 'slab_shell55_aashto62_csv_payload', 'slab_shell55_aashto63_faces_payload'):
                st.session_state.pop(key, None)
        except (ValueError, KeyError, TypeError, ArithmeticError) as exc:
            st.session_state.pop(engine.RESULT_KEY, None)
            result = None
            st.error('Top slab calculation unavailable: '+str(exc))
        finally:
            bar.empty()
    link = linked_results(st.session_state)
    if group == 'Punching shear':
        with automatic_review.container():
            _automatic_punching_inputs()
    if result is None:
        st.info('STALE — inputs changed; Calculate again.' if engine.RESULT_KEY in st.session_state else
            'NOT CALCULATED — press Calculate Top slab. Four existing reinforcement mats are reused; no second reinforcement input table is needed.')
        with st.expander('Existing slab inputs', expanded=False):
            from concrete_pmm_pro.ui.slab_shell56_workspace import _input_review
            _input_review()
        _interface(link)
        _case_studies()
        return
    if group != 'Punching shear':
        _cards(result)
    st.caption(f"{result['design_rows']:,} retained native records · {result['excluded_rows']:,} excluded · "
        f"{len(result['support_faces']):,} support-face samples · ULS components: {result['component_status']} · "
        f"deck acceptance: {result['status']}.")
    basis = result['load_basis']
    detail = f" · ballast {basis['ballast_mm']:g} mm"
    if basis['method'] == 'equivalent_udl':
        detail += f" · nominal q={basis['nominal_pressure_kpa']:g} kN/m² over {basis['track_width_m']:g} m width"
    if (basis.get('railway_udl') or {}).get('layout'):
        detail=f" · ballast {basis['ballast_mm']:g} mm · girder C/L geometry"
    st.caption(engine.METHODS[basis['method']]+detail+' · '+result['load_basis_status']+'. Recorded load basis only; no force rescaling.')
    from concrete_pmm_pro.analysis.railway_udl145 import derive
    railway = derive(basis)
    if railway and result['load_basis_status']=='SOURCE MATCHED':
        with st.expander('Recorded SDL / train-load schedule (report basis)',expanded=False):
            _render_rail_loads(railway)
            from concrete_pmm_pro.analysis.railway_sdl145 import derive as derive_sdl
            sd=derive_sdl(railway)
            if sd:
                _render_sdl_schedule(sd)
    elif railway:
        st.warning('Railway load schedule not shown as current: the recorded basis does not match this import.')

    st.caption('Sectional ULS scope: Nxy/Mxy interaction, local support paths, actual anchorage and fatigue / SLS require their separate checks.')
    if result['incomplete']:
        st.warning('Incomplete native corner/case coverage remains REVIEW; missing values are not filled.')
    if group != 'Punching shear':
        _mats(result)
        _code_review(result)
        _proposal(result)
        if group == 'Reinforcement':
            from concrete_pmm_pro.ui.slab_advisor118 import render as render_advisor
            render_advisor(result)
            from concrete_pmm_pro.ui.slab_optimize119 import render as render_zoning
            render_zoning(result)
            from concrete_pmm_pro.ui.slab_crack121 import render as render_crack
            render_crack(result)
    if not result['required_actions'].empty:
        with st.expander('Required actions', expanded=False):
            st.dataframe(result['required_actions'], hide_index=True, width='stretch')
    if group == 'Punching shear':
        _punching(result)
        _interface(link)
        _coverage(result, link, engine)
        _case_studies()
        return
    visible = [v for v in engine.VIEWS if
        v.startswith(('Shear ·', 'Flexural shear tie ·')) == (group == 'One-way shear')]
    if st.session_state.get('slab_shell55_aashto62_view') not in visible:
        st.session_state['slab_shell55_aashto62_view'] = visible[0]
    controls = st.columns([2, 1.25, 1])
    with controls[0]:
        view = st.selectbox('Result', visible, key='slab_shell55_aashto62_view')
    with controls[1]:
        cases = [ALL_CASES, *sorted(result['rows'].OutputCase.unique())]
        if st.session_state.get('slab_shell55_aashto62_case') not in cases:
            st.session_state['slab_shell55_aashto62_case'] = ALL_CASES
        case = st.selectbox('Load case', cases, key='slab_shell55_aashto62_case')
    with controls[2]:
        mode = st.selectbox('Chart', ['Plan map', 'Station D/C'], key='slab_shell55_top65_chart')
    from concrete_pmm_pro.visualization.slab_smooth116 import MODES, NOTE
    display_mode = st.radio('Contour display', MODES, horizontal=True, key='slab_top116_display') if mode == 'Plan map' else MODES[0]
    adapted = engine.map_adapter(result, view)
    selected = element_envelope(adapted, view='Overall section', case=case)
    try:
        fig = plots.plan(result, adapted, view, case, display_mode=display_mode) if mode == 'Plan map' else plots.profile(adapted, view, case)
    except ValueError as exc:
        st.info(str(exc))
        fig = plots.plan(result, adapted, view, case, display_mode=display_mode)
    st.html('''<style>@media screen{
      .st-key-slab_top65_plot{overflow-x:auto;max-width:100%}
      .st-key-slab_top65_plot [data-testid="stPlotlyChart"]{min-width:860px}
    }</style>''')
    with st.container(key='slab_top65_plot'):
        st.plotly_chart(fig, width='stretch', key='slab_shell55_aashto62_plan',
            config=export_config())
    st.caption('D/C=1 is the limit. Plan = retained actual corner/case maxima per element; grey = excluded / unresolved. Station D/C = known maximum at each physical station, with gaps and separate scope markers. Raw engineering values are not averaged. Shear/tie include matching support-face samples. Filters do not change the all-case summary.')
    if display_mode != MODES[0]: st.caption(NOTE)
    st.caption('G1, G2, … follow the imported girder connection order. Bearing CL / inside-face references use the existing confirmed project offsets; open squares mark reference intersections, not bearing footprints. Station envelopes span the slab width; girder coordinates are plan references. Use the chart camera icon for a scalable SVG print export.')
    show = result['summary'].loc[result['summary'].Check.isin(visible)].copy()
    show['Case / step'] = show.Case+' / '+show.Step
    st.dataframe(show[['Check', 'Status', 'Max D/C', 'Case / step', 'X (m)', 'Y (m)', 'Failed nodes', 'Review nodes']],
        hide_index=True, width='stretch', column_config={c: st.column_config.NumberColumn(format='%.3f')
            for c in ['Max D/C', 'X (m)', 'Y (m)']})
    _trace(result, selected, view)
    _audit(result, selected, view)
    _interface(link)
    _coverage(result, link, engine)
    _case_studies()
