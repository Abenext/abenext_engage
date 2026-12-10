"""Bounded extraction of operator-provided fictional text documents."""
import io
import zipfile
import xml.etree.ElementTree as ET

MAX_FILE=2*1024*1024
MAX_TEXT=12000
W="{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"


def clean_text(text):
    text=text.replace("\r\n","\n").replace("\r","\n").strip()
    if not text or len(text)>MAX_TEXT or any(ord(c)<32 and c not in "\n\t" for c in text) or any(c in text for c in "<>"):
        raise ValueError("Document text is empty, too long or not accepted plain text; review or split source")
    return text


def extract(data,kind):
    if not isinstance(data,bytes) or not 0<len(data)<=MAX_FILE:
        raise ValueError("File must be 1 byte to 2 MiB")
    if kind==".txt":
        return clean_text(data.decode("utf-8-sig"))
    if kind==".docx":
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            entries=z.infolist()
            if len(entries)>256 or sum(i.file_size for i in entries)>8*MAX_FILE:
                raise ValueError("DOCX archive exceeds bounds")
            matches=[i for i in entries if i.filename=="word/document.xml"]
            if len(matches)!=1 or matches[0].file_size>MAX_FILE or matches[0].flag_bits&1:
                raise ValueError("Unsupported DOCX document")
            raw=z.read(matches[0])
        # Accept UTF-8 XML only, forbid DTD/entity declarations; no extraction to disk.
        text=raw.decode("utf-8-sig")
        if "\x00" in text or "<!DOCTYPE" in text.upper() or "<!ENTITY" in text.upper():
            raise ValueError("Unsafe document XML")
        root=ET.fromstring(text)
        if root.tag!=W+"document":
            raise ValueError("Unsupported DOCX")
        return clean_text("\n\n".join("".join(t.text or "" for t in p.iter(W+"t")) for p in root.iter(W+"p")))
    if kind==".xlsx":
        # Reject oversized archives before loading workbook metadata or cells.
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            entries=z.infolist()
            if len(entries)>256 or sum(i.file_size for i in entries)>8*MAX_FILE:
                raise ValueError("XLSX archive exceeds bounds")
            if len({i.filename for i in entries})!=len(entries) or any(i.flag_bits&1 for i in entries):
                raise ValueError("Invalid workbook archive")
        from openpyxl import load_workbook
        book=load_workbook(io.BytesIO(data),read_only=True,data_only=True,keep_links=False)
        try:
            if len(book.worksheets)>20:
                raise ValueError("Workbook sheet limit")
            lines=[]
            size=0
            for sheet in book.worksheets:
                if (sheet.max_row or 0)>2000 or (sheet.max_column or 0)>100:
                    raise ValueError("Workbook dimensions exceed bounds")
                lines.append("Sheet: "+sheet.title)
                size+=len(lines[-1])+1
                for row in sheet.iter_rows(max_row=min(sheet.max_row or 2000,2000),
                                           max_col=min(sheet.max_column or 100,100),values_only=True):
                    values=[str(cell) if cell is not None else "" for cell in row]
                    line=" | ".join(values).strip(" |")
                    if line:
                        size+=len(line)+1
                        if size>MAX_TEXT:raise ValueError("Extracted text too long; split workbook")
                        lines.append(line)
            return clean_text("\n".join(lines))
        finally:
            book.close()
    if kind==".pdf":
        from pypdf import PdfReader
        reader=PdfReader(io.BytesIO(data),strict=True)
        if reader.is_encrypted or not 1<=len(reader.pages)<=30:
            raise ValueError("Encrypted or oversized PDF")
        pages=[]
        for page in reader.pages:
            content=page.get_contents()
            if content is not None and len(content.get_data())>4*MAX_FILE:
                raise ValueError("PDF content stream exceeds bounds")
            text=page.extract_text() or ""
            if not text.strip():
                raise ValueError("Page has no extractable text; OCR is not supported")
            pages.append(text)
            if sum(map(len,pages))>MAX_TEXT:
                raise ValueError("Extracted text too long; split document")
        return clean_text("\n\n".join(pages))
    raise ValueError("Only TXT, PDF, DOCX and XLSX supported")
