import io
import json
import logging
from copy import copy
from dataclasses import dataclass
from datetime import datetime
from tempfile import TemporaryFile
from typing import IO, Any, Callable, Iterable, Optional, Sequence

import jsonpickle
from defusedcsv import csv
from django.db.models import CharField, Value
from django.db.models.functions import Cast, Concat
from django.http import FileResponse
from django.utils import timezone
from openpyxl import Workbook
from openpyxl.cell import WriteOnlyCell
from openpyxl.cell.cell import ILLEGAL_CHARACTERS_RE
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.styles.cell_style import StyleArray
from openpyxl.utils import get_column_letter
from openpyxl.worksheet._write_only import WriteOnlyWorksheet
from rest_framework.exceptions import ValidationError

logger = logging.getLogger("secobserve.commons")

# Without a name, LibreOffice falls back to a serif font
_HEADER_FONT = Font(name="Calibri", size=11, bold=True)
_HEADER_FILL = PatternFill("solid", fgColor="D9D9D9")
_ALIGN_TOP = Alignment(vertical="top")
_ALIGN_TOP_WRAP = Alignment(vertical="top", wrap_text=True)


def _header_cell(worksheet: WriteOnlyWorksheet, value: str) -> WriteOnlyCell:
    cell = WriteOnlyCell(worksheet, value=value)
    cell.font = _HEADER_FONT
    cell.fill = _HEADER_FILL
    cell.alignment = _ALIGN_TOP_WRAP
    return cell


def _alignment_styles(worksheet: WriteOnlyWorksheet) -> list[StyleArray]:
    styles = []
    for alignment in (_ALIGN_TOP, _ALIGN_TOP_WRAP):
        cell = WriteOnlyCell(worksheet)
        cell.alignment = alignment
        styles.append(cell._style)  # pylint: disable=protected-access
    return styles


def _data_cell(worksheet: WriteOnlyWorksheet, value: Any, styles: list[StyleArray]) -> Optional[WriteOnlyCell]:
    if value is None:
        return None
    cell = WriteOnlyCell(worksheet)
    # Copying a prepared style is much faster than setting the alignment for each cell.
    # Only text with whitespace wraps, so URLs, PURLs and digests don't break into several lines.
    wrap = isinstance(value, str) and any(c.isspace() for c in value)
    cell._style = copy(styles[wrap])  # pylint: disable=protected-access
    # After the style, because a date value sets the number format of the style
    cell.value = value
    return cell


def _escape_formula(value: Any) -> Any:
    if not value or not isinstance(value, str):
        return value

    # Removing illegal XML characters: Excel cannot handle certain control
    # characters (such as ASCII 0-31)
    cleaned = ILLEGAL_CHARACTERS_RE.sub("", value)

    # Neutralize spreadsheet formula injection in string cells, matching what
    # defusedcsv does for CSV: prefix a leading formula trigger with a quote.
    if cleaned[0] in ("=", "+", "-", "@", "\t", "\r"):
        cleaned = "'" + cleaned

    return cleaned


def _to_local_time(value: Any) -> Any:
    if isinstance(value, datetime) and timezone.is_aware(value):
        return timezone.localtime(value)
    return value


@dataclass(frozen=True)
class ExportColumn:
    header: str
    field: str
    width: int = 20


def select_columns(columns: Sequence[ExportColumn], fields: Optional[list[str]]) -> list[ExportColumn]:
    if not fields:
        return list(columns)
    columns_by_field = {column.field: column for column in columns}
    unknown = [field for field in fields if field not in columns_by_field]
    if unknown:
        raise ValidationError(f"Unknown columns: {', '.join(unknown)}")
    return [columns_by_field[field] for field in fields]


def frontend_url(base_url_frontend: str, route: str, id_field: str) -> Concat:
    return Concat(
        Value(f"{base_url_frontend}#/{route}/"),
        Cast(id_field, output_field=CharField()),
        Value("/show"),
        output_field=CharField(),
    )


def export_excel_columns(rows: Iterable[Sequence[Any]], title: str, columns: Sequence[ExportColumn]) -> Workbook:
    # A write-only workbook streams the rows to a temporary file instead of keeping every cell in memory.
    workbook = Workbook(write_only=True)
    workbook.iso_dates = True
    worksheet = workbook.create_sheet(title)
    styles = _alignment_styles(worksheet)
    worksheet.freeze_panes = "A2"

    header = []
    for col_num, column in enumerate(columns, start=1):
        worksheet.column_dimensions[get_column_letter(col_num)].width = column.width
        header.append(_header_cell(worksheet, column.header))
    worksheet.append(header)

    row_count = 0
    for row in rows:
        worksheet.append([_data_cell(worksheet, _excel_value(value), styles) for value in row])
        row_count += 1
    worksheet.auto_filter.ref = f"A1:{get_column_letter(len(columns))}{row_count + 1}"

    return workbook


def _excel_value(value: Any) -> Any:
    if isinstance(value, datetime):
        return _to_local_time(value).replace(tzinfo=None)
    if isinstance(value, (dict, list)):
        value = json.dumps(value, ensure_ascii=False, sort_keys=True)
    return _escape_formula(value)


