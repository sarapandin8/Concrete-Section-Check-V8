"""Client-side draft editing with an explicit submit boundary.

Keep existing widget keys and canonical commit callbacks. The only callback
allowed inside a Streamlit form is the submit button's callback; it sees the
complete submitted table patch before the application reruns.
"""
from __future__ import annotations

import streamlit as st


def _commit_if_edited(ui, key, callback, args, kwargs):
    payload = ui.session_state.get(key)
    # An unchanged submit must not rotate revision keys or invalidate checks.
    if isinstance(payload, dict) and not any(
        payload.get(field) for field in ("edited_rows", "added_rows", "deleted_rows")
    ):
        return
    if payload is not None:
        callback(*(args or ()), **(kwargs or {}))


def batch_data_editor(data, *, key, on_change=None, args=None, kwargs=None,
                      ui=None, **options):
    """Batch grid edits, including pasted cells and dynamic row changes.

    Callers still receive the native editor's dataframe and own normalization,
    validation and model updates. Existing on_change callbacks are dispatched
    by Apply, not a cell edit. No draft data is added to the project file.
    """
    ui = st if ui is None else ui
    with ui.form(key=f"csp_apply_table152_{key}", clear_on_submit=False,
                 enter_to_submit=False, border=False):
        edited = ui.data_editor(data, key=key, **options)
        submit_options = {}
        if on_change is not None:
            submit_options = dict(on_click=_commit_if_edited,
                                  args=(ui, key, on_change, args, kwargs))
        ui.form_submit_button(
            "Apply table changes", type="primary", **submit_options,
            help="Commit all pending edits before saving, navigating, or running Analysis.",
        )
        ui.caption("Edit several cells or rows, then Apply. Unapplied edits are not in the project or analysis.")
    return edited
