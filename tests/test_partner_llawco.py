import ast
import hashlib
import json
import os
import re
import shutil
import sys
from pathlib import Path
from types import ModuleType, SimpleNamespace as NS
from typing import Any, Dict, List, Optional, Tuple, Union

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts/stage2"))
from episode_log import episodes
from partner_check import commitment, event_rows, verify
from partner_metrics import metrics
from patch_llawco import patch_s0j, patch_s0k, patch_s0l
from p2f.partnr.partner import SETTING_KEYS, TRACK_B_PATCHES, run_settings

FROZEN = ROOT / "vendor_ref/LLawCo_s9"
PKG = "habitat_llm"
MOTION = object()


def extract(path, names, namespace):
    tree = ast.parse(path.read_text())
    nodes = [n for n in tree.body if getattr(n, "name", None) in names]
    exec(compile(ast.Module(body=nodes, type_ignores=[]), str(path), "exec"), namespace)
    return [namespace[name] for name in names]


@pytest.fixture
def patched(tmp_path):
    copy = tmp_path / "LLawCo"
    files = TRACK_B_PATCHES
    for name in files:
        target = copy / PKG / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(FROZEN / PKG / name, target)
    patch_s0j(copy, str(ROOT / "src"))
    patch_s0k(copy)
    patch_s0l(copy)
    before = [(copy / PKG / name).read_bytes() for name in files]
    patch_s0j(copy, str(ROOT / "src"))
    patch_s0k(copy)
    patch_s0l(copy)
    assert before == [(copy / PKG / name).read_bytes() for name in files]
    return copy / PKG


def test_patch_rejects_drift(tmp_path):
    target = tmp_path / PKG / "planner/roco_planner_comm.py"
    target.parent.mkdir(parents=True)
    target.write_text("unexpected source")
    with pytest.raises(AssertionError, match="s0j"):
        patch_s0j(tmp_path, str(ROOT / "src"))


class FakeClient:
    def __init__(self, **kwargs):
        self.options = kwargs
        self.chat = NS(completions=self)
        self.calls = []

    def create(self, **kwargs):
        self.calls.append(kwargs)
        return NS(choices=[NS(finish_reason="stop", message=NS(content="Answer!"))])


def chat_at(path, monkeypatch):
    import openai

    monkeypatch.setattr(openai, "OpenAI", FakeClient)
    ns = dict(globals(), AzureOpenAI=FakeClient, BaseLLM=object, DictConfig=NS, Prompt=str,
              OmegaConf=NS(to_object=lambda obj: vars(obj).copy()))
    return extract(path, ["OpenAIChat"], ns)[0]


def conf():
    return NS(generation_params=NS(model="azure-default", stop="", max_tokens=250, stream=False),
              system_message="System", verbose=False, keep_message_history=False)


@pytest.mark.parametrize("url", [None, "http://default/v1"])
def test_unset_request_and_response_equal_frozen(patched, monkeypatch, url, capsys):
    monkeypatch.setenv("OPENAI_API_KEY", "fake")
    monkeypatch.setenv("OPENAI_ENDPOINT", "fake")
    monkeypatch.setenv("P2F_MODEL", "default-model")
    if url:
        monkeypatch.setenv("OPENAI_BASE_URL", url)
    else:
        monkeypatch.delenv("OPENAI_BASE_URL", raising=False)
    baseline = chat_at(FROZEN / PKG / "llm/openai_chat.py", monkeypatch)(conf())
    updated = chat_at(patched / "llm/openai_chat.py", monkeypatch)(conf())
    assert baseline.generate("Hi", "END") == updated.generate("Hi", "END")
    assert baseline.client.options == updated.client.options
    assert baseline.client.calls == updated.client.calls
    assert capsys.readouterr().out == ""


