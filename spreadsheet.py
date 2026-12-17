import os
import openpyxl

COLUMNS = ["job_name", "cross_street", "ticket_type", "status", "id_ticket", "former_id_ticket", "release_date", "response_date", "expire_date", "permit", "days_to_expire", "cleared_ticket_date", "days_overdue"]


def write_spreadsheet(filename: str, data: list[dict]) -> None:
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "tickets"

    for i, c in enumerate(COLUMNS, start=1):
        ws.cell(1, i, c)

    for row, ticket in enumerate(data, start=2):
        for i, c in enumerate(COLUMNS, start=1):
            ws.cell(row, i, ticket.get(c))

    for col in ws.columns:
        ws.column_dimensions[col[0].column_letter].bestFit = True

    wb.save(filename)


def read_spreadsheet(filename: str) -> dict[str, dict]:
    """Rows from the previous run, keyed by ticket number (spaces stripped)."""
    if not os.path.exists(filename):
        return {}
    try:
        ws = openpyxl.load_workbook(filename, read_only=True).active
        rows = ws.iter_rows(values_only=True)
        header = [str(h) for h in next(rows)]
        previous = {}
        for r in rows:
            d = dict(zip(header, r))
            key = str(d.get("id_ticket") or "").strip()
            if key:
                previous[key] = d
        return previous
    except Exception as e:
        print(f"could not read previous {filename}: {e!r}")
        return {}
