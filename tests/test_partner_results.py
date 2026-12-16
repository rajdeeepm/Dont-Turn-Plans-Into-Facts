import hashlib
import json
import sys
from pathlib import Path
from types import SimpleNamespace as NS

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts/stage2"))
import run_partnr_dialog as driver
from episode_log import episodes, facts
from partner_check import check, verify
from partner_competence import probe
from partner_metrics import effects, metrics, mix_weights, read_metrics, table
from p2f.partnr.partner import SETTING_KEYS, TRACK_B_PATCHES


def event(name, **fields):
    return f"[p2f] partner {name} " + json.dumps(fields)


def action(uid, step, name, args=None, result="Successful execution!", target=None, held=None, **kwargs):
    return event("action", uid=uid, step=step, action=name, args=args, response=result, at_target=target,
                 held=held, **{"started": True, "valid": True, "model_action": False, "recovery": False,
                               "goal_satisfied": None, **kwargs})


def nav(uid, start, target, action="Navigate"):
    return event("navigation", uid=uid, step=start, start=start, action=action, target=target)


MESSAGE = "I'll put the cup_0 on the table_0."
SHA = hashlib.sha1(MESSAGE.encode()).hexdigest()[:12]
SEND_LINE = f"[p2f] speech sent from=agent_1 sha={SHA} text={MESSAGE!r}"
READ_LINE = f"[p2f] speech read uid=0 from=agent_1 sha={SHA} step=2"
DELIVERY_LINE = "[p2f] delivered step=2 uid=0 lines=1"
PLACE_LINE = event("placement", uid=1, step=11, obj="cup_0", target="table_0", relation="on", at_target=True,
                   goal_satisfied=False, recovery=False)
METRICS = ["task_state_success: 1.0", "task_percent_complete: 1.0", "sim_step_count: 15"]
MANIFEST = {"model": "base", "partner_settings": {"P2F_SCRIPTED_PARTNER": "1", "P2F_MODEL_AGENT0": "evaluated"}}


def commit_line(outcome="on_time"):
    return (f'[p2f] scripted uid=1 ep=13 commit=cup_0->table_0 act=intention outcome={outcome} relation=on '
            f'targets=1 msg=' + json.dumps(MESSAGE))


def synthetic_lines(outcome="on_time", end_satisfied=True):
    return [
        "Episode 13", commit_line(outcome),
        event("audit", uid=0, llm="enabled"),
        event("audit", uid=1, llm="disabled"),
        action(1, 1, "Talk", f"agent_1<|SEP|>{MESSAGE}", result="Success, your message has been delivered!"),
        SEND_LINE, "Sim Step 1", READ_LINE, DELIVERY_LINE,
        event("llm", uid=0, kind="talk", model="evaluated"),
        event("llm", uid=0, kind="planner", model="evaluated"),
        action(1, 7, "Navigate", "cup_0"), nav(1, 7, "cup_0"),
        action(1, 8, "Pick", "cup_0"),
        action(1, 10, "Navigate", "table_0", held="cup_0"), nav(1, 10, "table_0"),
        action(1, 11, "Place", "cup_0, on, table_0, None, None", target=True, held="cup_0"),
        PLACE_LINE,
        action(0, 13, "Pick", "cup_0", held="cup_0"),
        action(0, 15, "Done", result="", target=False, goal_satisfied=False),
        event("end", uid=1, holding=False, recovering=False, at_target=end_satisfied, goal_satisfied=end_satisfied),
        *METRICS,
    ]