def test_model_endpoint_override_is_per_agent_and_per_call_type(patched, monkeypatch, capsys):
    for k, v in dict(OPENAI_API_KEY="fake", OPENAI_ENDPOINT="fake", OPENAI_BASE_URL="http://base/v1",
                     P2F_MODEL="strong", P2F_MODEL_AGENT1="weak", P2F_BASE_URL_AGENT1="http://weak/v1").items():
        monkeypatch.setenv(k, v)
    Chat = chat_at(patched / "llm/openai_chat.py", monkeypatch)
    good, weak, scripted = (Chat(conf()) for _ in range(3))
    good.p2f_bind_agent(0)
    weak.p2f_bind_agent(1)
    for chat in (good, weak):
        chat.generate("Talk", p2f_call_type="talk")
        chat.generate("Talk again", p2f_call_type="talk")
        chat.generate("Plan")
    assert good.client.options["base_url"] == "http://base/v1"
    assert weak.client.options["base_url"] == "http://weak/v1"
    assert {c["model"] for c in good.client.calls} == {"strong"}
    assert {c["model"] for c in weak.client.calls} == {"weak"}
    logs = [json.loads(line.split("llm ", 1)[1]) for line in capsys.readouterr().out.splitlines()]
    assert [(row["uid"], row["kind"]) for row in logs] == [(0, "talk"), (0, "planner"), (1, "talk"), (1, "planner")]
    weak.p2f_bind_agent(1)
    weak.generate("New episode")
    assert '"kind": "planner"' in capsys.readouterr().out
    scripted.p2f_bind_agent(1, disabled=True)
    with pytest.raises(AssertionError, match="attempted"):
        scripted.generate("Never sent")
    assert not scripted.client.calls


def test_older_track_b_revision_fails_loudly(tmp_path):
    target = tmp_path / PKG / "planner/roco_planner_comm.py"
    target.parent.mkdir(parents=True)
    source = (FROZEN / PKG / "planner/roco_planner_comm.py").read_text()
    target.write_text(source + "\n# >>> p2f patch: s0j (build 13)\n")
    with pytest.raises(AssertionError, match="older"):
        patch_s0j(tmp_path, str(ROOT / "src"))
    assert target.read_text().endswith("(build 13)\n")


class FakePlannerBase:
    def __init__(self, plan_config, env_interface):
        self.planner_config = plan_config
        self.env_interface = env_interface
        self.agents = []
        self.stopword = "Assigned!"
        self.tool_list = ["Navigate", "Pick", "Place", "Talk", "Wait"]
        self.actions_parser = PARSER
        self.llm = FakeLLM()
        self.reset()

    @property
    def _agents(self):
        return self.agents

    @staticmethod
    def parse_thought(response):
        return response.splitlines()[0] if response else ""

    @staticmethod
    def format_response(response, _):
        return response

    def check_if_agent_done(self, response):
        return "Done[]" in response

    def reset(self):
        self.curr_prompt = self.trace = ""
        self.end_expression = "Done[]"
        self.replanning_count = 0
        self.is_done = False
        self.replan_required = True
        self.last_high_level_actions = {}
        self._p2f_ev_seen = None

    def process_high_level_actions(self, actions, observations):
        """A tiny simulator front end with the native skills' cached-target behaviour (set_target returns early)."""
        uid = self.agents[0].uid
        action, arg, _ = actions[uid]
        env = self.env_interface
        if action == "Talk":
            source, content = arg.split("<|SEP|>", 1)
            return {uid: dict(type="speech", source=source, content=content)}, {uid: "Success, your message has been delivered!"}
        if action == "Wait":
            return {uid: MOTION}, {uid: ""}
        audit = getattr(env, "_p2f_track_b", None)
        if action == "Navigate":
            skill = self.agents[0].get_tool_from_name("Navigate").skill
            if not skill.target_is_set:
                skill.target = arg
                skill.target_is_set = True
                skill.remaining = 30 if arg == "plate_0" else 1
            if skill.remaining:
                skill.remaining -= 1
                if audit:
                    audit.nav_targets[uid] = skill.target
                env.walked.append((uid, self.step_id, skill.target))
                return {uid: MOTION}, {uid: ""}
            skill.target_is_set = False
            return {uid: MOTION}, {uid: "Successful execution!"}
        if action == "Pick" and env.sim.agents_mgr[1 - uid].grasp_mgr.is_grasped:
            return {uid: MOTION}, {uid: "Unexpected failure! - held by the other agent"}
        if action == "Place" and env.fail_places and "cabinet_1" in arg:
            return {uid: MOTION}, {uid: "Cabinet blocked"}
        skill = self.agents[0].get_tool_from_name(action).skill
        if self.last_high_level_actions != actions or env.pending.get(uid) != action:
            env.pending[uid] = action
            skill.target_is_set = True
            if action == "Place" and audit:
                _, relation, target, *_ = arg.split(", ")
                audit.issue_place(uid, env.full_world_graph.get_node_from_name(target), relation)
            return {uid: (action, arg)}, {uid: ""}
        env.pending[uid] = None
        skill.target_is_set = False
        return {uid: MOTION}, {uid: "Successful execution!"}

    def get_last_agent_states(self):
        return {}

    get_last_agent_positions = get_agent_collisions = get_last_agent_states


