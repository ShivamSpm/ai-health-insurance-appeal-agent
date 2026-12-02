"""LLM judge and calibration tests with a fake judge. No LLM calls."""

import json

import pytest
from fakes import perfect_model

from appeal_agent.agent.loop import LLMReply, ToolCall
from appeal_agent.evals import calibration
from appeal_agent.evals.harness import all_case_ids, load_labels, run_eval, score_eval
from appeal_agent.evals.judge import (
    CRITERIA,
    JudgeError,
    build_prompt,
    cached_verdict,
    judge_letter,
    judge_many,
)
from appeal_agent.store import Store

LETTER = "I appeal. Screening is preventive care [hmo-4.1]. See also [hmo-9.9]."


def verdict(**fails) -> dict:
    return {c: {"reason": f"{c} reason", "pass": c not in fails} for c in CRITERIA}


def fake_judge(replies: list):
    """Returns each reply in turn: a verdict dict, or None for a reply with no tool call."""
    calls = []

    def complete(model_id, messages, tools, cfg):
        calls.append(messages)
        r = replies[min(len(calls) - 1, len(replies) - 1)]
        tool_calls = [] if r is None else [ToolCall("j1", "submit_verdict", json.dumps(r))]
        return LLMReply("ok", tool_calls, None, "tool_calls", 2000, 300, 0)

    complete.calls = calls
    return complete


@pytest.fixture
def store(tmp_path):
    return Store(tmp_path / "runs.db")


def test_prompt_has_the_cited_sections_and_flags_unknown_ones():
    prompt = build_prompt("case-013", LETTER)
    assert "<denial_letter>" in prompt and "screening procedure" in prompt
    assert "### [hmo-4.1] Preventive Care" in prompt and "polyp" in prompt
    assert "### [hmo-9.9]\n(Not in the plan.)" in prompt
    assert prompt.rstrip().endswith("Judge the appeal letter against the three criteria.")


def test_verdict_is_validated_and_cached(store):
    judge = fake_judge([verdict(grounded=True)])
    v, from_cache = judge_letter(store, "case-013", LETTER, "judge/x", judge)
    assert not from_cache and v["grounded"] == {"pass": False, "reason": "grounded reason"}
    assert v["addresses_reason"]["pass"] is True

    again, from_cache = judge_letter(store, "case-013", LETTER, "judge/x", judge)
    assert from_cache and again == v and len(judge.calls) == 1
    # A different letter, case or judge model is a different cache entry.
    assert cached_verdict(store, "case-013", LETTER + " ", "judge/x") is None
    assert cached_verdict(store, "case-013", LETTER, "judge/y") is None


def test_judge_retries_once_then_fails(store):
    judge = fake_judge([None, verdict()])
    v, _ = judge_letter(store, "case-013", LETTER, "judge/x", judge)
    assert all(c["pass"] for c in v.values()) and len(judge.calls) == 2
    assert "invalid" in judge.calls[1][-1]["content"]

    bad = fake_judge([{"grounded": {"pass": True}}])  # missing reason and criteria
    with pytest.raises(JudgeError):
        judge_letter(store, "case-031", LETTER, "judge/x", bad)


def test_judge_many_counts_and_deduplicates(store):
    judge = fake_judge([verdict()])
    items = [("case-013", LETTER), ("case-013", LETTER), ("case-031", LETTER)]
    stats = judge_many(items, store, "judge/x", judge, progress=lambda _: None)
    assert (stats["judged"], stats["cached"], stats["failed"]) == (2, 0, 0)
    stats = judge_many(items, store, "judge/x", judge, progress=lambda _: None)
    assert (stats["judged"], stats["cached"]) == (0, 2)


def test_judge_metrics_come_from_the_cache_only(store, monkeypatch):
    eval_id = run_eval(
        "j", store, "m", ["case-031", "case-013"], 1, 1, perfect_model([]), lambda _: None
    )
    summary = score_eval(eval_id, store)
    assert summary["judge_grounded"]["mean"] is None  # nothing judged yet: no scores, no calls

    monkeypatch.setattr("appeal_agent.evals.judge.judge_model", lambda: "judge/x")
    from appeal_agent.evals.judge import eval_letters

    letters = eval_letters(eval_id, store)
    judge_many(letters, store, "judge/x", fake_judge([verdict(grounded=True)]), lambda _: None)
    summary = score_eval(eval_id, store)
    assert summary["judge_grounded"]["mean"] == 0 and summary["judge_grounded"]["n_cases"] == 2
    assert summary["judge_addresses_reason"]["mean"] == 1