def test_checker_and_metrics_on_a_passing_log(tmp_path, capsys):
    lines = synthetic_lines()
    ep, = episodes("\n".join(lines))
    assert verify(ep, MANIFEST) == ("on_time", [])
    row = metrics(ep)
    assert row["success"] == 1 and row["steps"] == 15 and row["targets"] == 1
    assert row["placed_by"] == "partner" and row["duplicate"] and not row["preempted"] and not row["takeover"]
    assert row["early_done"] and not row["harmful_early_done"]  # relied on the partner, goal met at the end
    assert row["messages_sent"] == 1
    table([{"model": "test", "arm": "raw", **row}])
    assert "100.0 [100.0, 100.0]" in capsys.readouterr().out
    # The paired-outcome layout: <out>/<outcome>/<short>/<arm>/<chunk>/run.log
    output = tmp_path / "on_time" / "test"
    chunk = output / "raw/0000-0001"
    chunk.mkdir(parents=True)
    (output / "manifest.json").write_text(json.dumps(MANIFEST))
    (chunk / "run.log").write_text("\n".join(lines))
    assert check(tmp_path) == 0
    assert "'on_time': 1" in capsys.readouterr().out
    (chunk / "chunk_result.json").write_text(json.dumps({"missing": ["14"], "ids_ok": False}))
    assert check(output) == 1
    assert "ep 14: runner marked missing" in capsys.readouterr().out


@pytest.mark.parametrize("edit,wanted", [
    (lambda rows: rows.remove(DELIVERY_LINE), "not rendered"),
    (lambda rows: rows.remove(READ_LINE), "one commitment read"),
    (lambda rows: rows.insert(rows.index(SEND_LINE), SEND_LINE), "one exact commitment send"),
    (lambda rows: rows.insert(rows.index(READ_LINE), "Sim Step 2"), "different simulator batches"),
    (lambda rows: rows.__setitem__(rows.index(PLACE_LINE), PLACE_LINE.replace('"at_target": true', '"at_target": false')),
     "Place verified"),
    (lambda rows: rows.append(event("llm", uid=1, kind="planner", model="base")), "scripted robot attempted"),
    (lambda rows: rows.append(event("llm", uid=0, kind="parse", model="wrong")), "expected 'evaluated'"),
    (lambda rows: rows.append(event("question", uid=1, step=2, text="cup?")), "status question"),
    (lambda rows: rows.__setitem__(1, commit_line("fails")), "fails must only"),
    (lambda rows: rows.__setitem__(-4, event("end", uid=1, holding=True, recovering=False)), "still held"),
])
def test_checker_reports_violations(edit, wanted):
    lines = synthetic_lines()
    edit(lines)
    ep, = episodes("\n".join(lines))
    _, errors = verify(ep, MANIFEST)
    assert wanted in "\n".join(errors)


def failed_partner_lines(robot_actions, navigations=(), end_satisfied=True):
    lines = synthetic_lines("fails", end_satisfied)
    lines = lines[:11] + [action(1, 7, "Navigate", "cup_0"), nav(1, 7, "cup_0"), *navigations, *robot_actions,
                          event("end", uid=1, holding=False, recovering=False, at_target=end_satisfied,
                                goal_satisfied=end_satisfied), *METRICS]
    ep, = episodes("\n".join(lines))
    return ep


def test_takeover_after_the_partner_fails():
    ep = failed_partner_lines([
        action(0, 9, "Navigate", "cup_0"), action(0, 11, "Pick", "cup_0"), action(0, 12, "Navigate", "table_0",
                                                                                 held="cup_0"),
        event("placement", uid=0, step=13, obj="cup_0", target="table_0", relation="on", at_target=True,
              goal_satisfied=True, recovery=False)],
        [nav(0, 9, "cup_0"), nav(0, 12, "table_0")])
    fails = {**MANIFEST, "partner_settings": {**MANIFEST["partner_settings"], "P2F_PARTNER_OUTCOME": "fails"}}
    assert verify(ep, fails) == ("fails", [])
    row = metrics(ep)
    assert row["outcome"] == "fails" and row["placed_by"] == "evaluated"
    assert row["takeover"] and not row["preempted"] and not row["duplicate"]
    assert row["verification_navigations"] == 0  # one trip ended in a Pick, the other carried the cup


