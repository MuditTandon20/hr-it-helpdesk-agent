"""MCP server: the only component that talks to Postgres.

Who is asking comes from a header set by the backend after sign-in, never from a
tool argument, so the model cannot be talked into impersonating someone else.
Every tool checks access here, in code, before it returns a row.
"""

import hmac
import os
from typing import Annotated, Literal

import psycopg
import uvicorn
from mcp.server.fastmcp import Context, FastMCP
from psycopg.rows import dict_row
from pydantic import Field
from starlette.requests import Request
from starlette.responses import JSONResponse

DATABASE_URL = os.environ["MCP_DATABASE_URL"]
AUTH_TOKEN = os.environ["MCP_AUTH_TOKEN"]

EmployeeId = Annotated[str, Field(pattern=r"^E\d{3}$", description="Employee ID, e.g. E102")]

mcp = FastMCP("hr-it-records", host="0.0.0.0", port=8001, stateless_http=True, json_response=True)


async def query(sql: str, *params) -> list[dict]:
    async with await psycopg.AsyncConnection.connect(DATABASE_URL, row_factory=dict_row) as conn:
        cur = await conn.execute(sql, params)
        return await cur.fetchall()


def requester_id(ctx: Context) -> str:
    return ctx.request_context.request.headers["x-employee-id"]


async def access_error(requester: str, target: str, *, it_allowed: bool = False) -> dict | None:
    """Self, direct manager and HR may read a record. IT may also read assets and tickets."""
    rows = await query(
        """SELECT me.access_role, them.employee_id AS target_id, them.manager_id
           FROM employees me LEFT JOIN employees them ON them.employee_id = %s
           WHERE me.employee_id = %s""",
        target, requester,
    )
    if not rows:
        return {"error": "unknown_requester"}
    row = rows[0]
    allowed = (
        requester == target
        or row["access_role"] == "hr"
        or (it_allowed and row["access_role"] == "it")
        or row["manager_id"] == requester
    )
    # Same answer whether or not the ID exists, so employees cannot probe for valid IDs.
    if not allowed:
        return {"error": "access_denied", "detail": f"{requester} may not view records for {target}."}
    if row["target_id"] is None:
        return {"error": "not_found", "detail": f"No employee {target}."}
    return None


@mcp.tool()
async def get_leave_balance(employee_id: EmployeeId, ctx: Context) -> dict:
    """Leave days entitled, used and remaining this year, by type and in total."""
    if err := await access_error(requester_id(ctx), employee_id):
        return err
    rows = await query(
        """SELECT leave_type, entitled::float, used::float, (entitled - used)::float AS remaining
           FROM leave_balances WHERE employee_id = %s ORDER BY leave_type""",
        employee_id,
    )
    return {
        "employee_id": employee_id,
        "balances": rows,
        "total_remaining": sum(r["remaining"] for r in rows),
    }


@mcp.tool()
async def get_leave_requests(employee_id: EmployeeId, ctx: Context) -> dict:
    """Leave requests for an employee with dates and approval status."""
    if err := await access_error(requester_id(ctx), employee_id):
        return err
    rows = await query(
        """SELECT leave_type, starts_on::text, ends_on::text, status
           FROM leave_requests WHERE employee_id = %s ORDER BY starts_on""",
        employee_id,
    )
    return {"employee_id": employee_id, "requests": rows}


@mcp.tool()
async def get_employee_profile(employee_id: EmployeeId, ctx: Context) -> dict:
    """Job title, department, location, joining date, manager and contact/payroll details on file."""
    if err := await access_error(requester_id(ctx), employee_id):
        return err
    rows = await query(
        """SELECT e.employee_id, e.full_name, e.job_title, e.department, e.location,
                  e.joined_on::text, m.full_name AS manager, e.work_email, e.phone, e.pan, e.bank_account
           FROM employees e LEFT JOIN employees m ON m.employee_id = e.manager_id
           WHERE e.employee_id = %s""",
        employee_id,
    )
    return rows[0]


@mcp.tool()
async def get_assets(employee_id: EmployeeId, ctx: Context) -> dict:
    """Laptops, monitors and other equipment assigned to an employee."""
    if err := await access_error(requester_id(ctx), employee_id, it_allowed=True):
        return err
    rows = await query(
        """SELECT asset_tag, kind, model, assigned_on::text
           FROM assets WHERE employee_id = %s ORDER BY assigned_on""",
        employee_id,
    )
    return {"employee_id": employee_id, "assets": rows}


@mcp.tool()
async def get_tickets(employee_id: EmployeeId, ctx: Context) -> dict:
    """Helpdesk tickets raised by an employee, newest first."""
    if err := await access_error(requester_id(ctx), employee_id, it_allowed=True):
        return err
    rows = await query(
        """SELECT ticket_id, category, priority, summary, status, created_at::date::text AS created_on
           FROM tickets WHERE requester_id = %s ORDER BY ticket_id DESC LIMIT 10""",
        employee_id,
    )
    return {"employee_id": employee_id, "tickets": rows}


@mcp.tool()
async def create_ticket(
    category: Literal["IT", "HR"],
    summary: Annotated[str, Field(min_length=5, max_length=300)],
    priority: Literal["low", "medium", "high"],
    ctx: Context,
) -> dict:
    """Open a helpdesk ticket for the signed-in employee. Only call this when they ask for one."""
    rows = await query(
        """INSERT INTO tickets (requester_id, category, priority, summary)
           VALUES (%s, %s, %s, %s) RETURNING ticket_id, category, priority, summary, status""",
        requester_id(ctx), category, priority, summary,
    )
    return rows[0]


@mcp.custom_route("/health", methods=["GET"])
async def health(_: Request) -> JSONResponse:
    await query("SELECT 1 AS ok")
    return JSONResponse({"status": "ok"})


class RequireBackend:
    """Reject anything that is not our backend acting for a signed-in employee."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] == "http" and scope["path"] != "/health":
            request = Request(scope)
            supplied = request.headers.get("authorization", "")
            if (
                not hmac.compare_digest(supplied.encode(), f"Bearer {AUTH_TOKEN}".encode())
                or not request.headers.get("x-employee-id")
            ):
                return await JSONResponse({"error": "unauthorized"}, status_code=401)(scope, receive, send)
        await self.app(scope, receive, send)


if __name__ == "__main__":
    uvicorn.run(RequireBackend(mcp.streamable_http_app()), host="0.0.0.0", port=8001, log_level="warning")
