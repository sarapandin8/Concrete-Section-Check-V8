"""Decision-first presentation of existing SLS results; no calculation or writes."""
import math


def finite(value):
    try:
        value = float(value)
        return value if math.isfinite(value) else None
    except (TypeError, ValueError):
        return None


def priority(row):
    dc = row.get('Utilization')
    number = math.inf if str(dc) == '∞' else finite(dc)
    return ('FAIL' in str(row.get('Status')), number if number is not None else -math.inf)


def default_stage(result, requested=None):
    stages = result['stages']
    if requested in stages:
        return requested
    failed = [r for r in result['summary'] if 'FAIL' in str(r.get('Status')) and r.get('Stage') in stages]
    if failed:
        return max(failed, key=priority)['Stage']
    return 'Service stage' if 'Service stage' in stages else next(iter(stages))


def lifting_decision(stored):
    """All-case lifting check, independent of the selected graph case."""
    rows = stored.get('checks', [])
    summary = stored['summary']
    failed = [r for r in rows if 'FAIL' in str(r.get('Status'))]
    row = max(failed, key=priority) if failed else summary
    actual, limit = finite(row.get('Actual stress (MPa)')), finite(row.get('Limit stress (MPa)'))
    demand = str(row.get('Controls') or row.get('Demand') or 'Stress')
    # Only characterize exceedance on a recorded failing check with valid values.
    excess = None
    if 'FAIL' in str(row.get('Status')) and actual is not None and limit is not None:
        if demand == 'Tension':
            excess = max(0., actual - abs(limit))
        elif demand == 'Compression':
            excess = max(0., -actual - abs(limit))
    return {'status': summary.get('Status', 'REVIEW'), 'row': row, 'demand': demand,
            'actual': actual, 'limit': limit, 'excess': excess,
            'failed_checks': len(failed), 'cases': len(stored.get('cases', {}))}


def auxiliary_actions(summary, *, final_fc=None):
    """Prioritize stress reduction/strength before reinforcement detailing.
    All values reference the existing conditional audit, not production limits.
    """
    actions = []
    if summary['conditional_dc'] > 1:
        actions.append("Stress exceeds even the conditional limit. Adding ordinary bars alone does not clear this stress check.")
        target = summary['minimum_fc_fixed_stress_mpa']
        action = f"Fixed-stress conditional strength target: {target:.2f} MPa (current {summary['fc_mpa']:.2f} MPa)."
        cap = finite(final_fc)
        if cap is not None and target > cap:
            action += f" Above specified final f’c ({cap:.2f} MPa); investigate lifting position or prestress layout instead of increasing the input alone."
        else:
            action += " Verify actual stage strength and recalculate losses and stress at the actual age."
        actions.append(action)
    if not summary['potential_steel_sufficient']:
        area = finite(summary['max_additional_area_mm2'])
        x = finite(summary['deficit_x_m'])
        if area is not None and x is not None:
            actions.append(f"Check tensile-face auxiliary bars at x = {x:.3f} m; reference-grade additional area {area:,.0f} mm², subject to development.")
        else:
            actions.append("Check tensile-face auxiliary bars and specify the actual steel grade before sizing.")
    if not summary['recorded_development_sufficient'] or summary['low_tension_zone_classification_review']:
        actions.append("Verify bonded tensile-face bars, development, anchorage and tensile-zone classification from drawings.")
    return actions


def first_screen_option(candidates):
    """Keep near-end research visibly distinct from in-range options."""
    for status in ('CONDITIONAL REVIEW', 'NEAR-END REVIEW'):
        for candidate in candidates:
            if candidate['status'] == status:
                return candidate
    return None
