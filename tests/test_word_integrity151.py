"""Targeted Word XML checks on a real streamed OOXML package."""
import ast
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from zipfile import ZipFile
from docx import Document
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from lxml import etree
import importlib.util

ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('word_stream_under_test',ROOT/'concrete_pmm_pro/reporting/word_stream.py')
module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
StreamingWordBody=module.StreamingWordBody;validate_streamed_body=module.validate_streamed_body

def bookmark_function():
    # Load actual helper without importing unavailable heavy solver dependencies.
    source=ROOT/'concrete_pmm_pro/reporting/bg40_word.py'
    node=next(n for n in ast.parse(source.read_text()).body if isinstance(n,ast.FunctionDef) and n.name=='_bookmark')
    scope={'OxmlElement':OxmlElement,'qn':qn}
    exec(compile(ast.Module(body=[node],type_ignores=[]),str(source),'exec'),scope)
    return scope['_bookmark']

class WordIntegrity151(unittest.TestCase):
    def test_bookmark_after_paragraph_properties_and_real_word_zip(self):
        doc=Document()
        with StreamingWordBody(doc) as writer:
            h=doc.add_heading('Chapter 1',level=1)
            h.paragraph_format.keep_with_next=True
            bookmark_function()(h,1)
            self.assertEqual(h._p[0].tag,qn('w:pPr'))
            self.assertEqual(h._p[1].tag,qn('w:bookmarkStart'))
            doc.add_paragraph('Text')
            t=doc.add_table(rows=1,cols=2);t.cell(0,0).text='A';t.cell(0,1).text='B'
            out=writer.save()
        with ZipFile(BytesIO(out)) as z:
            self.assertIsNone(z.testzip())
            root=etree.fromstring(z.read('word/document.xml'))
            ns={'w':'http://schemas.openxmlformats.org/wordprocessingml/2006/main'}
            self.assertEqual(len(root.xpath('//w:p[w:bookmarkStart and *[1][self::w:pPr]]',namespaces=ns)),1)
        self.assertEqual(Document(BytesIO(out)).paragraphs[0].text,'Chapter 1')
    def test_reject_previous_bookmark_order_and_unpaired_bookmark(self):
        with TemporaryDirectory() as tmp:
            path=Path(tmp)/'document.xml'
            for body,reason in [
                ('<w:p><w:bookmarkStart w:id="1" w:name="chapter"/><w:pPr/><w:bookmarkEnd w:id="1"/></w:p><w:sectPr/>','must precede'),
                ('<w:p><w:bookmarkStart w:id="2" w:name="chapter"/></w:p><w:sectPr/>','unpaired'),
                ('<w:sectPr/><w:p/>','after final section')
            ]:
                path.write_text('<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body>'+body+'</w:body></w:document>')
                with self.assertRaisesRegex(ValueError,reason): validate_streamed_body(path)
    def test_streamed_table_rows_and_images_have_valid_structure(self):
        from PIL import Image
        doc=Document()
        with StreamingWordBody(doc) as stream:
            for i in range(3):
                png=BytesIO();Image.new('RGB',(40,20),'white').save(png,format='PNG');png.seek(0)
                picture=doc.add_picture(png);picture._inline.docPr.id=stream.next_drawing_id()
                stream.flush()
            t=doc.add_table(rows=1,cols=1);t.cell(0,0).text='Header'
            from copy import deepcopy
            row=t.add_row();row.cells[0].text='Value'
            proto=deepcopy(row._tr);t._tbl.remove(row._tr)
            stream.write_table(t,(deepcopy(proto) for _ in range(20)))
            out=stream.save()
        actual=Document(BytesIO(out));self.assertEqual(len(actual.inline_shapes),3);self.assertEqual(len(actual.tables[0].rows),21)

if __name__=='__main__': unittest.main()
