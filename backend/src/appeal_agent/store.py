"""SQLite storage for agent runs and their steps (LLM calls and tool calls)."""

import json
import os
import sqlite3
from datetime import UTC, datetime
from pathlib import Path

from appeal_agent.config import REPO_ROOT, settings

SCHEMA = """
CREATE TABLE IF NOT EXISTS runs (
    id TEXT PRIMARY KEY,
    case_id TEXT NOT NULL,
    model TEXT NOT NULL,
    status TEXT NOT NULL,          -- running | completed | failed | step_limit | error
    error TEXT,
    started_at TEXT NOT NULL,
    finished_at TEXT,
    llm_calls INTEGER DEFAULT 0,
    prompt_tokens INTEGER DEFAULT 0,
    completion_tokens INTEGER DEFAULT 0,
    cached_tokens INTEGER DEFAULT 0,
    cost_usd REAL DEFAULT 0,
    latency_ms INTEGER DEFAULT 0,
    prompt_hash TEXT,
    skill_hashes TEXT,             -- JSON {skill name: hash}
    git_sha TEXT,
    settings TEXT,                 -- JSON of the agent settings used
    loaded_skills TEXT,            -- JSON list, in load order
    retrieved TEXT,                -- JSON list of retrieved chunk IDs
    findings TEXT,                 -- JSON, or NULL
    letter TEXT
);
CREATE TABLE IF NOT EXISTS steps (
    run_id TEXT NOT NULL REFERENCES runs(id),
    idx INTEGER NOT NULL,
    kind TEXT NOT NULL,            -- llm | tool
    name TEXT,                     -- tool name, or model for llm steps
    input TEXT,                    -- tool arguments (JSON)
    output TEXT,                   -- tool result, or JSON of the model's message
    reasoning TEXT,                -- model reasoning text, if the provider returns it
    prompt_tokens INTEGER,
    completion_tokens INTEGER,
    cached_tokens INTEGER,
    cost_usd REAL,
    latency_ms INTEGER,
    invalid INTEGER DEFAULT 0,
    started_at TEXT NOT NULL,
    PRIMARY KEY (run_id, idx)
);
CREATE TABLE IF NOT EXISTS eval_runs (
    id TEXT PRIMARY KEY,
    name TEXT,
    created_at TEXT NOT NULL,
    model TEXT NOT NULL,
    repeats INTEGER NOT NULL,
    case_ids TEXT NOT NULL,        -- JSON list
    prompt_hash TEXT,
    skill_hashes TEXT,             -- JSON {skill name: hash}
    git_sha TEXT,
    settings TEXT,                 -- JSON of the agent settings used
    labels_hash TEXT,              -- hash of the labels used at the last scoring
    scored_at TEXT,
    summary TEXT                   -- JSON aggregates from the last scoring
);
CREATE TABLE IF NOT EXISTS eval_items (
    eval_id TEXT NOT NULL REFERENCES eval_runs(id),
    case_id TEXT NOT NULL,
    pass INTEGER NOT NULL,         -- 1-based repeat number
    run_id TEXT NOT NULL,
    PRIMARY KEY (eval_id, case_id, pass)
);
CREATE TABLE IF NOT EXISTS eval_results (
    eval_id TEXT NOT NULL REFERENCES eval_runs(id),
    case_id TEXT NOT NULL,
    pass INTEGER NOT NULL,
    run_id TEXT NOT NULL,
    metric TEXT NOT NULL,
    value REAL,                    -- NULL when the metric doesn't apply to the case
    expected TEXT,                 -- JSON
    actual TEXT,                   -- JSON
    PRIMARY KEY (eval_id, case_id, pass, metric)
);
CREATE TABLE IF NOT EXISTS judgments (
    key TEXT PRIMARY KEY,          -- hash of case, letter, rubric and judge model
    case_id TEXT NOT NULL,
    judge_model TEXT NOT NULL,
    rubric_hash TEXT NOT NULL,
    verdict TEXT NOT NULL,         -- JSON {criterion: {"pass": bool, "reason": str}}
    prompt_tokens INTEGER,
    completion_tokens INTEGER,
    cost_usd REAL,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS draft_versions (
    run_id TEXT NOT NULL REFERENCES runs(id),
    version INTEGER NOT NULL,      -- 1, 2, ...; version 0 is the agent's letter in runs.letter
    text TEXT NOT NULL,
    created_at TEXT NOT NULL,
    PRIMARY KEY (run_id, version)
);
"""


