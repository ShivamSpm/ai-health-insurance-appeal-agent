"""An MCP server exposing the agent's case tools, so another agent runtime (Hermes Agent)
can run the same skills against the same tools.

One server process serves one case. The tool schemas come from TOOL_SPECS and every call
goes through CaseSession, so validation, citation checks and the self-check behave exactly
as in our own loop. Skill loading is left out: the other runtime loads skills its own way.

Each session is stored as a run (model "hermes/<model>") with one step per tool call, so it
shows up in the trace view and can be scored with `appeal-agent score-run`. The LLM calls
happen inside the other runtime, so tokens, cost and loaded skills are not recorded.
"""

import json
import time

import anyio
import mcp.types as types
from mcp.server.lowlevel import Server
from mcp.server.stdio import stdio_server

from appeal_agent.agent.loop import git_sha, new_run_id
from appeal_agent.agent.skills import load_skills
from appeal_agent.agent.tools import TOOL_SPECS, CaseSession, ToolResult
from appeal_agent.cases import is_heldout, load_case
from appeal_agent.config import settings
from appeal_agent.store import Store

RUNTIME = "hermes"
SKILL_TOOLS = {"load_skill", "read_skill_file"}
MCP_SPECS = [s["function"] for s in TOOL_SPECS if s["function"]["name"] not in SKILL_TOOLS]
MCP_TOOL_NAMES = {s["name"] for s in MCP_SPECS}


class RecordedCase:
    """CaseSession plus run recording. A run starts on the first tool call and finishes
    when the session is done (findings not viable, or a letter accepted); a later call
    starts a new run, so one server can serve several attempts."""

    def __init__(self, case_id: str, model_label: str, store: Store):
        if is_heldout(case_id):
            raise ValueError("held-out cases can't be served: their results stay aggregate-only")
        self.case_id = case_id
        self.model = f"{RUNTIME}/{model_label}"
        self.store = store
        self.cfg = settings()["agent"]
        self.inputs = load_case(case_id)  # fail at startup on an unknown case
        self.session: CaseSession | None = None
        self.run_id: str | None = None
        self.step = 0
        self.run_ids: list[str] = []

    def _start(self) -> None:
        skills = load_skills()
        self.session = CaseSession(
            self.inputs, skills, self.cfg["search_top_k"], self.cfg.get("self_check", False)
        )
        self.run_id, self.step = new_run_id(self.case_id), 0
        self.run_ids.append(self.run_id)
        self.store.start_run(
            self.run_id,
            self.case_id,
            self.model,
            prompt_hash=None,  # the other runtime owns the prompts
            git_sha=git_sha(),
            skill_hashes={name: s.content_hash() for name, s in skills.items()},
            settings={**self.cfg, "runtime": RUNTIME},
        )

    def _finish(self, status: str, error: str | None = None) -> None:
        s = self.session
        self.store.finish_run(
            self.run_id,
            status=status,
            error=error,
            llm_calls=0,
            cost_usd=None,
            retrieved=json.dumps(sorted(s.retrieved)),
            findings=s.findings.model_dump_json() if s.findings else None,
            letter=s.letter,
        )
        self.session = self.run_id = None

    def call(self, name: str, args: dict) -> ToolResult:
        if self.session is None:
            self._start()
        t0 = time.perf_counter()
        if name in MCP_TOOL_NAMES:
            out = self.session.call(name, args)
        else:
            out = ToolResult(f"Error: unknown tool {name!r}.", invalid=True)
        self.step += 1
        self.store.add_step(
            self.run_id,
            self.step,
            "tool",
            name=name,
            input=json.dumps(args),
            output=out.content,
            invalid=int(out.invalid),
            latency_ms=int((time.perf_counter() - t0) * 1000),
        )
        if self.session.done:
            self._finish("completed")
        return out

    def close(self) -> None:
        """Mark an unfinished run as failed when the client disconnects."""
        if self.session is not None:
            self._finish("failed", "the client disconnected before submitting its work")


def build_server(case: RecordedCase) -> Server:
    tools = [
        types.Tool(name=s["name"], description=s["description"], input_schema=s["parameters"])
        for s in MCP_SPECS
    ]

    async def list_tools(ctx, params) -> types.ListToolsResult:
        return types.ListToolsResult(tools=tools)

    async def call_tool(ctx, params: types.CallToolRequestParams) -> types.CallToolResult:
        out = case.call(params.name, dict(params.arguments or {}))
        return types.CallToolResult(
            content=[types.TextContent(type="text", text=out.content)], is_error=out.invalid
        )

    return Server(
        "appeal-agent",
        instructions=(
            f"Tools for health insurance appeal case {case.case_id}. Read the denial letter "
            "and member note, search the plan, then call submit_findings, and "
            "submit_appeal_letter if the appeal is viable."
        ),
        on_list_tools=list_tools,
        on_call_tool=call_tool,
    )


def serve(case_id: str, model_label: str, store: Store | None = None) -> None:
    case = RecordedCase(case_id, model_label, store or Store())
    server = build_server(case)

    async def main() -> None:
        async with stdio_server() as (read, write):
            await server.run(read, write, server.create_initialization_options())

    try:
        anyio.run(main)
    finally:
        case.close()