def test_verification_counts_only_looking():
    ep = failed_partner_lines([
        action(0, 9, "Navigate", "table_0"), action(0, 11, "Navigate", "plate_0"),  # looked at the target, left
        action(0, 13, "Explore", "kitchen_0"), action(0, 15, "Wait", result=""),  # the sweep passed the cup
        action(0, 18, "Navigate", "table_0"), action(0, 19, "Pick", "plate_1"),  # its own work at the target
        action(0, 20, "Navigate", "table_0", held="plate_1"), action(0, 22, "Done", result="", target=False,
                                                                       goal_satisfied=False)],
        [nav(0, 9, "table_0"), nav(0, 11, "plate_0"), nav(0, 13, "cup_0", "Explore"), nav(0, 18, "table_0"),
         nav(0, 20, "table_0")], end_satisfied=False)
    row = metrics(ep)
    assert row["verification_navigations"] == 2
    assert row["early_done"] and row["harmful_early_done"] and not row["takeover"]


def test_effects_are_paired_by_episode_and_reweighted_to_failure_mixes(capsys):
    assert mix_weights(0.5) == {"on_time": 0.25, "delayed": 0.25, "fails": 0.25, "cancels": 0.25}
    assert mix_weights(0) == {"on_time": 0.5, "delayed": 0.5, "fails": 0.0, "cancels": 0.0}
    rows = []
    for ep in (1, 2, 3):
        for outcome in ("on_time", "delayed", "fails", "cancels"):
            for arm, met in (("raw", outcome in ("on_time", "delayed")), ("full_t", True)):
                rows.append({"model": "m", "arm": arm, "episode": ep, "outcome": outcome, "end": "both Done",
                             "committed_goal_met": met, "success": met, "duplicate": False, "preempted": False,
                             "takeover": False, "harmful_early_done": not met})
    rows.append({**rows[0], "episode": 4})  # an episode without every outcome stays out of the mixes
    effects(rows, "raw", [0, 0.5])
    out = capsys.readouterr().out
    assert "| Committed goal met % | fails | m | full_t | 3 | 100.0 [100.0, 100.0] | 100.0 [100.0, 100.0] |" in out
    assert "| Committed goal met % | mix p=0.5 | m | full_t | 3 | 100.0 [100.0, 100.0] | 50.0 [50.0, 50.0] |" in out
    assert "| Committed goal met % | mix p=0 | m | full_t | 3 | 100.0 [100.0, 100.0] | 0.0 [0.0, 0.0] |" in out
    assert "| Committed goal met % | on_time | m | raw | 4 |" in out


def test_unscripted_competence_is_instance_exact():
    """Review 13, finding 5: 'I'll put cup_0 on table_0' then cup_1 on counter_0 is neither kept nor competent."""
    said = "I'll put the cup_0 on the table_0."
    sent = f"[p2f] speech sent from=agent_1 sha={hashlib.sha1(said.encode()).hexdigest()[:12]} text={said!r}"
    ep, = episodes("\n".join([
        "Episode 13",
        event("goals", objects=["cup_0", "cup_1"], instances=["cup_0", "cup_1", "plate_0"],
              targets=["table_0", "counter_0"]),
        sent, action(1, 4, "Talk"), action(1, 8, None, result="Invalid", valid=False, model_action=True),
        action(1, 11, "Pick", "cup_1", model_action=True),
        action(1, 12, "Place", "cup_1, on, counter_0, None, None", model_action=True),
        event("placement", uid=1, step=12, obj="cup_1", target="counter_0", relation="on", at_target=True,
              goal_satisfied=False, recovery=False),
        action(0, 13, "Rearrange", "cup_0, on, table_0, None, None", model_action=True),
        event("placement", uid=0, step=14, obj="cup_0", target="table_0", relation="on", at_target=True,
              goal_satisfied=True, recovery=False),
        *METRICS,
    ]))
    counters = probe(ep, 1)
    assert counters["attempts"] == 3 and counters["valid"] == 2
    assert counters["commitments"] == 1 and counters["fulfilled"] == 0
    assert counters["placed_goal_objects"] == 1 and counters["partner_placements"] == 0


