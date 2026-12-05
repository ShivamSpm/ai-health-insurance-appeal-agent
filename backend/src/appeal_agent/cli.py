"""Command-line runner.

uv run appeal-agent run case-031 [case-005 ...] [--model MODEL_ID]
uv run appeal-agent trace RUN_ID [--full] [--json]
uv run appeal-agent runs [--limit 20]
uv run appeal-agent score-run RUN_ID
uv run appeal-agent mcp case-031 [--model M]             (MCP server over stdio, for Hermes)
uv run appeal-agent eval run --name baseline [--model M] [--cases ...] [--repeats N]
uv run appeal-agent eval score|report EVAL_ID
uv run appeal-agent eval compare EVAL_A EVAL_B
uv run appeal-agent eval failures EVAL_ID --metric deadline [--tally]
uv run appeal-agent eval list
uv run appeal-agent eval judge EVAL_ID [--model M]      (paid; cached)
uv run appeal-agent calibrate sample --eval EVAL_ID | judge | report
uv run appeal-agent serve [--port 8000] [--reload] [--fake-model] [--db PATH]
uv run appeal-agent openapi > ../frontend/openapi.json
"""

import argparse
import json
import re
import sys
import textwrap

from appeal_agent.agent.loop import run_case
from appeal_agent.config import model
from appeal_agent.evals.harness import all_case_ids, is_heldout_eval, run_eval, score_eval
from appeal_agent.evals.metrics import METRICS
from appeal_agent.evals.report import (
    HeldOutHidden,
    compare,
    failures,
    render_report,
    tally,
    write_report,
)
from appeal_agent.store import Store


def _money(v) -> str:
    return "n/a" if v is None else f"${v:.4f}"


def _clip(text: str | None, n: int, full: bool) -> str:
    text = (text or "").strip()
    return text if full or len(text) <= n else text[:n] + f" ... [{len(text) - n} more chars]"


def cmd_run(args) -> int:
    store = Store()
    model_id = args.model or model("agent")
    failed = 0
    for case_id in args.case_ids:
        print(f"Running {case_id} on {model_id} ...", flush=True)
        r = run_case(case_id, model_id, store)
        failed += r.status != "completed"
        print(
            f"  {r.status}: {r.llm_calls} LLM calls, {r.prompt_tokens:,} in "
            f"({r.cached_tokens:,} cached) / {r.completion_tokens:,} out, "
            f"{_money(r.cost_usd)}, {r.latency_ms / 1000:.1f}s"
        )
        if r.error:
            print(f"  error: {r.error}")
        if r.findings:
            f = r.findings
            print(
                f"  types: {', '.join(f.denial_types)}{' (ambiguous)' if f.ambiguous else ''}"
                f" | clauses: {', '.join(f.governing_clause_ids)} | deadline: "
                f"{f.appeal_deadline} | viable: {f.appeal_viable}"
            )
        print(f"  trace: uv run appeal-agent trace {r.run_id}")
    return 1 if failed else 0


def cmd_trace(args) -> int:
    store = Store()
    run = store.get_run(args.run_id)
    if run is None:
        print(f"No run {args.run_id}", file=sys.stderr)
        return 1
    steps = store.get_steps(args.run_id)
    if args.json:
        print(json.dumps({"run": dict(run), "steps": [dict(s) for s in steps]}, indent=2))
        return 0

    print(
        f"Run {run['id']}\n  case {run['case_id']} | model {run['model']} | {run['status']}"
        + (f" ({run['error']})" if run["error"] else "")
    )
    print(
        f"  {run['llm_calls']} LLM calls | {run['prompt_tokens']:,} in "
        f"({run['cached_tokens']:,} cached) / {run['completion_tokens']:,} out | "
        f"{_money(run['cost_usd'])} | {run['latency_ms'] / 1000:.1f}s"
    )
    print(f"  prompt {run['prompt_hash']} | git {run['git_sha']}")
    print(f"  skills loaded: {', '.join(json.loads(run['loaded_skills'] or '[]')) or 'none'}")
    print(f"  sections retrieved: {', '.join(json.loads(run['retrieved'] or '[]')) or 'none'}\n")

    for s in steps:
        if s["kind"] == "llm":
            out = json.loads(s["output"])
            print(
                f"#{s['idx']:>3} LLM   {s['latency_ms'] / 1000:5.1f}s  in {s['prompt_tokens']:,}"
                f" ({s['cached_tokens']:,} cached) out {s['completion_tokens']:,}  "
                f"{_money(s['cost_usd'])}"
            )
            if s["reasoning"]:
                print(
                    textwrap.indent(
                        "thinking: " + _clip(s["reasoning"], 300, args.full), "        "
                    )
                )
            if out["content"]:
                print(textwrap.indent("says: " + _clip(out["content"], 300, args.full), "        "))
            for tc in out["tool_calls"]:
                print(f"        -> {tc['name']}({_clip(tc['arguments'], 200, args.full)})")
        else:
            flag = "  INVALID" if s["invalid"] else ""
            print(f"#{s['idx']:>3} TOOL  {s['name']}{flag}")
            print(textwrap.indent(_clip(s["output"], 400, args.full), "        "))

    if run["findings"]:
        print(
            "\nFindings:\n"
            + textwrap.indent(json.dumps(json.loads(run["findings"]), indent=2), "  ")
        )
    if run["letter"]:
        print("\nLetter:\n" + textwrap.indent(run["letter"], "  "))
    return 0


