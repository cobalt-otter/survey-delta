"""Regenerate the definition template and synthetic comparison inputs."""

from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter


EXAMPLES = Path(__file__).resolve().parents[1] / "examples"

ZH_QUESTIONS = (
    ("Q7", "single_choice", "我愿意继续使用这个服务。"),
    ("Q8", "single_choice", "你多久使用一次这个服务？"),
    ("Q9", "text", "还有哪些功能可以改进？"),
)
ZH_AGREEMENT = (
    ("Q7", "1", "不同意"),
    ("Q7", "2", "有些同意"),
    ("Q7", "3", "非常同意"),
)
ZH_FREQUENCY = (
    ("Q8", "01", "每周"),
    ("Q8", "1", "每天"),
)
EN_QUESTIONS = (
    ("Q7", "single_choice", "I would use this service again."),
    ("Q8", "single_choice", "How often do you use this service?"),
    ("Q9", "text", "What could we improve?"),
)
EN_OPTIONS = (
    ("Q7", "1", "Disagree"),
    ("Q7", "2", "Somewhat agree"),
    ("Q7", "3", "Strongly agree"),
    ("Q8", "01", "Weekly"),
    ("Q8", "1", "Daily"),
)


def write_sheet(sheet, headers, rows, widths):
    sheet.append(headers)
    for row in rows:
        sheet.append(row)

    sheet.freeze_panes = "A2"
    sheet.sheet_view.showGridLines = False
    sheet.sheet_format.defaultRowHeight = 14
    for index, width in enumerate(widths, start=1):
        column = sheet.column_dimensions[get_column_letter(index)]
        column.width = width
        column.number_format = "@"

    font = Font(name="Helvetica Neue", size=10, color="233B50")
    header_font = Font(name="Helvetica Neue", size=10, color="233B50", bold=True)
    header_fill = PatternFill("solid", fgColor="E9EFF4")
    header_rule = Border(bottom=Side(style="thin", color="B4C6D3"))
    for header in sheet[1]:
        header.font = header_font
        header.fill = header_fill
        header.border = header_rule
        header.alignment = Alignment(vertical="center")

    # Style the first editable row even in the blank template.
    for row in sheet.iter_rows(min_row=2, max_row=max(2, sheet.max_row), max_col=3):
        for cell in row:
            cell.number_format = "@"
            cell.font = font
            cell.alignment = Alignment(vertical="center")


def write_workbook(name, questions=(), options=()):
    path = EXAMPLES / name
    path.parent.mkdir(parents=True, exist_ok=True)

    workbook = Workbook()
    workbook.properties.creator = "SurveyDelta contributors"

    questions_sheet = workbook.active
    questions_sheet.title = "Questions"
    write_sheet(
        questions_sheet,
        ("question_id", "type", "wording"),
        questions,
        (16, 22, 58),
    )
    write_sheet(
        workbook.create_sheet("Options"),
        ("question_id", "code", "label"),
        options,
        (16, 14, 40),
    )

    try:
        workbook.save(path)
    finally:
        workbook.close()


def main():
    zh_options = ZH_AGREEMENT + ZH_FREQUENCY
    write_workbook("template.xlsx")
    write_workbook("example-zh.xlsx", ZH_QUESTIONS, zh_options)
    write_workbook("example-en.xlsx", EN_QUESTIONS, EN_OPTIONS)
    write_workbook("acceptance/unchanged.xlsx", ZH_QUESTIONS, zh_options)
    write_workbook(
        "acceptance/option-reordered.xlsx",
        ZH_QUESTIONS,
        ZH_AGREEMENT[2:] + ZH_AGREEMENT[:2] + ZH_FREQUENCY,
    )
    write_workbook(
        "acceptance/q7-code-meaning-changed.xlsx",
        ZH_QUESTIONS,
        (("Q7", "1", "同意"),) + zh_options[1:],
    )
    write_workbook(
        "acceptance/duplicate-code.xlsx",
        ZH_QUESTIONS,
        ZH_AGREEMENT + (("Q7", "1", "重复的编码"),) + ZH_FREQUENCY,
    )
    write_workbook(
        "acceptance/leading-zero.xlsx",
        ZH_QUESTIONS,
        ZH_AGREEMENT + ZH_FREQUENCY[::-1],
    )


if __name__ == "__main__":
    main()