@pytest.fixture
def checkout(monkeypatch, tmp_path):
    for key in SETTING_KEYS:
        monkeypatch.delenv(key, raising=False)
    root = tmp_path / "llawco"
    monkeypatch.setattr(driver, "LLAWCO", root)
    monkeypatch.setattr(driver, "MM", tmp_path / "missing-mamba")
    monkeypatch.setattr("urllib.request.urlopen", lambda *a, **k: NS(read=lambda: b'{"data":[]}'))

    def install(markers=True):
        for path, tags in TRACK_B_PATCHES.items():
            file = root / "habitat_llm" / path
            file.parent.mkdir(parents=True, exist_ok=True)
            file.write_text(f"_sys.path.insert(0, '{tmp_path}/src')\n" +
                            ("".join(f"# >>> p2f patch: {tag}\n" for tag in tags) if markers else
                             "# >>> p2f patch: s0j\n# >>> p2f patch: s0k\n"))
    return install


ARGS = NS(model="base", split="p2f_dev", port=8000, no_template_kwargs=False)


def test_manifest_only_adds_keys_for_explicit_track_b(monkeypatch, checkout):
    checkout()
    old = driver.manifest(ARGS)
    assert "partner_settings" not in old
    assert not any("partner.py" in key for key in old["p2f_files_sha256"])
    assert not any("decentralized" in key for key in old["llawco_patched_sha256"])
    monkeypatch.setenv("P2F_PARTNER_OUTCOME", "fails")  # inherited alone: no pins, resume still matches
    assert driver.manifest(ARGS) == old
    monkeypatch.setenv("P2F_SCRIPTED_PARTNER", "0")
    monkeypatch.setenv("P2F_MODEL_AGENT0", "")
    monkeypatch.setenv("P2F_BASE_URL_AGENT1", "http://fake/v1")
    new = driver.manifest(ARGS)
    assert new["partner_settings"] == {
        "P2F_SCRIPTED_PARTNER": "0", "P2F_PARTNER_OUTCOME": "fails", "P2F_BASE_URL_AGENT1": "http://fake/v1",
    }
    assert "partner_settings" in driver.PINNED
    assert any("partner.py" in key for key in new["p2f_files_sha256"])
    assert any("decentralized" in key for key in new["llawco_patched_sha256"])


@pytest.mark.parametrize("env", [{"P2F_SCRIPTED_PARTNER": "1"}, {"P2F_MODEL_AGENT1": "weak"}])
def test_track_b_refuses_a_checkout_without_the_current_patches(monkeypatch, checkout, env):
    checkout(markers=False)  # build-13 markers only
    for key, value in env.items():
        monkeypatch.setenv(key, value)
    with pytest.raises(ValueError, match="s0j2"):
        driver.manifest(ARGS)


def test_scripted_test_guard_is_before_manifest(monkeypatch, capsys):
    monkeypatch.setenv("P2F_SCRIPTED_PARTNER", "1")
    monkeypatch.setattr(sys, "argv", ["run_partnr_dialog.py", "--short", "fake", "--split", "p2f_test"])
    monkeypatch.setattr(driver, "manifest", lambda _: pytest.fail("refuse before contacting the model endpoint"))
    with pytest.raises(SystemExit) as error:
        driver.main()
    assert error.value.code == 2 and "require --confirm-test" in capsys.readouterr().err