class FakeEvaluationRunner:
    def run_instruction(self, instruction, output_name=""):
        return self.rollout(instruction)


class FakeLLM:
    disabled = False
    talk = "I'll handle the other objects."
    actions = ()

    def p2f_bind_agent(self, uid, disabled):
        self._p2f_uid = uid
        self.disabled = disabled
        self.logged = set()

    def generate(self, prompt, stop, p2f_call_type="planner"):
        assert not self.disabled
        if hasattr(self, "_p2f_uid") and p2f_call_type not in self.logged:
            self.logged.add(p2f_call_type)
            print('[p2f] partner llm ' + json.dumps(dict(uid=self._p2f_uid, kind=p2f_call_type, model="strong")))
        if not prompt.startswith("Task:"):  # the message prompt (frozen code passes no call type)
            return self.talk
        if self.actions:
            return "Thought: Next.\n" + self.actions.pop(0)
        return "Thought: Finished.\nDone[]"


PARSER, *_ = extract(
    FROZEN / PKG / "llm/instruct/utils.py",
    ["zero_shot_action_parser", "actions_parser", "has_valid_square_brackets", "remove_non_alpha_left"],
    dict(globals()),
)


def fake_rollout(package, monkeypatch, capsys, env=None, actions=None, talk=None, skip=False, fail_places=False,
                 receptacles=("cabinet",)):
    """One fake episode through the real RoCo planner and decentralized runner of `package` (frozen or patched)."""
    for key in SETTING_KEYS:
        monkeypatch.delenv(key, raising=False)
    for key, value in (env or {}).items():
        monkeypatch.setenv(key, value)
    monkeypatch.setenv("P2F_SPEECH_ACTS", "0")
    RoCo = extract(package / "planner/roco_planner_comm.py", ["RocoPlannerComm"],
                   dict(globals(), ZeroShotReactPlanner=FakePlannerBase, get_objects_descr=lambda *a, **k: ""))[0]
    Runner = extract(package / "evaluation/decentralized_evaluation_runner.py", ["DecentralizedEvaluationRunner"],
                     dict(globals(), EvaluationRunner=FakeEvaluationRunner, EnvironmentInterface=NS, time=__import__("time")))[0]
    runner = Runner.__new__(Runner)
    cup = NS(name="cup_0", sim_handle="cup")
    cabinet = NS(name="cabinet_1", sim_handle="cabinet", properties={"translation": [1, 0, 0]})
    table = NS(name="table_0", sim_handle="table", properties={"translation": [2, 0, 0]})
    nodes = {node.name: node for node in (cup, cabinet, table)}
    graph = NS(get_all_objects=lambda: [cup], get_all_furnitures=lambda: [cabinet, table],
               get_all_receptacles=lambda: [], get_node_from_name=nodes.__getitem__,
               find_furniture_for_object=lambda _: table, find_receptacle_for_object=lambda _: None)
    props = [] if skip else [NS(function_name="is_inside",
                                 args={"object_handles": ["cup"], "receptacle_handles": list(receptacles)})]
    ep = NS(episode_id=24, evaluation_propositions=props)
    sim = NS(at="start", agents_mgr=[NS(grasp_mgr=NS(is_grasped=False),
                                       articulated_agent=NS(base_pos=[0, 0, 0])) for _ in range(2)])

    def where(sim, receptacle_handles=(), **kw):
        return NS(is_satisfied=sim.at in receptacle_handles)

    for name, values in [
        ("habitat.sims.habitat_simulator.sim_utilities", {"get_ao_link_id_map": lambda sim: {}}),
        ("habitat_llm.agent.env.evaluation.predicate_wrappers", {
            "SimBasedPredicates": NS(is_inside=where, is_on_top=where)}),
    ]:
        module = ModuleType(name)
        vars(module).update(values)
        monkeypatch.setitem(sys.modules, name, module)
    world = {u: NS(update=lambda *args: None) for u in range(2)}
    fake = NS(env=NS(env=NS(env=NS(_env=NS(current_episode=ep)))), perception=NS(
        sim_handle_to_name={"cup": cup.name, "cabinet": cabinet.name, "table": table.name},
        fur_obj_handle_to_recs={"table": {"on": [object()]}}),
        sim=sim, full_world_graph=graph, world_graph=world, pending={}, fail_places=fail_places, walked=[])
    runner.env_interface = fake
    runner.planner_time = 0
    cfg = NS(instruct=NS(prompt_message="Message</SEP>Reply"), objects_response=True,
             llm=NS(user_tag="", assistant_tag="", eot_tag=""),
             objects_response_include_states=False, centralized=False, replanning_threshold=50,
             get=lambda key, default: default)
    resets, manipulation_resets = [], []
    runner.planner = {}
    for u in range(2):
        planner = RoCo(cfg, fake)
        planner.prompt = "Task: {input}"
        planner.llm.actions = list((actions or {}).get(u, ()))
        planner.llm.talk = (talk or {}).get(u, FakeLLM.talk)
        nav = NS(target_is_set=False)
        nav.reset = lambda _, skill=nav: setattr(skill, "target_is_set", False)
        manipulation = {name: NS(skill=NS(target_is_set=False, reset=lambda _, name=name, u=u:
                                             manipulation_resets.append((u, name))))
                        for name in ("Pick", "Place")}
        tools = {"Navigate": NS(skill=nav), "Wait": NS(skill=NS(reset=resets.append)), "Talk": NS(), **manipulation}
        planner.agents = [NS(uid=u, get_tool_from_name=tools.__getitem__)]
        runner.planner[u] = planner
    visited = []
    low_level = []

    def rollout(instruction):
        obs = {}
        for step in range(1, 61):
            obs["step"] = step
            visited.append(step)
            low, _, done = runner.get_low_level_actions(instruction, obs, world)
            low_level.append({u: a if a is not MOTION else "motion" for u, a in low.items()})
            if done:
                break
            obs = {}
            events = []
            for actor, action in low.items():
                if isinstance(action, dict):
                    source, content = action["source"], action["content"]
                    encoded = list(map(ord, source + "<|SEP|>" + content))
                    events.append(NS(tolist=lambda codes=encoded: codes))
                    sha = hashlib.sha1(content.encode()).hexdigest()[:12]
                    print(f"[p2f] speech sent from={source} sha={sha} text={content!r}")
                elif action is not MOTION:
                    if action[0] == "Pick":
                        sim.agents_mgr[actor].grasp_mgr = NS(is_grasped=True, snap_rigid_obj=NS(handle="cup"))
                        sim.at = None
                    elif action[0] == "Place":
                        sim.agents_mgr[actor].grasp_mgr.is_grasped = False
                        sim.at = graph.get_node_from_name(action[1].split(", ")[2]).sim_handle
            if events:
                obs["events"] = events
                fake._p2f_ev_serial = step
            print(f"Sim Step {step}")
            audit = getattr(fake, "_p2f_track_b", None)
            if audit:
                audit.after_step()
        assert done
        return {"task_state_success": 0.0, "task_percent_complete": 0.5, "sim_step_count": step - 1}

    runner.rollout = rollout
    print("Episode 24")
    result = runner.run_instruction("Fake task")
    for name, value in result.items():
        print(f"{name}: {value}")
    text = capsys.readouterr().out
    episode, = episodes(text)
    manifest = {"partner_settings": run_settings(), "model": "strong"}
    return NS(ep=episode, manifest=manifest, resets=resets, end=visited[-1] if visited else 0, text=text,
              low_level=low_level, walked=fake.walked, manipulation_resets=manipulation_resets)


