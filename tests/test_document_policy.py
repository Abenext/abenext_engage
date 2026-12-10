import io
import unittest
import zipfile
from abenext_engage.document_policy import extract


class DocumentTests(unittest.TestCase):
    def docx(self,xml):
        stream=io.BytesIO()
        with zipfile.ZipFile(stream,"w") as z:
            z.writestr("word/document.xml",xml)
        return stream.getvalue()

    def test_txt_and_docx(self):
        self.assertEqual(extract("فرضی متن".encode(),".txt"),"فرضی متن")
        xml='<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body><w:p><w:r><w:t>Fictional text</w:t></w:r></w:p></w:body></w:document>'
        self.assertEqual(extract(self.docx(xml),".docx"),"Fictional text")

    def test_xlsx_cached_values(self):
        import importlib.util
        if importlib.util.find_spec("openpyxl") is None:
            self.skipTest("Workbook parser not installed in this interpreter")
        from openpyxl import Workbook
        stream=io.BytesIO()
        book=Workbook()
        book.active.title="Products"
        book.active.append(["Item","Price"])
        book.active.append(["Widget",42])
        book.save(stream)
        book.close()
        text=extract(stream.getvalue(),".xlsx")
        self.assertIn("Sheet: Products",text)
        self.assertIn("Widget | 42",text)

    def test_rejections(self):
        for data,kind in ((b"",".txt"),(b"<script>",".txt"),(b"x"*12001,".txt"),(b"abc",".exe"),
                           (self.docx('<!DOCTYPE x [<!ENTITY y "z">]><x/>'),".docx")):
            with self.assertRaises(ValueError):
                extract(data,kind)
