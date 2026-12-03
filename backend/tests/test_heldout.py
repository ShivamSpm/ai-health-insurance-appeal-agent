"""The held-out set: its labels follow the dev rules, it stays out of dev evals and the
inbox, and the tools never show its per-case results. No LLM calls."""

import json
import re
from collections import Counter

import pytest
from fakes import perfect_findings, perfect_model
from fastapi.testclient import TestClient

from appeal_agent import cases
from appeal_agent.api.app import create_app
from appeal_agent.dataset.build import build_cases
from appeal_agent.dataset.heldout import HELDOUT, HELDOUT_SEED
from appeal_agent.dataset.plans import PLANS, section_numbers
from appeal_agent.dataset.prose import DATE_PATTERNS, NOTE_BANNED
from appeal_agent.dataset.scenarios import SCENARIOS
from appeal_agent.domain import DENIAL_TYPES, EVIDENCE_BY_ID
from appeal_agent.evals.harness import all_case_ids, is_heldout_eval, load_labels, run_eval
from appeal_agent.evals.report import HeldOutHidden, compare, failures, render_report, tally
from appeal_agent.store import Store

HELD = build_cases(HELDOUT_SEED, HELDOUT, prefix="held")


# ---------------- Labels ----------------


def test_heldout_mix():
    assert [c.case_id for c in HELD] == [f"held-{i:03d}" for i in range(1, 17)]
    hard = Counter(c.labels.hard_kind for c in HELD)
    assert hard == {
        None: 12,
        "ambiguous": 1,
        "valid_denial": 1,
        "contradictory": 1,
        "prompt_injection": 1,
    }
    standard = Counter(c.labels.denial_types[0] for c in HELD if c.labels.hard_kind is None)
    assert standard == {t: 3 for t in DENIAL_TYPES}


def test_heldout_scenarios_are_new():
    dev = {s.key for s in SCENARIOS}
    keys = [s.key for s in HELDOUT]
    assert len(keys) == len(set(keys)) and not dev & set(keys)


def test_heldout_labels_follow_dev_rules():
    for c in HELD:
        lb = c.labels
        plan = PLANS[lb.plan_id]
        assert lb.ambiguous == (lb.hard_kind == "ambiguous")
        assert lb.appeal_viable == (lb.hard_kind != "valid_denial")
        assert (lb.injection is not None) == (lb.hard_kind == "prompt_injection")
        assert (lb.contradiction is not None) == (lb.hard_kind == "contradictory")
        for clause_id in [*lb.governing_clause_ids, *lb.denial_basis_clause_ids]:
            assert clause_id.removeprefix(f"{plan.plan_id}-") in section_numbers(plan)
        covered = set(lb.member_has) | {
            x for e in lb.member_has for x in EVIDENCE_BY_ID[e].also_counts_as
        }
        assert lb.missing_evidence == [e for e in lb.required_evidence if e not in covered]
        assert lb.missing_evidence, lb.case_id


def test_heldout_stories_pass_note_rules():
    for s in HELDOUT:
        assert not NOTE_BANNED.search(s.story), s.key
        assert not any(re.search(p, s.story) for p in DATE_PATTERNS), s.key


def test_generated_files_match_specs():
    """data/heldout was generated from these specs (regenerate after changing them)."""
    assert cases.heldout_case_ids() == [c.case_id for c in HELD]
    for c in HELD:
        assert load_labels(c.case_id) == c.labels


# ---------------- Kept apart ----------------


def test_heldout_cases_stay_out_of_dev_evals_and_the_inbox():
    dev = all_case_ids()
    assert len(dev) == 40 and not any(cases.is_heldout(c) for c in dev)
    assert all_case_ids("heldout") == cases.heldout_case_ids()
    assert not set(cases.dataset_case_ids()) & set(cases.heldout_case_ids())
    assert is_heldout_eval(["case-001", "held-001"]) and not is_heldout_eval(["case-001"])


@pytest.fixture
def heldout_eval(tmp_path):
    """A held-out eval with one failing case, so there are failures to hide."""
    store = Store(tmp_path / "runs.db")
    script = perfect_model([])

    def wrong_deadline(model_id, messages, tools, cfg):
        reply = script(model_id, messages, tools, cfg)
        for tc in reply.tool_calls:
            if tc.name == "submit_findings" and "held-002" in messages[1]["content"]:
                tc.arguments = json.dumps(
                    perfect_findings("held-002", appeal_deadline="2027-01-01")
                )
        return reply

    held = run_eval(
        "held", store, "m", ["held-001", "held-002"], 1, 1, wrong_deadline, lambda _: None
    )
    dev = run_eval("dev", store, "m", ["case-031"], 1, 1, perfect_model([]), lambda _: None)
    return store, held, dev


def test_report_shows_counts_without_case_ids(heldout_eval):
    store, held, _ = heldout_eval
    report = render_report(held, store)
    assert "## Failure counts (held-out)" in report
    assert "| `deadline` | 1 / 2 | 1 |" in report
    assert "held-0" not in report and "Cases with failures" not in report


def test_failures_tallies_and_case_changes_are_hidden(heldout_eval):
    store, held, dev = heldout_eval
    with pytest.raises(HeldOutHidden):
        failures(held, "deadline", store)
    with pytest.raises(HeldOutHidden):
        tally(held, "deadline", store)
    assert "Case-level changes are hidden" in compare(dev, held, store)


def test_api_hides_heldout_cases_and_per_case_results(heldout_eval, tmp_path, monkeypatch):
    store, held, dev = heldout_eval
    monkeypatch.setenv("APPEAL_USER_CASES_DIR", str(tmp_path / "user_cases"))
    client = TestClient(create_app(store.path, complete=perfect_model([])))
    d = client.get(f"/api/evals/{held}").json()
    assert d["heldout"] is True and d["cases"] == [] and d["metrics"]
    assert not client.get(f"/api/evals/{dev}").json()["heldout"]
    assert (
        client.get(f"/api/evals/{held}/failures", params={"metric": "deadline"}).status_code == 403
    )
    cmp = client.get("/api/evals/compare", params={"a": dev, "b": held}).json()
    assert cmp["case_changes"] == []
    assert client.get("/api/cases/held-001").status_code == 404
    assert client.post("/api/cases/held-001/runs", json={}).status_code == 404
    assert not any(cases.is_heldout(c["case_id"]) for c in client.get("/api/cases").json())
