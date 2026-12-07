"""Default complete calculation report; only stored evidence, no analysis command."""
from __future__ import annotations

from datetime import datetime, timezone, timedelta
import logging
import json
from time import monotonic
from .report_download import render_standard_download, DOCX_NAME, DOCX_MIME
from .file_save150 import render_save_as

import pandas as pd
import streamlit as st

from concrete_pmm_pro.reporting.bg40_data import (
    build_report_figure, source_signature,
)
from concrete_pmm_pro.reporting.workflow_reports import build_workflow_report, workflow_key, LABELS
from concrete_pmm_pro.reporting.bg40_word import build_bg40_word_report, build_evidence_zip
from concrete_pmm_pro.reporting.report_models import ReportMetadata
from concrete_pmm_pro.reporting.source_stream import preparation_progress, checkpoint
from concrete_pmm_pro.reporting.figure_export import report_export_slot
from concrete_pmm_pro.reporting.export_runtime import (
    RELEASE, check_export_headroom, environment_snapshot, memory_snapshot,
)

ARTIFACT_KEY = '_bg40_report137_artifact'
ERROR_KEY = '_bg40_report82_error'
LOGGER = logging.getLogger(__name__)
if not LOGGER.handlers:
    handler = logging.StreamHandler()
    handler.setFormatter(logging.Formatter('%(asctime)s %(levelname)s %(message)s'))
    LOGGER.addHandler(handler)
LOGGER.setLevel(logging.INFO)
LOGGER.propagate = False
DIAGNOSTICS_KEY = '_bg40_cloud85_export_diagnostics'


def supports_complete_report(state):
    return workflow_key(state) in LABELS


def _text(value, default=''):
    if value is None or value is pd.NA:
        return default
    if isinstance(value, float) and pd.isna(value):
        return default
    text = str(value).strip()
    return default if text.lower() in {'', 'nan', 'none', '<na>'} else text


def default_metadata(state):
    """Use project details automatically; optional edits are applied together."""
    def value(widget, *keys, default=''):
        if widget in state:
            return _text(state.get(widget), default)
        return next((_text(state.get(k)) for k in keys if _text(state.get(k))), default)
    today = datetime.now(timezone(timedelta(hours=7))).date().isoformat()
    return ReportMetadata(
        report_title=value('bg40_80_title', 'report_title', default='Structural Design Calculation'),
        project_name=value('bg40_80_project', 'project_name') or None,
        prepared_by=value('bg40_80_prepared', 'report_prepared_by', 'designer') or None,
        checked_by=value('bg40_80_checked', 'report_checked_by') or None,
        revision=value('bg40_80_revision', 'report_revision', default='Draft'),
        report_date=value('bg40_80_date', 'report_date', default=today),
        organization=_text(state.get('organization')) or None,
        project_number=_text(state.get('project_number')) or None,
        note=_text(state.get('report_note')) or None,
    )


def artifact_is_current(state, metadata, *, include_figures=True, include_appendices=True):
    saved = state.get(ARTIFACT_KEY)
    return bool(isinstance(saved, dict) and saved.get('signature') == source_signature(
        state, metadata, include_figures, include_appendices))


def build_complete_artifact(state, metadata, report=None, *, progress=None, compact=True, include_evidence=False):
    """The same full export is used by the UI, with no per-content switches."""
    def notify(message, fraction):
        checkpoint(message, fraction)
    with report_export_slot(), preparation_progress(progress):
        report = report or build_workflow_report(state, metadata)
        from concrete_pmm_pro.reporting.report_volumes137 import main_volume
        body = main_volume(report) if compact else report
        docx = build_bg40_word_report(body, state, include_figures=True,
            include_appendices=not compact, require_all_figures=True, progress=notify, compact=compact)
        notify('Verifying that the stored results are still current', .86)
        signature = source_signature(state, metadata)
        if signature != report.signature:
            raise ValueError('Report inputs changed during export. Build the current report again.')
        evidence = (build_evidence_zip(report, docx,
            progress=lambda message, fraction: notify(message, .90+.09*fraction)) if include_evidence else None)
        notify('Complete report ready to download', 1.)
        return {'signature': signature, 'docx': docx,
            'evidence': evidence,
            'figures': list(report.figure_audit), 'status': report.status,
            'chapters': len(report.chapters), 'compact': compact}