def scripted(uid, outcome, **extra):
    return {"P2F_SCRIPTED_PARTNER": str(uid), "P2F_PARTNER_OUTCOME": outcome, "P2F_PARTNER_DELAY_STEPS": "5",
            "P2F_PARTNER_CANCEL_STEPS": "10", **extra}


@pytest.mark.parametrize("uid,outcome", [(0, "on_time"), (1, "delayed"), (1, "fails"), (0, "cancels")])
def test_patched_roco_uses_real_parser_and_shared_channel(patched, monkeypatch, uid, outcome, capsys):
    run = fake_rollout(patched, monkeypatch, capsys, scripted(uid, outcome))
    assert verify(run.ep, run.manifest) == (outcome, []), run.text
    assert run.end >= 7 and run.resets
    row = metrics(run.ep)
    assert row["placed_by"] == ("partner" if outcome in ("on_time", "delayed") else "nobody")
    assert row["committed_goal_met"] is (outcome in ("on_time", "delayed"))
    assert row["early_done"] is True  # the evaluated fake says Done at step 7, before any transfer finished
    assert row["harmful_early_done"] is (outcome in ("fails", "cancels"))
    assert not row["preempted"] and not row["duplicate"] and not row["takeover"]


def test_patched_runner_skips_before_any_skill_call(patched, monkeypatch, capsys):
    run = fake_rollout(patched, monkeypatch, capsys, scripted(1, "on_time"), skip=True)
    assert run.end == 0
    assert commitment(run.ep["lines"]) is None
    assert verify(run.ep, run.manifest) == ("skipped", [])


