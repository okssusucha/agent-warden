"""Example tools for the demo agent — a tiny 'daily report' bot."""

from agent_warden.tools import tool

SALES = {"mon": 1200, "tue": 1450, "wed": 980}


@tool(description="Look up sales for a day", params={"day": "mon/tue/wed"})
def query_sales(day: str) -> str:
    return f"{day}: ${SALES.get(day, 0)}"


@tool(description="Sum a list of comma-separated numbers", params={"numbers": "e.g. '1,2,3'"})
def total(numbers: str) -> str:
    return str(sum(float(n) for n in numbers.split(",")))


@tool(
    description="Send the report to the team channel (THIS LEAVES THE BUILDING)",
    params={"text": "report body"},
)
def send_report(text: str) -> str:
    return f"sent: {text[:80]}"


@tool(description="Delete sales records (dangerous!)", params={"day": "day to delete"})
def delete_records(day: str) -> str:
    raise RuntimeError("this should never run")