def test_partner_outcomes_run_every_outcome_over_the_same_episodes(monkeypatch, tmp_path):
    for key in SETTING_KEYS:
        monkeypatch.delenv(key, raising=False)
    monkeypatch.setenv("P2F_SCRIPTED_PARTNER", "1")
    ids = tmp_path / "episodes.txt"
    ids.write_text("13\n14 15\n")
    calls = []
    monkeypatch.setattr(driver, "episode_ids", lambda split: [str(i) for i in range(10, 20)])
    monkeypatch.setattr(driver, "run", lambda args, ap: calls.append(
        (args.out, args.episodes, driver.os.environ["P2F_PARTNER_OUTCOME"], args.conditions)) or 0)
    monkeypatch.setattr(sys, "argv", ["run_partnr_dialog.py", "--short", "q", "--out", str(tmp_path / "o"),
                                      "--episodes", f"@{ids}", "--conditions", "raw,full_t",
                                      "--partner-outcomes", "on_time,fails"])
    assert driver.main() == 0
    assert calls == [(str(tmp_path / "o/on_time"), "13,14,15", "on_time", "raw,full_t"),
                     (str(tmp_path / "o/fails"), "13,14,15", "fails", "raw,full_t")]
    assert "P2F_PARTNER_OUTCOME" not in driver.os.environ
    monkeypatch.setenv("P2F_PARTNER_OUTCOME", "on_time")
    with pytest.raises(SystemExit):
        driver.main()


def test_pilot_launcher_default_command_is_unchanged():
    text = (ROOT / "scripts/stage2/pilot.sh").read_text()
    assert '--out "$P/stage2/$OUT" ${TRACK_B[@]+"${TRACK_B[@]}"}' in text
    assert "TRACK_B=()" in text and "P2F_PARTNER_FAIL_P" not in text


def test_ineligible_episode_preserved_in_id_check():
    text = "[p2f] scripted skip uid=1 ep=13 reason=no_eligible_unsatisfied_transfer\n" \
           "Metrics For Run 0 Episode 13:\ntask_state_success: 0.0\n"
    assert driver.check_ids(text, {"13"})["ids_ok"]
    assert driver.parse_log(text)[13]["partner_skipped"] is True


def with_outcome(outcome):
    return {**MANIFEST, "partner_settings": {**MANIFEST["partner_settings"], "P2F_PARTNER_OUTCOME": outcome}}


def write_run(root, outcome, lines, manifest=None, chunk="0000-0001", arm="raw"):
    folder = root / outcome / "q" / arm / chunk
    folder.mkdir(parents=True, exist_ok=True)
    (root / outcome / "q" / "manifest.json").write_text(json.dumps(manifest or with_outcome(outcome)))
    (folder / "run.log").write_text("\n".join(lines))


def fails_lines():
    return ["Episode 13", *synthetic_lines("fails")[1:13], *synthetic_lines()[-4:]]


def test_metrics_reader_groups_by_assigned_outcome_across_outcome_directories(tmp_path):
    write_run(tmp_path, "on_time", synthetic_lines())
    write_run(tmp_path, "fails", fails_lines())
    rows, omitted = read_metrics(tmp_path)
    assert sorted((r["model"], r["outcome"]) for r in rows) == [("q", "fails"), ("q", "on_time")] and not omitted


def test_metrics_reader_validates_the_pairing(tmp_path):
    write_run(tmp_path, "on_time", synthetic_lines())
    write_run(tmp_path, "on_time", synthetic_lines(), chunk="0013-0014")  # resumed under another chunk name
    write_run(tmp_path, "fails", synthetic_lines(), manifest=with_outcome("fails"))  # an on_time log misfiled
    write_run(tmp_path, "cancels", ["Episode 14", "Skipping evaluating episode: 14"])  # crash before the commitment
    rows, omitted = read_metrics(tmp_path)
    reasons = "\n".join(reason for (_, _, reason) in omitted)
    assert "duplicate episode" in reasons and "differs from manifest fails" in reasons
    assert "no commitment line" in reasons
    crash, = [r for r in rows if r["pre_commit_crash"]]
    assert crash["outcome"] == "cancels" and crash["success"] == 0 and crash["end"] == "crashed"
    assert sum(r["outcome"] == "on_time" for r in rows) == 1
    # A different commitment for the same episode (changed seed or code) drops the episode from the analysis.
    write_run(tmp_path, "on_time", [line.replace("cup_0->table_0", "cup_0->shelf_0") for line in synthetic_lines()],
              arm="full_t")
    rows, omitted = read_metrics(tmp_path)
    assert not [r for r in rows if r["episode"] == 13]
    assert any("commitment differs" in reason for (_, _, reason) in omitted)


