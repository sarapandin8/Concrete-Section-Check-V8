"""Adopted Grade 1860 low-relaxation pretensioned girder material profile.

This is the existing application design basis (rounded fpy = 1670 MPa),
not a mill certificate or a claim that 1670 is exactly 0.90*fpu.
Do not use these defaults for the separate post-tensioning product catalogue.
"""
from math import isfinite
from types import MappingProxyType

GIRDER_FPU_MPA = 1860.0
GIRDER_FPY_MPA = 1670.0
GIRDER_EP_MPA = 195000.0
GIRDER_MATERIAL_BASIS = "Adopted Grade 1860 low-relaxation girder strand"
DEFAULT_GIRDER_STRAND_SIZE = "12.7 mm low-relaxation strand"

GIRDER_STRAND_SIZE_PROPERTIES = MappingProxyType({
    f"{diameter} mm low-relaxation strand": MappingProxyType({
        "diameter_mm": diameter, "area_mm2": area,
        "fpu_mpa": GIRDER_FPU_MPA, "fpy_mpa": GIRDER_FPY_MPA,
        "ep_mpa": GIRDER_EP_MPA, "recommended_edge_cl_mm": 45.0,
        "recommended_min_spacing_mm": spacing,
    })
    for diameter, area, spacing in ((12.7, 98.7, 50.0), (15.2, 140.0, 55.0))
})
GIRDER_STRAND_SIZE_OPTIONS = list(GIRDER_STRAND_SIZE_PROPERTIES)


def strand_size_properties(label):
    label = str(label or DEFAULT_GIRDER_STRAND_SIZE).strip()
    return dict(GIRDER_STRAND_SIZE_PROPERTIES.get(label, GIRDER_STRAND_SIZE_PROPERTIES[DEFAULT_GIRDER_STRAND_SIZE]))


def recorded_refined_material_issue(state):
    """Detect a *known* inconsistent historical solver input, without inferring
    the material used by legacy manual force states with no calculation audit.
    """
    snapshot = state.get("girder_prestress_code_loss_result_input_snapshot")
    if not isinstance(snapshot, dict) or snapshot.get("basis") != "AASHTO LRFD refined":
        return None
    try:
        fpy = float(snapshot["inputs"]["fpy_MPa"])
    except (KeyError, TypeError, ValueError):
        return None
    if not isfinite(fpy) or abs(fpy - GIRDER_FPY_MPA) > 1e-8:
        return (f"Recorded refined loss used fpy = {fpy:g} MPa; current girder material uses "
                f"{GIRDER_FPY_MPA:g} MPa. Recalculate/apply loss or independently review and apply "
                "manual stage forces before using them for the current design.")
    return None