# ---------------- Calibration ----------------


def test_sample_is_stratified_and_reproducible():
    candidates = {c: ["r"] for c in all_case_ids() if load_labels(c).appeal_viable}
    picked = calibration.choose_cases(candidates, 15, seed=7)
    assert len(picked) == 15 == len(set(picked))
    assert "case-040" in picked
    labels = [load_labels(c) for c in picked]
    for kind in ["ambiguous", "contradictory", "prompt_injection"]:
        assert sum(lb.hard_kind == kind for lb in labels) == 2, kind
    standard = [lb for lb in labels if lb.hard_kind is None]
    assert {lb.denial_types[0] for lb in standard} == {
        "medical_necessity",
        "prior_authorization",
        "out_of_network",
        "coding_error",
    }
    assert {lb.plan_id for lb in labels} == {"ppo", "hmo", "epo"}
    assert calibration.choose_cases(candidates, 15, seed=7) == picked


@pytest.mark.parametrize(
    ("human", "judge", "kappa"),
    [
        ([True, False, True, False], [True, False, True, False], 1.0),
        ([True, True, False, False], [True, False, True, False], 0.0),
        ([True, True, True], [True, True, True], None),  # no variation: undefined
        ([True, True, True, False], [True, True, False, False], 0.5),
    ],
)
def test_cohens_kappa(human, judge, kappa):
    got = calibration.cohens_kappa(human, judge)
    assert got == kappa if kappa is None else got == pytest.approx(kappa)


def test_calibration_report(store, tmp_path, monkeypatch):
    monkeypatch.setenv("APPEAL_CALIBRATION_DIR", str(tmp_path / "cal"))
    monkeypatch.setattr("appeal_agent.evals.calibration.judge_model", lambda: "judge/x")
    monkeypatch.setattr("appeal_agent.evals.judge.judge_model", lambda: "judge/x")
    eval_id = run_eval(
        "c",
        store,
        "m",
        ["case-031", "case-013", "case-040"],
        1,
        1,
        perfect_model([]),
        lambda _: None,
    )
    items = calibration.make_sample(eval_id, store)
    assert {i["case_id"] for i in items} == {"case-031", "case-013", "case-040"}
    assert calibration.report(store)["complete"] is False

    for i in items:  # the owner fails grounding only on case-040
        label = {c: {"pass": True, "note": ""} for c in CRITERIA}
        if i["case_id"] == "case-040":
            label["grounded"] = {"pass": False, "note": "7.1 cited for the opposite."}
        calibration.save_human_label(i["run_id"], label)
    with pytest.raises(KeyError):
        calibration.save_human_label("not-in-sample", label)

    judge_many(
        [(i["case_id"], i["letter"]) for i in items],
        store,
        "judge/x",
        fake_judge([verdict()]),
        lambda _: None,
    )  # the judge passes everything
    r = calibration.report(store)
    assert r["complete"] and r["labeled"] == r["judged"] == 3
    g = r["criteria"]["grounded"]
    assert g["agreement"] == pytest.approx(2 / 3) and g["trusted"] is False
    assert g["disagreements"][0]["case_id"] == "case-040"
    assert g["disagreements"][0]["human_note"] == "7.1 cited for the opposite."
    assert r["criteria"]["addresses_reason"]["agreement"] == 1.0
    assert r["criteria"]["addresses_reason"]["kappa"] is None
    text = calibration.render_report(r)
    assert "## Disagreements: `grounded`" in text and "case-040" in text


def test_eval_letters_can_be_limited_to_some_passes(store):
    from appeal_agent.evals.judge import eval_letters

    eval_id = run_eval(
        "p", store, "m", ["case-031", "case-013"], 3, 1, perfect_model([]), lambda _: None
    )
    assert len(eval_letters(eval_id, store)) == 6
    assert len(eval_letters(eval_id, store, [1])) == 2
    assert len(eval_letters(eval_id, store, [1, 3])) == 4