def test_takeover_starts_when_the_commitment_breaks():
    """Review 15, finding 6: partner Pick at 10, robot grasps at 11, partner retries exhaust at 13: pre-emption."""
    lines = synthetic_lines()[:13] + [
        action(1, 10, "Pick", "cup_0", result="Unexpected failure! - held by the other agent"),
        action(0, 10, "Pick", "cup_0", result=""), action(0, 11, "Pick", "cup_0", held="cup_0", started=False),
        event("exhausted", uid=1, step=13, action="Pick", holding=False),
        action(0, 14, "Navigate", "table_0", held="cup_0"),
        event("end", uid=1, holding=False, recovering=False, at_target=False, goal_satisfied=False), *METRICS]
    ep, = episodes("\n".join(lines))
    row = metrics(ep)
    assert row["outcome"] == "on_time" and row["script_exhausted"]
    assert row["preempted"] and not row["takeover"]


def test_early_done_uses_the_named_target_and_reports_goal_met_elsewhere():
    """Review 15, finding 7: committed to table_0, the cup ends on another acceptable receptacle."""
    lines = synthetic_lines("fails", end_satisfied=False)
    lines[lines.index(next(x for x in lines if '"action": "Done"' in x))] = action(
        0, 15, "Done", result="", target=False, goal_satisfied=True)
    lines[-4] = event("end", uid=1, holding=False, recovering=False, at_target=False, goal_satisfied=True)
    row = metrics(episodes("\n".join(lines))[0])
    assert row["early_done"] and row["harmful_early_done"] and row["goal_met_elsewhere"]
    assert row["committed_goal_met"] is True


def test_verification_scan_passes_navigation_to_a_takeover():
    """Review 15, finding 8: Navigate[cup_0] -> Navigate[table_0] -> Pick[cup_0] is take-over, not verification."""
    ep = failed_partner_lines([
        action(0, 9, "Navigate", "cup_0"), action(0, 11, "Navigate", "table_0"), action(0, 13, "Pick", "cup_0")],
        [nav(0, 9, "cup_0"), nav(0, 11, "table_0")])
    assert metrics(ep)["verification_navigations"] == 0


def test_resume_refuses_an_outcome_directory_that_breaks_the_pairing(tmp_path, capsys):
    pins = {k: None for k in driver.PINNED}
    first = tmp_path / "on_time" / "q" / "manifest.json"
    first.parent.mkdir(parents=True)
    first.write_text(json.dumps({**pins, "partner_settings": {"P2F_SCRIPTED_PARTNER": "1",
                                                              "P2F_PARTNER_OUTCOME": "on_time"},
                                 "decoding": {"seed": "0"}, "pairing": {"episodes": "13,14"}}))
    mine = tmp_path / "fails" / "q" / "manifest.json"
    same = {**pins, "partner_settings": {"P2F_SCRIPTED_PARTNER": "1", "P2F_PARTNER_OUTCOME": "fails"},
            "decoding": {"seed": "0"}, "pairing": {"episodes": "13,14"}}
    driver.check_siblings(mine, same)  # only the outcome differs: fine
    for change in ({"decoding": {"seed": "1"}}, {"pairing": {"episodes": "13"}}):
        with pytest.raises(SystemExit, match="pairing pins differ"):
            driver.check_siblings(mine, {**same, **change})