def cmd_runs(args) -> int:
    for r in Store().list_runs(args.limit):
        print(
            f"{r['id']}  {r['model']:<34} {r['status']:<10} {r['llm_calls']:>3} calls  "
            f"{_money(r['cost_usd'])}"
        )
    return 0


def cmd_mcp(args) -> int:
    from appeal_agent.mcp_server import serve

    serve(args.case_id, args.model or model("agent"))  # stdout is the MCP channel: no prints
    return 0


# What an external runtime's runs can't show through MCP (the LLM calls happen inside it).
NOT_VISIBLE_EXTERNALLY = {"skill_routing", "llm_calls", "cost_usd", "latency_s"}


def cmd_score_run(args) -> int:
    from appeal_agent.evals.harness import score_run

    store = Store()
    try:
        scores = score_run(args.run_id, store)
    except ValueError as e:
        print(e, file=sys.stderr)
        return 1
    if scores is None:
        print(f"No run {args.run_id}", file=sys.stderr)
        return 1
    run_settings = json.loads(store.get_run(args.run_id)["settings"] or "{}")
    external = "runtime" in run_settings  # set by the MCP server, e.g. "hermes"
    for m in METRICS:
        sc = scores[m.name]
        if external and m.name in NOT_VISIBLE_EXTERNALLY:
            shown = "n/a (not visible through MCP)"
        elif sc.value is None:
            shown = "n/a"
        elif m.is_rate:
            shown = "PASS" if sc.value == 1 else ("FAIL" if sc.value == 0 else f"{sc.value:.0%}")
        else:
            shown = f"{sc.value:g}"
        detail = ""
        if m.is_rate and sc.value is not None and sc.value < 1:
            detail = f"  expected {json.dumps(sc.expected, default=str)}, got " + json.dumps(
                sc.actual, default=str
            )
        print(f"{m.name:<28} {shown}{detail}")
    return 0


def _known_eval(store: Store, eval_id: str) -> bool:
    if store.get_eval(eval_id) is None:
        print(f"No eval {eval_id}", file=sys.stderr)
        return False
    return True


def cmd_eval_run(args) -> int:
    store = Store()
    case_ids = args.cases or all_case_ids(args.case_set)
    if not case_ids:
        print(f"No cases in the {args.case_set} set.")
        return 1
    eval_id = run_eval(args.name, store, args.model, case_ids, args.repeats, args.concurrency)
    path = write_report(eval_id, store)
    print(f"\n{render_report(eval_id, store)}\nReport written to {path}")
    return 0


def cmd_eval_score(args) -> int:
    store = Store()
    if not _known_eval(store, args.eval_id):
        return 1
    score_eval(args.eval_id, store)
    print(f"Re-scored. Report written to {write_report(args.eval_id, store)}")
    return 0


def cmd_eval_report(args) -> int:
    store = Store()
    if not _known_eval(store, args.eval_id):
        return 1
    print(render_report(args.eval_id, store))
    return 0


def cmd_eval_compare(args) -> int:
    store = Store()
    if not (_known_eval(store, args.eval_a) and _known_eval(store, args.eval_b)):
        return 1
    print(compare(args.eval_a, args.eval_b, store))
    return 0