def export_csv_columns(file: IO[str], rows: Iterable[Sequence[Any]], columns: Sequence[ExportColumn]) -> None:
    writer = csv.writer(file)  # nosemgrep
    # defusedcsv is actually used but not detected by Semgrep

    writer.writerow([column.header for column in columns])
    for row in rows:
        writer.writerow([_csv_value(value) for value in row])


def _csv_value(value: Any) -> Any:
    value = _to_local_time(value)
    if isinstance(value, (dict, list)):
        return json.dumps(value, ensure_ascii=False, sort_keys=True)
    if isinstance(value, str):
        return value.replace("\n", " NEWLINE ").replace("\r", "")
    return value


def csv_response(rows: Iterable[Sequence[Any]], columns: Sequence[ExportColumn], filename: str) -> FileResponse:
    return _csv_file_response(lambda file: export_csv_columns(file, rows, columns), filename)


def _csv_file_response(write: Callable[[IO[str]], None], filename: str) -> FileResponse:
    # Writing to a temporary file instead of an HttpResponse keeps large exports out of memory.
    # The file must be binary, FileResponse stops reading at b"".
    file = TemporaryFile()  # pylint: disable=consider-using-with
    text = io.TextIOWrapper(file, encoding="utf-8", newline="")
    write(text)
    text.flush()
    text.detach()
    file.seek(0)
    return FileResponse(file, as_attachment=True, filename=filename, content_type="text/csv")


def excel_response(workbook: Workbook, filename: str) -> FileResponse:
    # FileResponse closes the file once it has been sent, which deletes it.
    file = TemporaryFile()  # pylint: disable=consider-using-with
    workbook.save(file)
    file.seek(0)
    return FileResponse(
        file,
        as_attachment=True,
        filename=filename,
        content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )


def export_excel(objects: Iterable[Any], title: str, excludes: list[str], foreign_keys: list[str]) -> Workbook:
    # A write-only workbook streams the rows to a temporary file instead of keeping every cell in memory.
    workbook = Workbook(write_only=True)
    workbook.iso_dates = True
    worksheet = workbook.create_sheet(title)
    styles = _alignment_styles(worksheet)

    first_row = True

    for current_object in objects:
        keys = [
            key
            for key in dir(current_object)
            if key not in excludes and not callable(getattr(current_object, key)) and not key.startswith("_")
        ]
        if first_row:
            worksheet.append([_header_cell(worksheet, key.replace("_", " ").capitalize()) for key in keys])
            first_row = False

        row: list[Any] = []
        for key in keys:
            value = current_object.__dict__.get(key)
            if key in foreign_keys and getattr(current_object, key):
                value = str(getattr(current_object, key))
            if value and isinstance(value, datetime):
                value = _to_local_time(value).replace(tzinfo=None)
            if value and isinstance(value, (dict, list)):
                value = str(value)
            value = _escape_formula(value)
            try:
                row.append(_data_cell(worksheet, value, styles))
            except Exception as e:
                logger.warning("Cannot set cell with type %s", type(value))
                logger.warning(str(e))
                row.append(None)
        worksheet.append(row)

    return workbook


def export_csv(objects: Iterable[Any], excludes: list[str], foreign_keys: list[str], filename: str) -> FileResponse:
    return _csv_file_response(lambda file: _write_csv(file, objects, excludes, foreign_keys), filename)


def _write_csv(file: IO[str], objects: Iterable[Any], excludes: list[str], foreign_keys: list[str]) -> None:
    writer = csv.writer(file)  # nosemgrep
    # defusedcsv is actually used but not detected by Semgrep

    first_row = True

    for current_object in objects:
        fields: list[Any] = []
        if first_row:
            fields.clear()
            for key in dir(current_object):
                if key not in excludes and not callable(getattr(current_object, key)) and not key.startswith("_"):
                    value = key.replace("_", " ").capitalize()
                    fields.append(value)

            writer.writerow(fields)

            first_row = False
        if not first_row:
            fields.clear()
            for key in dir(current_object):
                if key not in excludes and not callable(getattr(current_object, key)) and not key.startswith("_"):
                    value = current_object.__dict__.get(key)
                    if key in foreign_keys and getattr(current_object, key):
                        value = str(getattr(current_object, key))
                    if value and isinstance(value, str):
                        value = value.replace("\n", " NEWLINE ").replace("\r", "")
                    fields.append(_to_local_time(value))

            writer.writerow(fields)


def object_to_json(object_to_encode: Any) -> str:
    jsonpickle.set_encoder_options("json", ensure_ascii=False)
    json_string = jsonpickle.encode(object_to_encode, unpicklable=False)

    json_dict = json.loads(json_string)
    json_dict = _remove_empty_elements(json_dict)

    return json.dumps(json_dict, indent=4, sort_keys=True, ensure_ascii=False)


def _remove_empty_elements(d: dict | list) -> dict | list:
    """recursively remove empty lists, empty dicts, or None elements from a dictionary"""

    def empty(x: Optional[(dict | list)]) -> bool:
        return x is None or x == {} or x == []

    if not isinstance(d, (dict | list)):
        return d
    if isinstance(d, list):
        return [v for v in (_remove_empty_elements(v) for v in d) if not empty(v)]

    return {k: v for k, v in ((k, _remove_empty_elements(v)) for k, v in d.items()) if not empty(v)}
