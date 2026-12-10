import csv
import json
from io import TextIOWrapper
from itertools import chain

from openpyxl import Workbook
from openpyxl.cell import WriteOnlyCell
from openpyxl.cell.cell import ILLEGAL_CHARACTERS_RE

from .rows import COLUMNS


def write_csv(output, rows):
    with TextIOWrapper(output, encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream, quoting=csv.QUOTE_ALL)
        writer.writerow(COLUMNS)
        writer.writerows(rows)


def write_json(output, rows):
    output.write(b"[")
    for index, values in enumerate(rows):
        if index:
            output.write(b",")
        output.write(
            json.dumps(dict(zip(COLUMNS, values)), ensure_ascii=False).encode("utf-8")
        )
    output.write(b"]")


def write_xlsx(output, rows):
    workbook = Workbook(write_only=True)
    sheet = workbook.create_sheet()
    for values in chain((COLUMNS,), rows):
        cells = []
        for value in values:
            if isinstance(value, str):
                cell = WriteOnlyCell(sheet, value=ILLEGAL_CHARACTERS_RE.sub("", value))
                cell.data_type = "s"
                cells.append(cell)
            else:
                cells.append(value)
        sheet.append(cells)
    workbook.save(output)


WRITERS = {"csv": write_csv, "json": write_json, "xlsx": write_xlsx}