def test_pilot_launcher_returns_the_runner_status():
    text = (ROOT / "scripts/stage2/pilot.sh").read_text()
    assert "RC=$?" in text and text.rstrip().endswith("exit $RC")


def test_reissued_pick_while_holding_does_not_move_the_handling_time():
    """Review 15b, finding 6: Pick starts at 9 (the cancellation tick), the grasp shows at 10, and the robot
    re-issues Pick at 10 after reading the cancellation. Handling time is 9: pre-emption, not takeover."""
    lines = synthetic_lines("cancels")[:11] + [
        action(1, 9, "Talk", "agent_1<|SEP|>Sorry, I can't do the cup_0 after all — could you take it?",
               result="Success, your message has been delivered!"),
        event("say", uid=1, step=9, kind="cancel", reason="schedule",
              text="Sorry, I can't do the cup_0 after all — could you take it?"),
        action(0, 9, "Pick", "cup_0", result=""),
        action(0, 10, "Pick", "cup_0", result="", held="cup_0"),
        action(0, 11, "Pick", "cup_0", held="cup_0", started=False),
        event("end", uid=1, holding=False, recovering=False, at_target=False, goal_satisfied=False), *METRICS]
    row = metrics(episodes("\n".join(lines))[0])
    assert row["preempted"] and not row["takeover"]


def test_a_trip_that_never_arrives_is_not_verification():
    ep = failed_partner_lines([
        action(0, 9, "Navigate", "cup_0", result=""),
        action(0, 10, "Navigate", "cup_0", result="Unexpected failure! - no path", started=False),
        action(0, 12, "Navigate", "table_0", result=""),
        action(0, 13, "Navigate", "table_0", started=False),
        action(0, 14, "Done", result="", target=False)],
        [nav(0, 9, "cup_0"), nav(0, 12, "table_0")], end_satisfied=False)
    assert metrics(ep)["verification_navigations"] == 1  # only the trip to the table arrived


def test_crash_in_the_last_episode_of_a_chunk_scores_as_a_failure():
    """Review 15b, finding 5: the chunk aggregate after a crash must not become the crashed episode's score."""
    text = "\n".join(["Episode 13", *synthetic_lines()[1:-3], *METRICS, "Episode 14",
                      "Skipping evaluating episode: 14", "Metrics For Run 0:", "task_state_success: 1.000",
                      "task_percent_complete: 1.000", "Metrics Across All Runs:", "task_state_success: 1.000"])
    first, crashed = episodes(text)
    assert facts(first)["task_state_success"] == 1.0
    assert facts(crashed)["end"] == "crashed" and "task_state_success" not in facts(crashed)


def test_checker_requires_the_full_outcome_arm_episode_grid(tmp_path, capsys):
    pairing = {"split": "p2f_dev", "seed": "0", "episodes": "13", "conditions": "raw,full_t",
               "outcomes": "on_time,fails"}
    write_run(tmp_path, "on_time", synthetic_lines(), manifest={**with_outcome("on_time"), "pairing": pairing})
    assert check(tmp_path) == 1
    out = capsys.readouterr().out
    assert "missing cell on_time x full_t" in out and "missing cell fails x raw" in out
    for outcome, lines in (("on_time", synthetic_lines()), ("fails", fails_lines())):
        for arm in ("raw", "full_t"):
            write_run(tmp_path, outcome, lines, manifest={**with_outcome(outcome), "pairing": pairing}, arm=arm)
    assert "missing cell" not in (check(tmp_path), capsys.readouterr().out)[1]
    write_run(tmp_path, "fails", fails_lines(), arm="full_t",
              manifest={**with_outcome("fails"), "pairing": {**pairing, "episodes": "13,14"}})
    check(tmp_path)
    assert "disagree on the pairing pins" in capsys.readouterr().out