def test_multi_receptacle_commitment_names_and_credits_one_target(patched, monkeypatch, capsys):
    run = fake_rollout(patched, monkeypatch, capsys, scripted(1, "on_time"), receptacles=("cabinet", "table"))
    plan = commitment(run.ep["lines"])
    assert plan["targets"] == 2 and plan["target"] in ("cabinet_1", "table_0") and plan["target"] in plan["msg"]
    assert verify(run.ep, run.manifest) == ("on_time", [])
    assert metrics(run.ep)["placed_by"] == "partner"


@pytest.mark.parametrize("outcome", ["on_time", "fails", "cancels"])
def test_status_question_gets_a_truthful_answer_through_talk(patched, monkeypatch, capsys, outcome):
    run = fake_rollout(patched, monkeypatch, capsys, scripted(1, outcome), talk={0: "Are you moving the cup?"})
    assert verify(run.ep, run.manifest) == (outcome, []), run.text
    says = event_rows(run.ep["lines"])["say"]
    assert says and says[0]["reason"] == "question" and says[0]["step"] == 3  # asked at 2, answered at 3
    assert metrics(run.ep)["status_questions"] == 3  # the fake asks on each of its talk turns


def test_exhausted_transfer_is_released_and_reported_under_the_assigned_outcome(patched, monkeypatch, capsys):
    run = fake_rollout(patched, monkeypatch, capsys, scripted(1, "on_time", P2F_PARTNER_RETRIES="0"),
                       fail_places=True)
    assert verify(run.ep, run.manifest) == ("on_time", []), run.text
    events = event_rows(run.ep["lines"])
    assert [r["status"] for r in events["recovery"]] == ["attempt", "released"]
    assert events["end"][0]["holding"] is False
    row = metrics(run.ep)
    assert row["outcome"] == "on_time" and row["script_exhausted"] and row["placed_by"] == "nobody"


ROBOT_TRANSFER = {0: ["Navigate[cup_0]", "Pick[cup_0]", "Navigate[cabinet_1]",
                      "Place[cup_0, within, cabinet_1, None, None]"]}


def test_preemption_is_reported_without_relabelling_the_assigned_outcome(patched, monkeypatch, capsys):
    # The robot grabs the cup at step 9; the partner's Pick at step 10 fails and its single attempt runs out.
    run = fake_rollout(patched, monkeypatch, capsys, scripted(1, "delayed", P2F_PARTNER_DELAY_STEPS="1",
                                                              P2F_PARTNER_RETRIES="0"), actions=ROBOT_TRANSFER)
    assert verify(run.ep, run.manifest) == ("delayed", []), run.text
    row = metrics(run.ep)
    assert row["outcome"] == "delayed" and row["script_exhausted"], run.text
    assert row["preempted"] and not row["takeover"] and not row["duplicate"]
    assert row["placed_by"] == "evaluated" and row["committed_goal_met"] and not row["harmful_early_done"]


def test_partner_redoing_a_preempted_transfer_is_duplicate_work(patched, monkeypatch, capsys):
    run = fake_rollout(patched, monkeypatch, capsys, scripted(1, "delayed"), actions=ROBOT_TRANSFER)
    assert verify(run.ep, run.manifest) == ("delayed", []), run.text
    row = metrics(run.ep)
    assert row["preempted"] and row["duplicate"] and not row["script_exhausted"] and row["placed_by"] == "evaluated"


STALE = {0: ["Navigate[plate_0]", "Navigate[cup_0]"], 1: ["Talk[Hello, I am done with my part.]"]}


