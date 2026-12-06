"""Editable Excel format for the question and situation banks."""
import base64
import binascii
import io
import json
import zipfile

from openpyxl import Workbook, load_workbook

SHEETS = {
    "V1 chính":("main","1",("Câu hỏi","A","B","C","D","Đáp án")),
    "V1 dự phòng":("reserve","1",("Câu hỏi","A","B","C","D","Đáp án")),
    "V3 chính":("main","3",("Tình huống","Hướng dẫn chấm")),
    "V3 dự phòng":("reserve","3",("Tình huống","Hướng dẫn chấm")),
}


def export_template(bank):
    book = Workbook()
    book.remove(book.active)
    for name,(kind,round_number,headers) in SHEETS.items():
        sheet = book.create_sheet(name)
        sheet.append(headers)
        sheet.freeze_panes = "A2"
        sheet.column_dimensions["A"].width = 70
        deck = bank if kind=="main" else bank["reserve"]
        for item in deck[round_number]:
            row = [item["text"]]
            row.extend([*item["options"],item["correct"]] if round_number=="1" else [item["guide"]])
            sheet.append(row)
            for cell in sheet[sheet.max_row]:
                cell.data_type = "s"
    destination = io.BytesIO()
    book.save(destination)
    return destination.getvalue()


def import_editable(filename, content):
    if not isinstance(filename,str) or not isinstance(content,str) or len(content)>700_000:
        raise ValueError("Tệp không hợp lệ hoặc quá lớn")
    try:
        raw = base64.b64decode(content,validate=True)
        if filename.lower().endswith(".json"):
            content = json.loads(raw.decode("utf-8-sig"))
            if not isinstance(content,dict) or set(content)!={"main","reserve"}:
                raise ValueError("JSON phải có main và reserve")
            return content
        if not filename.lower().endswith(".xlsx"):
            raise ValueError("Chỉ hỗ trợ XLSX hoặc JSON")
        with zipfile.ZipFile(io.BytesIO(raw)) as archive:
            members = archive.infolist()
            if len(members)>60 or sum(member.file_size for member in members)>3_000_000:
                raise ValueError("Tệp Excel có quá nhiều dữ liệu")
        book = load_workbook(io.BytesIO(raw),read_only=True,keep_links=False)
        try:
            editable = {"main":{},"reserve":{}}
            for name,(kind,round_number,headers) in SHEETS.items():
                sheet = book[name]
                if sheet.max_row>50 or sheet.max_column!=len(headers):
                    raise ValueError(f"Sai số hàng hoặc số cột ở {name}")
                cells = sheet.iter_rows()
                if tuple(cell.value for cell in next(cells))!=headers:
                    raise ValueError(f"Sai tiêu đề cột ở {name}")
                entries = []
                for cells_in_row in cells:
                    if any(cell.data_type=="f" for cell in cells_in_row):
                        raise ValueError(f"Không nhập công thức tại {name}")
                    row = [cell.value for cell in cells_in_row]
                    if all(value is None for value in row):
                        continue
                    if any(not isinstance(value,str) or not value.strip() for value in row):
                        raise ValueError(f"Thiếu nội dung tại {name}")
                    item = dict(text=row[0].strip())
                    if round_number=="1":
                        item.update(options=[option.strip() for option in row[1:5]],correct=row[5].strip())
                    else:
                        item["guide"] = row[1].strip()
                    entries.append(item)
                editable[kind][round_number] = entries
            return editable
        finally:
            book.close()
    except (KeyError, binascii.Error, zipfile.BadZipFile, UnicodeError) as error:
        raise ValueError("Tệp sai định dạng hoặc thiếu bảng bắt buộc") from error