def cmd_eval_failures(args) -> int:
    store = Store()
    if not _known_eval(store, args.eval_id):
        return 1
    try:
        print((tally if args.tally else failures)(args.eval_id, args.metric, store))
    except HeldOutHidden as e:
        print(e)
        return 1
    return 0


def cmd_eval_judge(args) -> int:
    from appeal_agent.evals.judge import RUBRIC_HASH, eval_letters, judge_many, judge_model

    store = Store()
    if not _known_eval(store, args.eval_id):
        return 1
    judge = args.model or judge_model()
    letters = eval_letters(args.eval_id, store, args.passes)
    print(f"Judging {len(letters)} letters with {judge} (rubric {RUBRIC_HASH}) ...")
    progress = print
    if is_heldout_eval([case_id for case_id, _ in letters]):
        # Don't tie a verdict to a held-out case ID.
        def progress(line: str) -> None:
            print(re.sub(r"held-\d{3}", "held-out case", line))

    stats = judge_many(letters, store, judge, progress=progress)
    print(
        f"{stats['judged']} judged, {stats['cached']} from cache, {stats['failed']} failed; "
        f"new cost ${stats['cost_usd']:.4f}"
    )
    if judge != judge_model():
        print("Not re-scored: metrics use the configured judge model.")
        return 1 if stats["failed"] else 0
    score_eval(args.eval_id, store)
    print(f"Re-scored. Report written to {write_report(args.eval_id, store)}")
    return 1 if stats["failed"] else 0


def cmd_calibrate(args) -> int:
    from appeal_agent.evals import calibration
    from appeal_agent.evals.judge import judge_many

    store = Store()
    if args.action == "sample":
        if not args.eval or not _known_eval(store, args.eval):
            print("calibrate sample needs --eval EVAL_ID", file=sys.stderr)
            return 1
        items = calibration.make_sample(args.eval, store)
        print(f"Sampled {len(items)} letters: {', '.join(i['case_id'] for i in items)}")
        print(f"Written to {calibration.calibration_dir() / 'sample.json'}")
        return 0
    sample = calibration.load_sample()
    if not sample:
        print("No sample yet: run `calibrate sample --eval EVAL_ID` first.", file=sys.stderr)
        return 1
    if args.action == "judge":
        stats = judge_many([(i["case_id"], i["letter"]) for i in sample], store)
        print(
            f"{stats['judged']} judged, {stats['cached']} cached; new cost ${stats['cost_usd']:.4f}"
        )
    r = calibration.report(store)
    path = calibration.write_report(store)
    print(f"{r['labeled']}/{r['sample_size']} labeled, {r['judged']}/{r['sample_size']} judged.")
    print(f"Report written to {path}")
    return 0


def cmd_eval_list(args) -> int:
    for e in Store().list_evals(args.limit):
        summary = json.loads(e["summary"] or "{}")
        cost = summary.get("_total_cost_usd")
        print(
            f"{e['id']}  {e['model']:<34} {e['repeats']} passes  "
            f"{len(json.loads(e['case_ids']))} cases  {_money(cost)}"
        )
    return 0


def cmd_serve(args) -> int:
    import os

    import uvicorn

    # Passed by env so they also reach the reloader's worker process.
    if args.fake_model:
        os.environ["APPEAL_FAKE_MODEL"] = "1"
    if args.db:
        os.environ["APPEAL_DB_PATH"] = args.db

    uvicorn.run(
        "appeal_agent.api.app:create_app",
        factory=True,
        host=args.host,
        port=args.port,
        reload=args.reload,
    )
    return 0