def _now() -> str:
    return datetime.now(UTC).isoformat(timespec="milliseconds")


class Store:
    def __init__(self, path: Path | None = None):
        # APPEAL_DB_PATH points a server at its own database (end-to-end tests).
        env_path = os.environ.get("APPEAL_DB_PATH")
        path = path or (
            Path(env_path) if env_path else REPO_ROOT / settings()["storage"]["db_path"]
        )
        path.parent.mkdir(parents=True, exist_ok=True)
        self.path = path
        # One Store per thread or request; WAL and a busy timeout let parallel runs write.
        # check_same_thread=False because FastAPI may open a request's Store in one worker
        # thread and use it in another; a Store is still never used by two at once.
        self.db = sqlite3.connect(path, timeout=30, check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.executescript(SCHEMA)

    def start_run(self, run_id: str, case_id: str, model: str, **meta) -> None:
        self.db.execute(
            "INSERT INTO runs (id, case_id, model, status, started_at, prompt_hash, "
            "skill_hashes, git_sha, settings) VALUES (?, ?, ?, 'running', ?, ?, ?, ?, ?)",
            (
                run_id,
                case_id,
                model,
                _now(),
                meta["prompt_hash"],
                json.dumps(meta["skill_hashes"]),
                meta["git_sha"],
                json.dumps(meta["settings"]),
            ),
        )
        self.db.commit()

    def add_step(self, run_id: str, idx: int, kind: str, **fields) -> None:
        row = {"run_id": run_id, "idx": idx, "kind": kind, "started_at": _now(), **fields}
        self.db.execute(
            f"INSERT INTO steps ({', '.join(row)}) VALUES ({', '.join('?' * len(row))})",
            list(row.values()),
        )
        self.db.commit()

    def finish_run(self, run_id: str, **fields) -> None:
        fields["finished_at"] = _now()
        sets = ", ".join(f"{k} = ?" for k in fields)
        self.db.execute(f"UPDATE runs SET {sets} WHERE id = ?", [*fields.values(), run_id])
        self.db.commit()

    def get_run(self, run_id: str) -> sqlite3.Row | None:
        return self.db.execute("SELECT * FROM runs WHERE id = ?", (run_id,)).fetchone()

    def get_steps(self, run_id: str) -> list[sqlite3.Row]:
        return self.db.execute(
            "SELECT * FROM steps WHERE run_id = ? ORDER BY idx", (run_id,)
        ).fetchall()

    def list_runs(self, limit: int = 20) -> list[sqlite3.Row]:
        return self.db.execute(
            "SELECT * FROM runs ORDER BY started_at DESC LIMIT ?", (limit,)
        ).fetchall()

    def close(self) -> None:
        self.db.close()

    def runs_for_case(self, case_id: str, limit: int = 50) -> list[sqlite3.Row]:
        return self.db.execute(
            "SELECT * FROM runs WHERE case_id = ? ORDER BY started_at DESC LIMIT ?",
            (case_id, limit),
        ).fetchall()

    def run_counts(self) -> dict[str, tuple[int, str]]:
        """Per case: (number of runs, status of the latest run)."""
        rows = self.db.execute(
            "SELECT case_id, COUNT(*) AS n, "
            "(SELECT status FROM runs r2 WHERE r2.case_id = r.case_id "
            " ORDER BY started_at DESC LIMIT 1) AS latest "
            "FROM runs r GROUP BY case_id"
        ).fetchall()
        return {r["case_id"]: (r["n"], r["latest"]) for r in rows}

    def steps_after(self, run_id: str, idx: int) -> list[sqlite3.Row]:
        return self.db.execute(
            "SELECT * FROM steps WHERE run_id = ? AND idx > ? ORDER BY idx", (run_id, idx)
        ).fetchall()

    def add_draft(self, run_id: str, text: str) -> sqlite3.Row:
        with self.db:
            version = self.db.execute(
                "SELECT COALESCE(MAX(version), 0) + 1 FROM draft_versions WHERE run_id = ?",
                (run_id,),
            ).fetchone()[0]
            self.db.execute(
                "INSERT INTO draft_versions (run_id, version, text, created_at) "
                "VALUES (?, ?, ?, ?)",
                (run_id, version, text, _now()),
            )
        return self.db.execute(
            "SELECT * FROM draft_versions WHERE run_id = ? AND version = ?", (run_id, version)
        ).fetchone()

    def drafts(self, run_id: str) -> list[sqlite3.Row]:
        return self.db.execute(
            "SELECT * FROM draft_versions WHERE run_id = ? ORDER BY version", (run_id,)
        ).fetchall()

    def get_judgment(self, key: str) -> sqlite3.Row | None:
        return self.db.execute("SELECT * FROM judgments WHERE key = ?", (key,)).fetchone()

    def put_judgment(self, key: str, **fields) -> None:
        row = {"key": key, "created_at": _now(), **fields}
        self.db.execute(
            f"INSERT OR REPLACE INTO judgments ({', '.join(row)}) "
            f"VALUES ({', '.join('?' * len(row))})",
            list(row.values()),
        )
        self.db.commit()

    def citation_rejections(self, run_id: str) -> int:
        return self.db.execute(
            "SELECT COUNT(*) FROM steps WHERE run_id = ? AND kind = 'tool' AND invalid = 1 "
            "AND output LIKE '%you have not retrieved%'",
            (run_id,),
        ).fetchone()[0]

    # ---------------- Evals ----------------

    def create_eval(self, eval_id: str, **fields) -> None:
        row = {"id": eval_id, "created_at": _now(), **fields}
        self.db.execute(
            f"INSERT INTO eval_runs ({', '.join(row)}) VALUES ({', '.join('?' * len(row))})",
            list(row.values()),
        )
        self.db.commit()

    def add_eval_item(self, eval_id: str, case_id: str, pass_no: int, run_id: str) -> None:
        self.db.execute(
            "INSERT INTO eval_items (eval_id, case_id, pass, run_id) VALUES (?, ?, ?, ?)",
            (eval_id, case_id, pass_no, run_id),
        )
        self.db.commit()

    def get_eval(self, eval_id: str) -> sqlite3.Row | None:
        return self.db.execute("SELECT * FROM eval_runs WHERE id = ?", (eval_id,)).fetchone()

    def list_evals(self, limit: int = 20) -> list[sqlite3.Row]:
        return self.db.execute(
            "SELECT * FROM eval_runs ORDER BY created_at DESC LIMIT ?", (limit,)
        ).fetchall()

    def eval_items(self, eval_id: str) -> list[sqlite3.Row]:
        return self.db.execute(
            "SELECT * FROM eval_items WHERE eval_id = ? ORDER BY pass, case_id", (eval_id,)
        ).fetchall()

    def save_eval_results(self, eval_id: str, rows: list[tuple], **summary_fields) -> None:
        """Replace an eval's scores (rows of case_id, pass, run_id, metric, value, exp, act)."""
        with self.db:
            self.db.execute("DELETE FROM eval_results WHERE eval_id = ?", (eval_id,))
            self.db.executemany(
                "INSERT INTO eval_results (eval_id, case_id, pass, run_id, metric, value, "
                "expected, actual) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                [(eval_id, *r) for r in rows],
            )
            sets = ", ".join(f"{k} = ?" for k in summary_fields)
            self.db.execute(
                f"UPDATE eval_runs SET {sets}, scored_at = ? WHERE id = ?",
                [*summary_fields.values(), _now(), eval_id],
            )

    def eval_results(self, eval_id: str, metric: str | None = None) -> list[sqlite3.Row]:
        sql, args = "SELECT * FROM eval_results WHERE eval_id = ?", [eval_id]
        if metric:
            sql, args = sql + " AND metric = ?", [*args, metric]
        return self.db.execute(sql + " ORDER BY case_id, pass", args).fetchall()
