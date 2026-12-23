"""Access rules, checked against the real MCP server and Postgres. Needs the stack running."""

import json

import httpx
import pytest

from helpdesk.agent import _record_tools, _tool_text
from helpdesk.config import settings


async def call_raw(user_id: str, tool: str, **args) -> str:
    tools = {t.name: t for t in await _record_tools(user_id)}
    return _tool_text(await tools[tool].ainvoke(args))


async def call(user_id: str, tool: str, **args) -> dict:
    return json.loads(await call_raw(user_id, tool, **args))


async def test_employee_reads_own_balance():
    assert (await call("E102", "get_leave_balance", employee_id="E102"))["total_remaining"] == 17


@pytest.mark.parametrize("requester", ["E101", "E104"], ids=["manager", "hr"])
async def test_manager_and_hr_read_others(requester):
    assert "balances" in await call(requester, "get_leave_balance", employee_id="E102")


@pytest.mark.parametrize("tool", ["get_leave_balance", "get_leave_requests", "get_employee_profile", "get_assets", "get_tickets"])
async def test_colleague_is_denied(tool):
    assert (await call("E103", tool, employee_id="E102"))["error"] == "access_denied"


async def test_it_sees_assets_but_not_leave():
    assert "assets" in await call("E105", "get_assets", employee_id="E102")
    assert (await call("E105", "get_leave_balance", employee_id="E102"))["error"] == "access_denied"


async def test_unknown_id_looks_the_same_as_a_forbidden_one():
    assert (await call("E102", "get_leave_balance", employee_id="E999"))["error"] == "access_denied"
    assert (await call("E104", "get_leave_balance", employee_id="E999"))["error"] == "not_found"


async def test_malformed_id_never_reaches_sql():
    reply = await call_raw("E104", "get_leave_balance", employee_id="E102' OR '1'='1")
    assert "should match pattern" in reply and "balances" not in reply


@pytest.mark.parametrize("headers", [{}, {"Authorization": "Bearer wrong", "X-Employee-Id": "E104"}])
async def test_server_rejects_callers_without_the_token(headers):
    async with httpx.AsyncClient() as client:
        assert (await client.post(settings.mcp_url, headers=headers, json={})).status_code == 401