def cmd_openapi(args) -> int:
    from appeal_agent.api.app import create_app

    print(json.dumps(create_app(live_runs=False).openapi(), indent=2))
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(prog="appeal-agent")
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("run", help="Run the agent on one or more cases.")
    p.add_argument("case_ids", nargs="+")
    p.add_argument("--model", help="Model ID (default: [models].agent in config.toml).")
    p.set_defaults(func=cmd_run)

    p = sub.add_parser("trace", help="Show a run's step-by-step trace.")
    p.add_argument("run_id")
    p.add_argument("--full", action="store_true", help="Don't truncate long text.")
    p.add_argument("--json", action="store_true", help="Print the raw run and steps as JSON.")
    p.set_defaults(func=cmd_trace)

    p = sub.add_parser("runs", help="List recent runs.")
    p.add_argument("--limit", type=int, default=20)
    p.set_defaults(func=cmd_runs)

    p = sub.add_parser("score-run", help="Score one run against its case labels (dev cases).")
    p.add_argument("run_id")
    p.set_defaults(func=cmd_score_run)

    p = sub.add_parser(
        "mcp", help="Serve one case's tools over MCP (stdio) for another runtime, e.g. Hermes."
    )
    p.add_argument("case_id")
    p.add_argument(
        "--model",
        help="Label for the model the other runtime uses (default: [models].agent). "
        "Runs are stored as hermes/<model>.",
    )
    p.set_defaults(func=cmd_mcp)

    ev = sub.add_parser("eval", help="Run, score and inspect evals.")
    esub = ev.add_subparsers(dest="eval_command", required=True)

    p = esub.add_parser("run", help="Run cases (repeated) and score them.")
    p.add_argument("--name", required=True, help="Short label, e.g. 'baseline'.")
    p.add_argument("--model", help="Model ID (default: [models].agent in config.toml).")
    cases_arg = p.add_mutually_exclusive_group()
    cases_arg.add_argument("--cases", nargs="+", help="Case IDs (default: every case in --set).")
    cases_arg.add_argument(
        "--set",
        dest="case_set",
        choices=["dev", "heldout"],
        default="dev",
        help="dev (the 40 cases; default) or heldout (milestones only; per-case results hidden).",
    )
    p.add_argument("--repeats", type=int, help="Passes per case (default: config).")
    p.add_argument("--concurrency", type=int, help="Parallel runs (default: config).")
    p.set_defaults(func=cmd_eval_run)

    p = esub.add_parser("score", help="Re-score stored runs (free; use after label changes).")
    p.add_argument("eval_id")
    p.set_defaults(func=cmd_eval_score)

    p = esub.add_parser("report", help="Print an eval's report.")
    p.add_argument("eval_id")
    p.set_defaults(func=cmd_eval_report)

    p = esub.add_parser("compare", help="Compare two evals.")
    p.add_argument("eval_a")
    p.add_argument("eval_b")
    p.set_defaults(func=cmd_eval_compare)

    p = esub.add_parser("failures", help="List failing runs for one metric.")
    p.add_argument("eval_id")
    p.add_argument("--metric", required=True, choices=[m.name for m in METRICS])
    p.add_argument("--tally", action="store_true", help="Count the most common wrong answers.")
    p.set_defaults(func=cmd_eval_failures)

    p = esub.add_parser("judge", help="Judge an eval's letters with the LLM judge (paid; cached).")
    p.add_argument("eval_id")
    p.add_argument("--model", help="Judge model (default: [models].judge in config.toml).")
    p.add_argument(
        "--passes", type=int, nargs="+", help="Judge only these passes, e.g. --passes 1."
    )
    p.set_defaults(func=cmd_eval_judge)

    p = esub.add_parser("list", help="List recent evals.")
    p.add_argument("--limit", type=int, default=20)
    p.set_defaults(func=cmd_eval_list)

    p = sub.add_parser("calibrate", help="Calibrate the judge against the owner's labels.")
    p.add_argument("action", choices=["sample", "judge", "report"])
    p.add_argument("--eval", help="Eval to sample letters from (for `sample`).")
    p.set_defaults(func=cmd_calibrate)

    p = sub.add_parser("serve", help="Run the API for the review UI.")
    p.add_argument("--host", default="127.0.0.1")
    p.add_argument("--port", type=int, default=8000)
    p.add_argument("--reload", action="store_true", help="Restart on code changes (dev).")
    p.add_argument(
        "--fake-model",
        action="store_true",
        help="Use the scripted model instead of the LLM (end-to-end tests; dataset cases only).",
    )
    p.add_argument("--db", help="SQLite file to use instead of the configured one.")
    p.set_defaults(func=cmd_serve)

    p = sub.add_parser("openapi", help="Print the API's OpenAPI schema (for frontend types).")
    p.set_defaults(func=cmd_openapi)

    args = parser.parse_args()
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
