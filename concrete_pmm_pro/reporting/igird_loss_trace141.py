"""Read-only Chapter 4 presentation of stored pretensioned-girder loss evidence.

Never run the loss solver here. Inputs captured when Calculate was clicked are
historical calculation inputs, not a certification that current model matches.
"""
import math
import pandas as pd

ES = 'AASHTO LRFD 9th Ed. §5.9.3.2.3a, Eq. 5.9.3.2.3a-1'
LT = 'AASHTO LRFD 9th Ed. §5.9.3.3, Eq. 5.9.3.3-1 (approximate)'
REFINED = 'AASHTO LRFD 9th Ed. §5.9.3.4.1, Eq. 5.9.3.4.1-1'
INPUT_KEY = 'girder_prestress_code_loss_result_input_snapshot'


def num(value):
    try:
        x = float(value)
        return x if math.isfinite(x) else None
    except (ValueError, TypeError):
        return None


def fmt(value):
    n = num(value)
    return 'not recorded' if n is None else f'{n:,.5g}'


def frame(value):
    return value if isinstance(value, pd.DataFrame) else pd.DataFrame(value or [])


def loss_trace(chapter, state):
    from .bg40_data import Calculation, fields_table, EvidenceTable
    from concrete_pmm_pro.serviceability.girder_prestress_station import active_girder_strand_rows
    basis = str(state.get('girder_prestress_code_loss_result_basis') or '')
    result = frame(state.get('girder_prestress_code_loss_result_table'))
    intervals = frame(state.get('girder_prestress_refined_loss_interval_table'))
    snapshot = state.get(INPUT_KEY)
    snapshot = snapshot if isinstance(snapshot, dict) and snapshot.get('basis') == basis else {}
    inputs = snapshot.get('inputs') or {}
    groups = {str(g['group_id']): g for g in inputs.get('groups', []) if isinstance(g, dict) and 'group_id' in g}
    active = active_girder_strand_rows(state.get('girder_strand_layout_table'))
    # A complete, same-group recorded stress trace; never combine independent maxima.
    valid = [r for r in result.to_dict('records') if num(r.get('fpj_MPa')) and num(r.get('Total loss %')) is not None]
    row = max(valid, key=lambda r: num(r['Total loss %']), default=None)
    representative = max((r for r in active if (num(r.get('Pe_transfer/strand_kN')) or 0)>0
                          and num(r.get('Pe_eff_final/strand_kN')) is not None),
                         key=lambda r: 1-num(r['Pe_eff_final/strand_kN'])/num(r['Pe_transfer/strand_kN']), default=None)
    ref = ES if 'ACI' not in basis else 'ACI/PCI-style approximation; ACI does not prescribe these empirical equations.'
    from concrete_pmm_pro.serviceability.igird_loss_evidence143 import status
    bound = status(state) == 'CURRENT'
    scope = ('Stored calculation; input and applied force binding matched (engineering review required).'
             if bound else 'Historical recorded result; current input binding unverified.')
    from concrete_pmm_pro.data.girder_strand_properties import recorded_refined_material_issue
    material_issue = recorded_refined_material_issue(state)
    if material_issue:
        chapter.notes.append('HISTORICAL MATERIAL MISMATCH: ' + material_issue)

    if row:
        gid = str(row.get('Group ID', 'Recorded group'))
        g = groups.get(gid, {})
        area = num(g.get('area_per_strand_mm2'))
        if area is None and num(row.get('Pjack/strand_kN')) is not None:
            area = 1000*num(row['Pjack/strand_kN'])/num(row['fpj_MPa'])
        values = {'Recorded method': basis or 'Not recorded', 'Representative group': gid,
                  'Strand count': row.get('No. strands'), 'Area per strand (mm²)': area,
                  'Pjack per strand (kN)': row.get('Pjack/strand_kN'),
                  'Eci (MPa) at calculation': inputs.get('Eci_MPa'), 'Ep (MPa) at calculation': g.get('Ep_MPa'),
                  'fci (MPa) at calculation': inputs.get('fci_MPa'), 'fc (MPa) at calculation': inputs.get('fc_MPa'),
                  'Evidence': ('Input-bound solver record' if bound else 'Captured solver inputs (historical)') if inputs else 'Stored result only; original coefficients unavailable'}
        chapter.tables.insert(0, EvidenceTable(
            '4.0 Essential loss calculation inputs', fields_table(values), scope))
        if bound:
            details = {'Relative humidity (%)': state.get('girder_prestress_code_loss_settings', {}).get('humidity_percent'),
                       'Jacking stress ratio': state.get('girder_prestress_code_loss_settings', {}).get('fpj_ratio'),
                       'Relaxation class': inputs.get('relaxation_class'),
                       'Gross Ag (mm²)': inputs.get('section_area_mm2'), 'Gross Ig (mm⁴)': inputs.get('section_Ix_mm4'),
                       'Centroid from bottom (mm)': inputs.get('centroid_y_from_bottom_mm')}
            if 'refined' in basis.lower():
                details.update({'Age at transfer (days)':inputs.get('age_transfer_days'),
                                'Age at deck placement (days)':inputs.get('age_deck_days'),
                                'Age at final (days)':inputs.get('final_age_days'),
                                'Coefficient source':state.get('girder_prestress_code_loss_settings',{}).get('refined_coefficient_source')})
            chapter.tables.append(EvidenceTable('4.0a Section and time-dependent parameters', fields_table(details), scope))
            if 'refined' in basis.lower():
                selected = intervals.loc[intervals['Group ID'].astype(str).eq(gid)]
                cols=['Interval','Shrinkage loss MPa','Creep loss MPa','Relaxation loss MPa','Deck shrinkage loss MPa','Subtotal loss MPa']
                if all(k in selected for k in cols):
                    chapter.tables.append(EvidenceTable('4.0b Loss components by interval (MPa)', selected[cols].copy(), gid+' | '+scope))
            cols=['Group ID','No. strands','Pjack/strand_kN','Pe_transfer/strand_kN','Pe_construction/strand_kN','Pe_eff_final/strand_kN','Total loss %']
            if len(result)<=12 and all(k in result for k in cols):
                chapter.tables.append(EvidenceTable('4.0c Applied force summary (kN/strand)',result[cols].copy(),scope))
            totals=frame(state.get('girder_prestress_code_loss_summary_table'))
            if not totals.empty and len(totals)<=10:
                chapter.tables.append(EvidenceTable('4.0d Total prestress force and losses',totals,scope))

        def add(title, formula, subs, val, reference):
            chapter.calculations.append(Calculation(gid+' | '+title,formula,subs,val,reference))
        fpj=num(row.get('fpj_MPa')); es=num(row.get('ES loss MPa'))
        add('Jacking stress','fpj = 1000 Pjack / Aps,strand',
            f'1000 × {fmt(row.get("Pjack/strand_kN"))} / {fmt(area)}',
            f'fpj = {fmt(fpj)} MPa','Force-to-stress conversion; AASHTO §5.9.3 loss framework.')
        if 'ACI' not in basis:
            P = M = dy = Ag = Ig = None
            yc = num(inputs.get('centroid_y_from_bottom_mm'))
            Ag = num(inputs.get('section_area_mm2')); Ig = num(inputs.get('section_Ix_mm4'))
            if yc is not None and groups and Ag and Ig and all(k in result for k in ('Group ID','fpj_MPa','ES loss MPa')):
                lookup = {str(r['Group ID']):r for r in result.to_dict('records')}
                if set(groups) == set(lookup) and all(num(lookup[k].get('fpj_MPa')) is not None and num(lookup[k].get('ES loss MPa')) is not None for k in groups):
                    P = sum(v['no_strands']*v['area_per_strand_mm2']*max(0,num(lookup[k]['fpj_MPa'])-num(lookup[k]['ES loss MPa'])) for k,v in groups.items())
                    M = sum(v['no_strands']*v['area_per_strand_mm2']*max(0,num(lookup[k]['fpj_MPa'])-num(lookup[k]['ES loss MPa']))*(v['y_mm_from_bottom']-yc) for k,v in groups.items())
                    dy = g['y_mm_from_bottom']-yc
            add('Concrete stress at strand level','fcgp ≈ max[0, Pt/Ag + Mt × (yp − yc)/Ig]',
                f'Pt={fmt(P/1000 if P is not None else None)} kN; Mt={fmt(M/1e6 if M is not None else None)} kN·m; yp−yc={fmt(dy)} mm; Ag={fmt(Ag)} mm²; Ig={fmt(Ig)} mm⁴',
                f'fcgp = {fmt(row.get("fcgp_MPa"))} MPa (stored converged value)',ref+' | app post-ES prestress-only gross-section approximation')
            add('Elastic shortening','ΔfpES = (Ep / Eci) × fcgp',
                f'({fmt(g.get("Ep_MPa"))} / {fmt(inputs.get("Eci_MPa"))}) × {fmt(row.get("fcgp_MPa"))} MPa',
                f'ΔfpES = {fmt(es)} MPa (stored)',ref)
            chapter.notes.append('Elastic shortening is the app’s iterative prestress-only gross-section approximation; the code fcgp definition also considers member self-weight. Treat the result as a review estimate.')
        else:
            add('Elastic shortening','ΔfpES = (Ep / Eci) × fcir',
                f'Ep = {fmt(g.get("Ep_MPa"))} MPa; Eci = {fmt(inputs.get("Eci_MPa"))} MPa; fcir = {fmt(row.get("fcgp_MPa"))} MPa',
                f'ΔfpES = {fmt(es)} MPa (stored)',ref)
        if 'refined' in basis.lower():
            group_rows = intervals.loc[intervals['Group ID'].astype(str).eq(gid)] if 'Group ID' in intervals else pd.DataFrame()
            for label, reference, formulas in [
                ('Transfer → deck placement','AASHTO LRFD 9th Ed. §5.9.3.4.2a–c',
                 'ΔfpSR = εbid Ep Kid; ΔfpCR = (Ep/Eci) ψ(td,ti) Kid fcgp; ΔfpR1 = max[0, fpt/KL (fpt/fpy − 0.55)]'),
                ('Deck placement → final','AASHTO LRFD 9th Ed. §5.9.3.4.3a–d',
                 'ΔfpSD = εbdf Ep Kdf; ΔfpCD = max[0, (Ep/Eci)max[0, ψ(tf,ti)−ψ(td,ti)] Kdf fcgp + (Ep/Ec) ψ(tf,td) Kdf Δfcd]; ΔfpR2 = ΔfpR1; ΔfpSS = max[0, (Ep/Ec) Δfcdf Kdf (1+0.7ψ(tf,td))]')]:
                matches = group_rows.loc[group_rows['Interval'].eq(label)] if 'Interval' in group_rows else pd.DataFrame()
                if len(matches)==1:
                    r=matches.iloc[0]
                    ep=fmt(g.get('Ep_MPa')); eci=fmt(inputs.get('Eci_MPa')); fcgp=fmt(row.get('fcgp_MPa'))
                    if label.startswith('Transfer'):
                        expr=f'SR: {fmt(inputs.get("eps_bid"))} × {ep} × {fmt(inputs.get("Kid"))}; CR: ({ep}/{eci}) × {fmt(inputs.get("psi_td_ti"))} × {fmt(inputs.get("Kid"))} × {fcgp}'
                        fpt=max(fpj-es,0) if es is not None else None
                        kl=7 if 'stress' in str(inputs.get('relaxation_class','')).lower() and 'relieved' in str(inputs.get('relaxation_class','')).lower() else 30 if inputs else None
                        expr+=f'; R1: ({fmt(fpt)}/{fmt(kl)}) × ({fmt(fpt)}/{fmt(inputs.get("fpy_MPa"))} − 0.55)'
                    else:
                        ec=fmt(inputs.get('Ec_MPa')); kd=fmt(inputs.get('Kdf')); psi=fmt(inputs.get('psi_tf_td'))
                        expr=f'SD: {fmt(inputs.get("eps_bdf"))} × {ep} × {kd}; CD: ({ep}/{eci}) × max[0, {fmt(inputs.get("psi_tf_ti"))} − {fmt(inputs.get("psi_td_ti"))}] × {kd} × {fcgp} + ({ep}/{ec}) × {psi} × {kd} × {fmt(inputs.get("delta_fcd_MPa"))}; SS: ({ep}/{ec}) × {fmt(inputs.get("delta_fcdf_MPa"))} × {kd} × (1+0.7 × {psi})'
                    sub = ' + '.join(fmt(r.get(k)) for k in ('Shrinkage loss MPa','Creep loss MPa','Relaxation loss MPa','Deck shrinkage loss MPa'))
                    if bound:
                        expressions=expr.split('; ')
                        if label.startswith('Transfer'):
                            components=[('Shrinkage before deck','ΔfpSR = max[0, εbid Ep Kid]',expressions[0],'Shrinkage loss MPa'),
                                        ('Creep before deck','ΔfpCR = max[0, (Ep/Eci) ψ(td,ti) Kid fcgp]',expressions[1],'Creep loss MPa'),
                                        ('Relaxation before deck','ΔfpR1 = max[0, fpt/KL (fpt/fpy − 0.55)]',expressions[2],'Relaxation loss MPa')]
                        else:
                            components=[('Shrinkage after deck','ΔfpSD = max[0, εbdf Ep Kdf]',expressions[0],'Shrinkage loss MPa'),
                                        ('Creep after deck','ΔfpCD = max[0, (Ep/Eci)max[0, ψ(tf,ti)−ψ(td,ti)] Kdf fcgp + (Ep/Ec) ψ(tf,td) Kdf Δfcd]',expressions[1],'Creep loss MPa'),
                                        ('Relaxation after deck','ΔfpR2 = ΔfpR1','Uses recorded first-interval relaxation (app assumption).','Relaxation loss MPa'),
                                        ('Deck shrinkage effect','ΔfpSS = max[0, (Ep/Ec) Δfcdf Kdf (1+0.7ψ(tf,td))]',expressions[2],'Deck shrinkage loss MPa')]
                        for title, formula, substitution, key in components:
                            add(title,formula,substitution,f'{fmt(r.get(key))} MPa (stored)',reference+' | app preview')
                        add(label+' subtotal',('Δfp,1 = ΔfpSR + ΔfpCR + ΔfpR1' if label.startswith('Transfer') else 'Δfp,2 = ΔfpSD + ΔfpCD + ΔfpR2 + ΔfpSS'),sub,
                            f'{fmt(r.get("Subtotal loss MPa"))} MPa; Pe = {fmt(r.get("Pe at end/strand_kN"))} kN/strand',reference+' | app preview')
                    else:
                        add(label, formulas, expr+'; stored component sum (MPa): '+sub,
                            f'{fmt(r.get("Subtotal loss MPa"))} MPa; Pe = {fmt(r.get("Pe at end/strand_kN"))} kN/strand', reference+' | app preview')
            chapter.notes.append('Refined app preview adds non-negative deck shrinkage loss and repeats first-interval relaxation. The code treats deck shrinkage as a gain in Eq. 5.9.3.4.1-1; review these implementation differences and actual coefficients before design acceptance.')
        elif 'approximate' in basis.lower() and 'AASHTO' in basis:
            h=num(inputs.get('humidity_percent')); fci=num(inputs.get('fci_MPa'))
            A=num(inputs.get('section_area_mm2'))
            aps=sum(float(z['area_per_strand_mm2'])*int(z['no_strands']) for z in groups.values()) if groups else None
            gamma_h=1.7-.01*h if h is not None else None
            gamma_st=5/(1+fci/6.894757293168361) if fci is not None and fci>0 else None
            fpR=(10 if 'stress' in str(inputs.get('relaxation_class','')).lower() and 'relieved' in str(inputs.get('relaxation_class','')).lower() else 2.4) if inputs else None
            fpt=max(fpj-es,0) if es is not None else None
            add('Time-dependent loss','ΔfpLT = 10 fpt (Aps/Ag) γh γst + 12 γh γst + ΔfpR (ksi); γh=1.7−0.01H; γst=5/(1+fci [ksi])',
                f'H={fmt(h)}%; γh={fmt(gamma_h)}; γst={fmt(gamma_st)}; 10 × {fmt(fpt/6.894757293168361 if fpt is not None else None)} × ({fmt(aps)}/{fmt(A)}) × {fmt(gamma_h)} × {fmt(gamma_st)} + 12 × {fmt(gamma_h)} × {fmt(gamma_st)} + {fmt(fpR)} ksi',
                f'ΔfpLT = {fmt(row.get("LT loss MPa"))} MPa (stored)',LT+' | app uses post-ES fpt, rather than code pre-transfer fpi.')
        elif 'ACI' in basis:
            add('Time-dependent loss','ΔfpLT = ΔfpCR + ΔfpSH + ΔfpRE',
                str(row.get('Engineering note') or 'Individual components not recorded.'),
                f'ΔfpLT = {fmt(row.get("LT loss MPa"))} MPa (stored)',ref)
        add('Effective force at transfer and final','Pe,t = Aps max(0, fpj − ΔfpES)/1000; Pe,f = Aps max(0, fpj − ΔfpES − ΔfpLT)/1000',
            f'Aps,strand={fmt(area)} mm²; fpj={fmt(fpj)}; ES={fmt(es)}; LT={fmt(row.get("LT loss MPa"))} MPa',
            f'Pe,t={fmt(row.get("Pe_transfer/strand_kN"))}; Pe,c={fmt(row.get("Pe_construction/strand_kN"))}; Pe,f={fmt(row.get("Pe_eff_final/strand_kN"))} kN/strand; loss={fmt(row.get("Total loss %"))}% (stored)',
            'Stage-force conversion; '+(REFINED if 'refined' in basis.lower() else ref))
        add('Total jacking loss','Δfp,total = fpj − fp,final; loss % = 100 Δfp,total / fpj',
            f'100 × {fmt(row.get("Total loss MPa"))} / {fmt(fpj)}',
            f'Δfp,total = {fmt(row.get("Total loss MPa"))} MPa; loss = {fmt(row.get("Total loss %"))}% (stored)',
            'Force-state reconciliation; AASHTO §5.9.3 loss framework.')
    else:
        chapter.notes.append('No component-loss calculation result is stored in this session. Calculate/apply under Prestress / Losses to include the complete ES and time-dependent substitutions. A legacy strand-force input is not evidence of which code method produced it.')
        chapter.calculations.append(Calculation('Method basis | Elastic shortening','ΔfpES = (Ep/Eci) × fcgp',
            'Original loss input and fcgp not recorded; no substitution inferred.', 'Not calculated in report.', ES))
        chapter.calculations.append(Calculation('Method basis | Time-dependent loss',
            'Approximate: ΔfpLT = 10 fpi (Aps/Ag) γh γst + 12 γh γst + ΔfpR (ksi); refined: interval losses with deck shrinkage gain',
            'Method, coefficients and interval evidence not recorded.', 'Not calculated in report.', LT+'; '+REFINED))
    if representative:
        gid=str(representative.get('Group ID') or 'Strand group')
        area=num(representative.get('Area/Strand_mm2'))
        pt=num(representative.get('Pe_transfer/strand_kN')); pc=num(representative.get('Pe_construction/strand_kN')); pf=num(representative.get('Pe_eff_final/strand_kN'))
        if row is None:
            chapter.tables.insert(0, EvidenceTable('4.0 Essential recorded strand inputs',fields_table({
                'Group':gid,'No. strands':representative.get('No. Strands'),'Area per strand (mm²)':area,
                'Pe transfer (kN/strand)':pt,'Pe construction (kN/strand)':pc,'Pe final (kN/strand)':pf,
                'Source':'Applied strand layout; jacking stress and method not established'}),'Recorded stage forces'))
        chapter.calculations.append(Calculation(gid+' | Applied stage-force loss',
            'ΔP(t→f) = Pe,t − Pe,f; loss(t→f) = 100 ΔP/Pe,t',
            f'{fmt(pt)} − {fmt(pf)} kN/strand; 100 × ({fmt(pt)} − {fmt(pf)}) / {fmt(pt)}',
            f'ΔP={fmt(pt-pf)} kN/strand; {fmt(100*(pt-pf)/pt)}% of transfer force (not total jacking loss)',
            'Recorded applied force-state arithmetic; not a code-component loss estimate.'))
