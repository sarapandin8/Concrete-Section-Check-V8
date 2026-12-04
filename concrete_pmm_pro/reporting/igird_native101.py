"""Use the existing native CSI paired ULS figures, not newly constructed curves.

One governing LC/source family per member/check keeps the calculation report
compact. Other cases remain in stored result tables and full evidence. A missing
source bound is a disclosed omission, never substituted by another family.
"""
from concrete_pmm_pro.ui import igird_maxmin_charts as mm
from concrete_pmm_pro.ui.igird_case_review import FRAME_KEYS, controlling_result


def view_for(check):
    return mm.UTILIZATION_VIEW if check == 'Shear + Torsion' else mm.DEMAND_VIEW


def plan(package, *, member, check, control, after_label):
    case = str((control.get('row') or {}).get('Case') or '')
    family = mm.family_for_case(mm.csi_bound_families(package['rows']), case)
    if family is None:
        # The accepted single-case route remains for static/app-column input.
        return [{'kind':'uls', 'check':check, 'member':member,
                 'title':check+' demand and resistance for '+member,
                 'after_label':after_label}], []
    result = package['result'][FRAME_KEYS[check]]
    figures, notes = [], []
    for step in ('Max','Min'):
        cases = family.groups[step]
        if not cases:
            notes.append(f'{member} | {check} | {family.source["case"]} | {step}: no imported source rows in this family. No values inferred.')
            continue
        stored = mm.select_cases(result, cases)
        if stored.empty and view_for(check) == mm.UTILIZATION_VIEW:
            notes.append(f'{member} | {check} | {family.source["case"]} | {step}: no stored utilization checks. Calculate in Analysis; no values inferred.')
            continue
        if stored.empty:
            notes.append(f'{member} | {check} | {family.source["case"]} | {step}: demand only; no stored design checks.')
        figures.append({'kind':'uls', 'check':check, 'member':member,
                        'native_figure':True, 'family_token':family.token,
                        'family_cases':list(cases), 'bound':step,
                        'governing_case':case, 'view':view_for(check),
                        'title':f'{member} | {check} | {family.source["case"]} | {step}',
                        'after_label':after_label,
                        'caption':'Native CSI ItemType; original occurrence sets retained. Other LCs remain in stored result tables and evidence.'})
    return figures, notes


def render(state, spec, *, package, code_label):
    """Validate the planned selection again against current, qualified source."""
    check = spec['check']
    if spec.get('bound') not in ('Max','Min') or spec.get('view') != view_for(check):
        return None
    result = package['result'][FRAME_KEYS[check]]
    control = controlling_result(result, check)
    case = str((control.get('row') or {}).get('Case') or '')
    if case != spec.get('governing_case'):
        return None
    family = mm.family_for_case(mm.csi_bound_families(package['rows']), case)
    if (family is None or family.token != spec.get('family_token') or
            list(family.groups[spec['bound']]) != spec.get('family_cases')):
        return None
    figures = mm.make_bound_figures(state, package, family=family,
        member=spec['member'], check_name=check, code_label=code_label,
        view=spec['view'])
    fig = figures.get(spec['bound'])
    if fig is None:
        return None
    meta = fig.layout.meta or {}
    if (meta.get('igird_maxmin_family') != family.token or
        meta.get('igird_maxmin_step') != spec['bound'] or
        meta.get('igird_maxmin_member') != spec['member'] or
        meta.get('igird_maxmin_check') != check or
        list(meta.get('igird_maxmin_cases') or []) != spec['family_cases']):
        return None
    return fig