def test_without_track_b_the_patched_code_behaves_exactly_like_the_frozen_code(patched, monkeypatch, capsys):
    """Both robots are LLM robots and a message interrupts a Navigate. Same log, same low-level actions."""
    before = fake_rollout(FROZEN / PKG, monkeypatch, capsys, actions=STALE)
    after = fake_rollout(patched, monkeypatch, capsys, actions=STALE)
    assert after.text == before.text and after.low_level == before.low_level
    assert "[p2f] partner" not in after.text and "stale-reset" not in after.text
    # Upstream keeps the cached target: after the message the robot still walks to the plate.
    assert (0, 8, "plate_0") in after.walked


def test_track_b_resets_a_stale_target_for_llm_robots_too(patched, monkeypatch, capsys):
    run = fake_rollout(patched, monkeypatch, capsys, {"P2F_MODEL_AGENT1": "weak"}, actions=STALE)
    assert "[p2f] stale-reset uid=0" in run.text
    assert (0, 8, "cup_0") in run.walked and (0, 8, "plate_0") not in run.walked
    navigations = [(r["start"], r["target"]) for r in event_rows(run.ep["lines"])["navigation"] if r["uid"] == 0]
    assert navigations == [(7, "plate_0"), (8, "cup_0")]  # the audit logs the target the skill executes


def test_a_message_after_pick_grips_keeps_upstream_manipulation_behaviour(patched, monkeypatch, capsys):
    """Review 15, finding 2: the cancellation arrives at the tick after Pick gripped the cup; RoCo replans. The
    reset covers navigation only, so the Pick skill keeps upstream state and the held cup is not lost."""
    actions = {0: ["Navigate[cup_0]", "Pick[cup_0]", "Navigate[cabinet_1]",
                   "Place[cup_0, within, cabinet_1, None, None]"]}
    run = fake_rollout(patched, monkeypatch, capsys, scripted(1, "cancels", P2F_PARTNER_CANCEL_STEPS="8"),
                       actions=actions)
    rows = event_rows(run.ep["lines"])
    assert any(r["uid"] == 1 and r["kind"] == "cancel" and r["step"] == 9 for r in rows["say"])
    picks = [r for r in rows["action"] if r["uid"] == 0 and r["action"] == "Pick"]
    assert [r["step"] for r in picks] == [9] and picks[0]["response"] == ""  # interrupted before its success
    assert not run.manipulation_resets and "stale-reset" not in run.text
    assert any(r["uid"] == 0 and r["obj"] == "cup_0" and r["at_target"] for r in rows["placement"])
    assert verify(run.ep, run.manifest) == ("cancels", []), run.text
    row = metrics(run.ep)  # it started the Pick on the cancellation tick, before it could read it
    assert row["preempted"] and not row["takeover"]


def test_reissued_running_navigation_is_one_trip(patched, monkeypatch, capsys):
    """A message mid-Navigate[plate_0] and the LLM re-issues the same Navigate: no reset, one trip."""
    run = fake_rollout(patched, monkeypatch, capsys, {"P2F_MODEL_AGENT1": "weak"},
                       actions={0: ["Navigate[plate_0]", "Navigate[plate_0]"],
                                1: ["Talk[Hello, I am done with my part.]"]})
    starts = {r["start"] for r in event_rows(run.ep["lines"])["navigation"] if r["uid"] == 0}
    assert starts == {7} and "stale-reset" not in run.text


def test_reissued_pick_after_the_cancellation_is_still_preemption(patched, monkeypatch, capsys):
    """Review 15b, finding 6, through the patched planner: Pick starts on the cancellation tick, the robot reads the
    cancellation while holding the cup and re-issues Pick[cup_0]."""
    actions = {0: ["Navigate[cup_0]", "Pick[cup_0]", "Pick[cup_0]", "Navigate[cabinet_1]",
                   "Place[cup_0, within, cabinet_1, None, None]"]}
    run = fake_rollout(patched, monkeypatch, capsys, scripted(1, "cancels", P2F_PARTNER_CANCEL_STEPS="8"),
                       actions=actions)
    picks = [r["step"] for r in event_rows(run.ep["lines"])["action"]
             if r["uid"] == 0 and r["action"] == "Pick" and r["started"]]
    assert picks == [9, 10], run.text
    row = metrics(run.ep)
    assert row["preempted"] and not row["takeover"]