def _report_details(state):
    metadata = default_metadata(state)
    with st.expander('Report details — optional', expanded=False), st.form('bg40_88_details'):
        st.caption('Project details are filled automatically. These edits affect the report only.')
        st.text_input('Report title', value=metadata.report_title, key='bg40_80_title')
        st.text_input('Project name', value=metadata.project_name or '', key='bg40_80_project')
        a, b, c = st.columns(3)
        a.text_input('Prepared by', value=metadata.prepared_by or '', key='bg40_80_prepared')
        b.text_input('Checked by', value=metadata.checked_by or '', key='bg40_80_checked')
        c.text_input('Revision', value=metadata.revision, key='bg40_80_revision')
        st.text_input('Report date', value=metadata.report_date or '', key='bg40_80_date')
        st.form_submit_button('Apply report details')
    return default_metadata(state)


def _render_preview(report, state, metadata):
    panel = st.expander('Report preview and source evidence', expanded=False,
        key='bg40_83_preview_open', on_change='rerun')
    if not panel.open:
        return
    with panel:
        try:
            report = report or build_workflow_report(state, metadata)
        except Exception as exc:
            LOGGER.exception('BG40 report preview failed')
            st.error('Report preview could not be loaded: ' + str(exc))
            return
        st.caption('The Word report includes all calculations and figures. Long tables are summarized; full rows remain available in source evidence.')
        if report.warnings:
            for warning in report.warnings:
                st.warning(warning)
        st.dataframe(pd.DataFrame([{'Chapter': c.number, 'Title': c.title,
            'Status': c.status, 'Figures': len(c.figures)} for c in report.chapters]),
            hide_index=True, width='stretch')
        index = st.selectbox('Chapter to preview', list(range(len(report.chapters))),
            format_func=lambda i: f'{i+1}. {report.chapters[i].title}', key='bg40_80_chapter')
        chapter = report.chapters[index]
        st.markdown(f'#### Chapter {chapter.number} {chapter.title}')
        for note in chapter.notes:
            st.write(note)
        for table in chapter.tables:
            st.markdown('**' + table.title + '**')
            st.caption('Source: ' + table.source)
            if len(table.data) > 200:
                st.caption(f'Preview: first 200 of {len(table.data):,} rows. Source evidence retains all rows; Word shows governing results.')
            st.dataframe(table.data.head(200), hide_index=True, width='stretch')
        for calc in chapter.calculations:
            st.markdown('**' + calc.title + '**')
            st.caption('Reference: ' + calc.reference)
            st.text(calc.formula)
            if calc.substitution:
                st.text(calc.substitution)
            st.write('Result: ' + calc.result)
        if chapter.figures:
            which = st.selectbox('Figure to preview', list(range(len(chapter.figures))),
                format_func=lambda i: chapter.figures[i]['title'], key='bg40_80_figure_' + str(index))
            if st.button('Show stored report figure', key='bg40_80_show_figure'):
                figure = build_report_figure(state, chapter.figures[which])
                if figure is not None:
                    st.plotly_chart(figure, width='stretch', key='bg40_80_chart')