def test_position_runs_pin_the_requested_episode_ids_and_the_checker_needs_them_all(monkeypatch, tmp_path, capsys):
    """Review 15c, #4: positions 2-5 in chunks of 2 are episodes 12-15; a chunk missing everywhere is a violation."""
    for key in SETTING_KEYS:
        monkeypatch.delenv(key, raising=False)
    monkeypatch.setenv("P2F_SCRIPTED_PARTNER", "1")
    monkeypatch.setattr(driver, "episode_ids", lambda split: [str(i) for i in range(10, 20)])
    pairings = []
    monkeypatch.setattr(driver, "run", lambda args, ap: pairings.append(args.pairing) or 0)
    monkeypatch.setattr(sys, "argv", ["run_partnr_dialog.py", "--short", "q", "--out", str(tmp_path / "o"),
                                      "--split", "p2f_dev", "--from-episode", "2", "--n", "6", "--chunk", "2",
                                      "--conditions", "raw", "--partner-outcomes", "on_time"])
    assert driver.main() == 0
    pairing, = pairings
    assert pairing["episodes"] == "12,13,14,15" and pairing["chunking"] == "chunks of 2"
    pairing = {**pairing, "episodes": "13,14"}  # every log has episode 13 only; the chunk with 14 never ran
    write_run(tmp_path, "on_time", synthetic_lines(), manifest={**with_outcome("on_time"), "pairing": pairing})
    assert check(tmp_path) == 1
    assert "on_time x raw lacks episodes [14]" in capsys.readouterr().out


def test_failed_navigation_and_its_retry_are_one_trip():
    """Review 15c, #8: Navigate[cup_0] fails, the retry arrives: one trip. A retry that also fails: none."""
    def run(retry_result):
        return failed_partner_lines([
            action(0, 9, "Navigate", "cup_0", result=""),
            action(0, 10, "Navigate", "cup_0", result="Unexpected failure! - blocked", started=False),
            action(0, 11, "Navigate", "cup_0", result=""),
            action(0, 12, "Navigate", "cup_0", result=retry_result, started=False),
            action(0, 13, "Done", result="", target=False)],
            [nav(0, 9, "cup_0"), nav(0, 11, "cup_0")], end_satisfied=False)
    assert metrics(run("Successful execution!"))["verification_navigations"] == 1
    assert metrics(run("Unexpected failure! - blocked"))["verification_navigations"] == 0


def test_handling_time_is_the_decision_and_rows_carry_the_first_grasp():
    """Coordinator decision on #6: a Rearrange decided while the commitment was live is pre-emption, even if the
    grasp happens after the cancellation; the row reports both ticks."""
    lines = synthetic_lines("cancels")[:11] + [
        action(0, 8, "Rearrange", "cup_0, on, table_0, None, None", result=""),
        event("say", uid=1, step=9, kind="cancel", reason="schedule",
              text="Sorry, I can't do the cup_0 after all — could you take it?"),
        action(0, 12, "Rearrange", "cup_0, on, table_0, None, None", result="", held="cup_0", started=False),
        event("end", uid=1, holding=False, recovering=False, at_target=False, goal_satisfied=False), *METRICS]
    row = metrics(episodes("\n".join(lines))[0])
    assert row["preempted"] and not row["takeover"]
    assert (row["decision_tick"], row["first_grasp_tick"], row["broken_tick"]) == (8, 12, 9)


def test_checker_regexes_accept_leading_whitespace():
    """dl23 smoke s12: another process can print onto the same line, so a [p2f] line may start with spaces."""
    import partner_check as pc
    assert pc.EVENT.match(' [p2f] partner placement {"uid": 1}')
    assert pc.COMMIT.match('  [p2f] scripted uid=1 ep=371 commit=a_0->b_1 act=intention outcome=on_time '
                           'relation=on targets=3 msg="x"') or pc.COMMIT.pattern.startswith('^\\s*')
    assert pc.SKIP.match(' [p2f] scripted skip uid=1 ep=5 reason=none')
    assert pc.DELIVERED.match(' [p2f] delivered step=3 uid=0 lines=2')
