"""Memory-pressure recovery tests with a real owned worker process and simulated accounting."""
import subprocess
import sys
from pathlib import Path
from io import BytesIO
from types import SimpleNamespace
from tempfile import TemporaryDirectory
from unittest import TestCase, main
from unittest.mock import patch

from concrete_pmm_pro.reporting import export_runtime as runtime
from concrete_pmm_pro.reporting import figure_export as images


class Figure:
    def to_json(self):
        return '{"data":[{"x":[0,1],"y":[0,2]}],"layout":{}}'


class MemoryRecovery(TestCase):
    def test_70_figures_reclaim_idle_worker_before_hard_guard(self):
        # Fake worker only replaces PNG encoding (Kaleido is not required for
        # this process lifecycle test). Every real subprocess is owned/reaped.
        workers = []
        original_start = images._StaticImageRenderer._start
        with TemporaryDirectory() as folder:
            worker = Path(folder)/'worker.py'
            worker.write_text(
                'import sys,json,pathlib\n'
                'for line in sys.stdin:\n'
                ' r=json.loads(line)\n'
                ' pathlib.Path(sys.argv[1], "frame.png").write_bytes('
                + repr(images._PNG_SIGNATURE+b'fixture') + ')\n'
                ' print(json.dumps({"id":r["id"], "ok":True}),flush=True)\n')
            def start(renderer):
                original_start(renderer)
                # The real worker is lazy; replace it before its first request.
                images._terminate_process_tree(renderer.process)
                renderer.process.stdin.close()
                renderer.process.stdout.close()
                self.assertTrue(all(p.poll() is not None for p in workers))
                renderer.process = subprocess.Popen([sys.executable, str(worker), renderer.directory.name],
                    stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=renderer.stderr,
                    text=True, encoding='utf-8', start_new_session=(sys.platform!='win32'))
                workers.append(renderer.process)
            with patch.object(images._StaticImageRenderer, '_start', start), images.static_image_export_session() as renderer:
                def snapshot():
                    # Initial headroom from reported incident. A live renderer
                    # adds pressure per image and is reclaimed by close().
                    used = 2289.1 + (450 + 100*renderer.frames if renderer.process else 0)
                    return {'container_used_mib':used,'container_limit_mib':3072.,
                            'container_headroom_mib':3072.-used}
                with patch.object(runtime,'memory_snapshot',side_effect=snapshot):
                    for i in range(70):
                        if i >= 53:  # dense slab figures
                            runtime.reclaim_export_memory()
                        runtime.check_export_headroom()
                        data,warnings=images.plotly_figure_to_png_bytes(Figure())
                        self.assertEqual(data,images._PNG_SIGNATURE+b'fixture')
                        self.assertFalse(warnings)
                        if i >= 53:
                            runtime.reclaim_export_memory()
                    runtime.reclaim_export_memory()
                    self.assertGreater(runtime.check_export_headroom()['container_headroom_mib'],700)
            self.assertGreater(len(workers),1)
            self.assertTrue(all(p.poll() is not None for p in workers))

    def test_word_keeps_all_70_figures_and_reclaims_around_dense_plots(self):
        import pandas as pd
        from PIL import Image
        from docx import Document
        from concrete_pmm_pro.reporting import bg40_word as word
        from concrete_pmm_pro.reporting.bg40_data import Chapter, CalculationReport
        from concrete_pmm_pro.reporting.report_models import ReportMetadata
        from concrete_pmm_pro.reporting.bg40_print import PrintFigure
        ch = Chapter(10,'Review deck')
        ch.figures = [dict(kind='slab_plan' if i >= 53 else 'system',
                           title=f'QA chart {i+1}') for i in range(70)]
        report = CalculationReport(ReportMetadata(), 'QA', [ch], pd.DataFrame(),
            pd.DataFrame(), 'qa', 'REVIEW', [], workflow_key='bridge_beam')
        fig = SimpleNamespace(layout=SimpleNamespace(meta={}))
        png = BytesIO()
        Image.new('RGB',(40,20),'white').save(png,format='PNG')
        events=[]
        def render(*a,**kw):
            events.append('render')
            return png.getvalue(),[]
        def build(state,spec):
            events.append('build')
            return fig
        def reclaim():
            events.append('reclaim')
        with patch.object(word,'source_signature',return_value='qa'), \
             patch.object(word,'build_report_figure',side_effect=build), \
             patch.object(word,'prepare_print_figure',return_value=PrintFigure(fig,'')), \
             patch.object(word,'compact_figure_labels'), \
             patch.object(word,'plotly_figure_to_png_bytes',side_effect=render), \
             patch.object(word,'check_export_headroom'), \
             patch.object(word,'reclaim_export_memory',side_effect=reclaim):
            data = word.build_bg40_word_report(report,{},compact=True,include_appendices=False)
        doc = Document(BytesIO(data))
        self.assertEqual(len(doc.inline_shapes),70)
        self.assertEqual(len(report.figure_audit),70)
        self.assertTrue(all(row['status']=='EMBEDDED' for row in report.figure_audit))
        self.assertEqual(events,['build','render']*53 + ['reclaim','build','render','reclaim']*17 + ['reclaim'])

    def test_guard_reclaims_before_failing_and_retains_hard_limit(self):
        low={'container_headroom_mib':51.9,'container_used_mib':3020.1,'container_limit_mib':3072.}
        recovered={'container_headroom_mib':500.}
        with patch.object(runtime,'memory_snapshot',side_effect=[low,recovered]), \
             patch.object(runtime,'reclaim_export_memory',return_value=True) as reclaim:
            self.assertEqual(runtime.check_export_headroom(),recovered)
            reclaim.assert_called_once()
        with patch.object(runtime,'memory_snapshot',return_value=low), \
             patch.object(runtime,'reclaim_export_memory',return_value=False):
            with self.assertRaisesRegex(runtime.ReportResourceError,'51.9 MiB'):
                runtime.check_export_headroom()

    def test_no_reclaim_with_ample_or_unknown_headroom(self):
        with patch.object(runtime,'reclaim_export_memory') as reclaim:
            for snapshot in ({'container_headroom_mib':782.9},{}):
                with patch.object(runtime,'memory_snapshot',return_value=snapshot):
                    self.assertEqual(runtime.check_export_headroom(),snapshot)
            reclaim.assert_not_called()


if __name__=='__main__':
    main()