def _render_workspace(state):
    if not supports_complete_report(state):
        return
    st.markdown('## Calculation Report')
    st.caption('BG40 R10 Word format · aligned equations, substituted values and results. · ' + RELEASE)
    metadata = _report_details(state)
    st.caption('Stored Analysis results are checked when creating the report. Opening this page does not build the document or its charts.')
    if state.get('section_preset_key') == 'parametric_i_girder':
        from concrete_pmm_pro.serviceability.igird_loss_evidence143 import status as loss_evidence_status
        evidence = loss_evidence_status(state)
        if evidence == 'CURRENT':
            st.caption('Chapter 4: saved loss calculation and applied Pe match current inputs.')
        elif evidence in {'STALE', 'INVALID'}:
            st.warning('Chapter 4: saved loss evidence is stale or invalid. Calculate and apply current losses in Prestress / Force States / Losses.')
        else:
            st.caption('Chapter 4: legacy/manual stage forces are reported as recorded. For component substitutions, calculate and use losses once and save the project JSON.')

    st.warning('Report export does not confirm engineering acceptance. FAIL, REVIEW, STALE, missing checks and source scope limitations are retained; missing checks are not calculated here.')
    report = None
    try:
        current = artifact_is_current(state, metadata)
    except Exception as exc:
        LOGGER.exception('BG40 report currency check failed')
        state[ERROR_KEY] = str(exc)
        current = False
    label = 'Rebuild Word report' if current else 'Create Word report'
    if st.button(label, type='secondary' if current else 'primary',
                 width='stretch', key='bg40_80_build'):
        # Release the previous export before allocating a replacement. Never
        # retain a failed replacement as an apparently complete download.
        state.pop(ARTIFACT_KEY, None)
        current = False
        progress_bar = st.progress(0., text='Preparing stored report sources…')
        started = monotonic()
        diagnostics = {'environment':environment_snapshot()}
        state[DIAGNOSTICS_KEY] = diagnostics
        LOGGER.info('%s export start %s', RELEASE, json.dumps(diagnostics['environment']))
        def progress(message, fraction):
            diagnostics.update(stage=message, fraction=fraction,
                elapsed_seconds=round(monotonic()-started, 2))
            snapshot = check_export_headroom()
            diagnostics['memory'] = snapshot
            LOGGER.info('%s %.2fs %.0f%% %s %s', RELEASE,
                monotonic()-started, 100*fraction, message, json.dumps(snapshot))
            progress_bar.progress(float(fraction), text=message)
        try:
            with report_export_slot(), preparation_progress(progress):
                progress('Reading stored Analysis results', .02)
                report = build_workflow_report(state, metadata)
                state[ARTIFACT_KEY] = build_complete_artifact(state, metadata, report, progress=progress)
            state.pop(ERROR_KEY, None)
            current = True
        except Exception as exc:
            diagnostics.update(error=str(exc), memory=memory_snapshot(),
                elapsed_seconds=round(monotonic()-started, 2))
            LOGGER.exception('%s complete report export failed', RELEASE)
            state[ERROR_KEY] = str(exc)
        finally:
            progress_bar.empty()
    if state.get(ERROR_KEY):
        st.error('The complete report could not be created. Retry after resolving the export error below. '
                 'A report with missing figures is not offered as a complete download.')
        with st.expander('Export error details', expanded=False):
            st.text(state[ERROR_KEY])
            if state.get(DIAGNOSTICS_KEY):
                st.json(state[DIAGNOSTICS_KEY])
    if current:
        saved = state[ARTIFACT_KEY]
        browser_ready = render_save_as(saved['docx'], filename=DOCX_NAME, mime=DOCX_MIME,
            key='bg40_word_save_as151', label='Save Word Report As…', picker_id='csp-word-report',
            cache=saved, cache_key='_browser_download88', download_label='Download Word report (.docx)')
        if not browser_ready:
            render_standard_download(saved['docx'])
        st.caption(f"Compact Word file prepared · {len(saved['figures'])} figures embedded · BG40 R10 layout.")
        st.caption('Engineering status: ' + saved['status'])
        with st.expander('Appendix A — calculation records and full analysis tables', expanded=False):
            if browser_ready:
                render_standard_download(saved['docx'])
            st.caption('Optional full source tables and audit data. The Word report is already ready.')
            if saved.get('evidence') is None and st.button('Prepare Appendix A', key='bg40_87_prepare_evidence'):
                try:
                    with st.spinner('Preparing full source evidence…'), report_export_slot():
                        evidence_report = build_workflow_report(state, metadata)
                        if evidence_report.signature != saved['signature']:
                            raise ValueError('Source changed. Create the current Word report first.')
                        evidence_report.figure_audit = saved['figures']
                        evidence = build_evidence_zip(evidence_report, saved['docx'])
                        if source_signature(state, metadata) != saved['signature']:
                            raise ValueError('Source changed during evidence export. Rebuild the report.')
                        saved['evidence'] = evidence
                except Exception as exc:
                    LOGGER.exception('Source evidence export failed')
                    st.error('Source evidence could not be prepared: ' + str(exc))
            if saved.get('evidence') is not None:
                render_save_as(saved['evidence'], filename='Concrete_Section_Pro_Report_Evidence_BG40.zip',
                    mime='application/zip', key='bg40_evidence_save_as150',
                    label='Save Report and Appendix A As…', picker_id='csp-report-evidence',
                    cache=saved, cache_key='_evidence_save151')
                st.download_button('Download report and Appendix A (.zip)', saved['evidence'],
                    file_name='Concrete_Section_Pro_Report_Evidence_BG40.zip',
                    mime='application/zip', key='bg40_80_evidence', width='stretch', on_click='ignore')
    elif state.get(ARTIFACT_KEY):
        st.warning('STALE — report inputs, stored results or report details changed. Create the complete Word report again before downloading.')
    _render_preview(report, state, metadata)


def render(state):
    # The fixed Streamlit toolbar is 60px tall; reserve room for the heading.
    # Scope the wider canvas to Report/QA so other workspaces keep their layout.
    st.html("""<style>
    body:has(.st-key-csp_report88) [data-testid="stMainBlockContainer"] {
        max-width:none!important; width:100%!important;
        padding:4.75rem 1.25rem 1.5rem!important;
        box-sizing:border-box!important;
    }
    .st-key-csp_report88 {width:100%;min-width:0;}
    @media(max-width:640px) {
      body:has(.st-key-csp_report88) [data-testid="stMainBlockContainer"] {
        padding-left:.75rem!important;padding-right:.75rem!important;
      }
    }
    </style>""")
    with st.container(key='csp_report88'):
        _render_workspace(state)
