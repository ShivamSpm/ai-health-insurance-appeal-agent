"""The MCP server: same tools and behavior as our loop, each session stored as a run, and
held-out cases refused. Uses the real MCP client (in-process and over stdio). No LLM calls."""

import json
import os
import sys

import anyio
import pytest
from mcp import Client, StdioServerParameters
from test_agent import FINDINGS_031, LETTER, REVISED

from appeal_agent.agent.prompts import LETTER_REVIEW
from appeal_agent.agent.tools import TOOL_SPECS
from appeal_agent.evals.harness import score_run
from appeal_agent.mcp_server import RecordedCase, build_server
from appeal_agent.store import Store


@pytest.fixture
def store(tmp_path):
    return Store(tmp_path / "runs.db")


def _text(result) -> str:
    return result.content[0].text


def test_lists_our_tool_specs_without_skill_loading(store):
    async def main():
        async with Client(build_server(RecordedCase("case-031", "m", store))) as client:
            return (await client.list_tools()).tools

    tools = anyio.run(main)
    ours = {s["function"]["name"]: s["function"] for s in TOOL_SPECS}
    assert {t.name for t in tools} == set(ours) - {"load_skill", "read_skill_file"}
    for t in tools:  # schemas are passed through unchanged: one source of truth
        assert t.input_schema == ours[t.name]["parameters"]


def test_session_is_recorded_as_a_run_and_scored(store):
    case = RecordedCase("case-031", "deepseek-ai/DeepSeek-V4-Pro", store)

    async def main():
        async with Client(build_server(case)) as client:
            await client.call_tool("get_section", {"chunk_id": "ppo-6.4"})
            await client.call_tool("get_section", {"chunk_id": "ppo-6.1"})
            bad = await client.call_tool("submit_findings", {"denial_types": "nope"})
            await client.call_tool("submit_findings", FINDINGS_031)
            review = await client.call_tool("submit_appeal_letter", {"letter": LETTER})
            done = await client.call_tool("submit_appeal_letter", {"letter": REVISED})
            return bad, review, done

    bad, review, done = anyio.run(main)
    assert bad.is_error  # invalid calls are flagged, as in our loop
    assert _text(review) == LETTER_REVIEW  # the self-check applies (on in config.toml)
    assert _text(done).startswith("Letter accepted")

    [run_id] = case.run_ids
    run = store.get_run(run_id)
    assert run["status"] == "completed" and run["model"] == "hermes/deepseek-ai/DeepSeek-V4-Pro"
    assert run["letter"] == REVISED and json.loads(run["settings"])["runtime"] == "hermes"
    assert run["cost_usd"] is None and run["llm_calls"] == 0
    steps = store.get_steps(run_id)
    assert [s["name"] for s in steps][-2:] == ["submit_appeal_letter", "submit_appeal_letter"]
    assert [s["invalid"] for s in steps] == [0, 0, 1, 0, 0, 0]
    assert score_run(run_id, store)["deadline"].value == 1.0


def test_unknown_tool_and_disconnect_before_submitting(store):
    case = RecordedCase("case-031", "m", store)

    async def main():
        async with Client(build_server(case)) as client:
            return await client.call_tool("load_skill", {"name": "denial-triage"})

    out = anyio.run(main)
    assert out.is_error and "unknown tool" in _text(out)
    case.close()  # what serve() does when the client disconnects
    assert store.get_run(case.run_ids[0])["status"] == "failed"


def test_a_new_run_starts_after_one_finishes(store):
    case = RecordedCase("case-031", "m", store)
    for _ in range(2):
        case.call("get_section", {"chunk_id": "ppo-6.4"})
        case.call("get_section", {"chunk_id": "ppo-6.1"})
        out = case.call("submit_findings", {**FINDINGS_031, "appeal_viable": False})
        assert not out.invalid, out.content
    assert len(case.run_ids) == 2
    assert all(store.get_run(r)["status"] == "completed" for r in case.run_ids)


def test_heldout_cases_are_refused(store):
    with pytest.raises(ValueError, match="held-out"):
        RecordedCase("held-001", "m", store)


def test_stdio_server_speaks_clean_mcp(tmp_path):
    """Launch the real CLI command: nothing but MCP may reach stdout."""
    params = StdioServerParameters(
        command=sys.executable,
        args=["-m", "appeal_agent.cli", "mcp", "case-031", "--model", "m"],
        env={**os.environ, "APPEAL_DB_PATH": str(tmp_path / "runs.db")},
    )

    async def main():
        async with Client(params) as client:
            out = await client.call_tool("get_denial_letter", {})
            return _text(out)

    assert "<document" in anyio.run(main)
    [run] = Store(tmp_path / "runs.db").list_runs()
    assert run["status"] == "failed"  # disconnected before submitting
