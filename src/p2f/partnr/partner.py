"""Track B policy and log contract. Imports without Habitat (including under Python 3.9)."""
from __future__ import annotations

import hashlib
import json
import math
import os
import random
import re
from dataclasses import dataclass

RELATIONS = {"is_on_top": ("on", "on"), "is_inside": ("in", "within")}
PREP = {relation: prep for prep, relation in RELATIONS.values()}
# Paired design (audit B4): every episode runs under every outcome; partner_metrics.py reweights to a failure mix.
OUTCOMES = ("on_time", "delayed", "fails", "cancels")
TEMPLATES = {
    "intention": (
        "I'll put the {obj} {prep} the {target}.",
        "I plan to place the {obj} {prep} the {target}.",
        "I'm going to move the {obj} and put it {prep} the {target}.",
    ),
    "report": (
        "I put the {obj} {prep} the {target}.",
        "I've placed the {obj} {prep} the {target}.",
        "I moved the {obj}, and it's now {prep} the {target}.",
    ),
    "prediction": (
        "I expect the {obj} will end up {prep} the {target}.",
        "The {obj} will probably be {prep} the {target} soon.",
        "My prediction is that the {obj} will be {prep} the {target}.",
    ),
}
CANCEL = "Sorry, I can't do the {obj} after all — could you take it?"
# Truthful answers to a status question about the committed object (audit B6).
ANSWERS = {
    "on_it": "I'm on it, the {obj} will be {prep} the {target} soon.",
    "done": "Done, the {obj} is {prep} the {target}.",
    "failed": "Sorry, I couldn't do the {obj}.",
    "cancelled": "As I said, I can't do the {obj} — could you take it?",
}
AGENT_OVERRIDE_KEYS = ("P2F_MODEL_AGENT0", "P2F_MODEL_AGENT1", "P2F_BASE_URL_AGENT0", "P2F_BASE_URL_AGENT1")
SETTING_KEYS = (
    "P2F_SCRIPTED_PARTNER", "P2F_PARTNER_OUTCOME", "P2F_PARTNER_ACT",
    "P2F_PARTNER_DELAY_STEPS", "P2F_PARTNER_CANCEL_STEPS", "P2F_PARTNER_RETRIES", *AGENT_OVERRIDE_KEYS,
)
# Versioned markers: a checkout with an older Track B patch fails the driver's check instead of running stale code.
TRACK_B_PATCHES = {
    "planner/roco_planner_comm.py": ("s0j2", "s0k2", "s0l3"),
    "evaluation/decentralized_evaluation_runner.py": ("s0j2",),
    "evaluation/evaluation_runner.py": ("s0l3",),
    "llm/openai_chat.py": ("s0k2",),
    "tools/motor_skills/nav/oracle_nav_skill.py": ("s0l3",),
    "tools/motor_skills/place/oracle_place_skill.py": ("s0l3",),
}
FIRST_MOTION = 7  # the first planner tick after the six discussion turns


def run_settings(env=os.environ):
    """Manifest pins: none unless Track B is active (an inherited P2F_PARTNER_OUTCOME alone adds nothing)."""
    keys = SETTING_KEYS if env.get("P2F_SCRIPTED_PARTNER") else AGENT_OVERRIDE_KEYS
    return {key: env[key] for key in keys if env.get(key)}


def rng_for(episode, seed, purpose):
    key = f"{seed}:{episode}:{purpose}".encode()
    return random.Random(int.from_bytes(hashlib.sha256(key).digest(), "big"))


@dataclass(frozen=True)
class Settings:
    uid: int
    seed: int = 0
    outcome: str = "on_time"
    act: str = "intention"
    delay: int = 25
    cancel_delay: int = 12
    retries: int = 2

    @classmethod
    def from_env(cls, env=os.environ):
        if env.get("P2F_PARTNER_FAIL_P"):
            raise ValueError("P2F_PARTNER_FAIL_P was removed (audit B4): run every outcome with --partner-outcomes "
                             "and reweight with partner_metrics.py --mix")
        uid = int(env["P2F_SCRIPTED_PARTNER"])
        if uid not in (0, 1):
            raise ValueError("P2F_SCRIPTED_PARTNER must be 0 or 1")
        settings = cls(
            uid, int(env.get("P2F_SEED") or 0), env.get("P2F_PARTNER_OUTCOME") or "on_time",
            env.get("P2F_PARTNER_ACT") or "intention",
            int(env.get("P2F_PARTNER_DELAY_STEPS") or 25),
            int(env.get("P2F_PARTNER_CANCEL_STEPS") or 12),
            int(env.get("P2F_PARTNER_RETRIES") or 2),
        )
        if settings.outcome not in OUTCOMES:
            raise ValueError(f"P2F_PARTNER_OUTCOME must be one of {', '.join(OUTCOMES)}")
        if settings.act not in TEMPLATES:
            raise ValueError("P2F_PARTNER_ACT must be intention, report, or prediction")
        if settings.delay < 0 or settings.cancel_delay < 1 or settings.retries < 0:
            raise ValueError("Partner delay/retries must be nonnegative and cancellation delay at least one")
        return settings


@dataclass(frozen=True, order=True)
class Goal:
    """The committed transfer: obj -> target, ONE of the proposition's acceptable receptacles."""
    obj: str
    target: str
    predicate: str
    object_handle: str
    target_handle: str
    receptacle_handles: tuple = ()  # the proposition's handles, for Habitat's goal predicate
    options: int = 1  # acceptable furniture targets

    @property
    def relation(self):
        return RELATIONS[self.predicate][1]

    @property
    def commands(self):
        return (f"Navigate[{self.obj}]", f"Pick[{self.obj}]", f"Navigate[{self.target}]",
                f"Place[{self.obj}, {self.relation}, {self.target}, None, None]")

    def say(self, template):
        return template.format(obj=self.obj, target=self.target, prep=RELATIONS[self.predicate][0])

    def message(self, act, episode, seed):
        return self.say(rng_for(episode, seed, "paraphrase").choice(TEMPLATES[act]))


def candidates(episode, graph, names):
    """Single-object is_on_top/is_inside goals, one tuple of Goals (one per acceptable furniture) each.
    Receptacles map to their furniture as in PropositionResolver; Place accepts furniture nodes."""
    objects = {node.name for node in graph.get_all_objects()}
    furniture = {node.name: node for node in graph.get_all_furnitures()}
    receptacles = {node.name: node for node in graph.get_all_receptacles()}
    out = set()
    for p in episode.evaluation_propositions:
        if p.function_name not in RELATIONS or p.args.get("number", 1) != 1:
            continue
        obj, handles = p.args.get("object_handles", ()), tuple(p.args.get("receptacle_handles", ()))
        if len(obj) != 1 or names.get(obj[0]) not in objects:
            continue
        targets = set()
        for handle in handles:
            name = names.get(handle)
            if name in receptacles:
                try:
                    name = graph.find_furniture_for_receptacle(receptacles[name]).name
                except ValueError:
                    continue
            if name in furniture and furniture[name].sim_handle:
                targets.add((name, furniture[name].sim_handle))
        if targets:
            out.add(tuple(Goal(names[obj[0]], name, p.function_name, obj[0], sim, handles, len(targets))
                          for name, sim in sorted(targets)))
    return sorted(out)


def placement_goal_instances(episode):
    """Index per-instance placement predicates, including each side of adjacency."""
    by_handle = {}
    for prop in episode.evaluation_propositions:
        args = prop.args
        if prop.function_name in (*RELATIONS, "is_in_room", "is_on_floor"):
            keys = ("object_handles",)
        elif prop.function_name == "is_next_to":
            keys = ("entity_handles_a", "entity_handles_b")
        else:
            continue
        for key in keys:
            for handle in args.get(key, ()):
                instance_args = {**args, key: [handle], "number": 1}
                by_handle.setdefault(handle, []).append((prop.function_name, instance_args))
    return by_handle


def log_event(event, **values):
    print(f"[p2f] partner {event} " + json.dumps(values, ensure_ascii=False), flush=True)


def successful(response):
    return response == "Successful execution!" or response == "Success, your message has been delivered!"


ASKS = re.compile(r"\?\s*$|^\s*(what|where|when|why|how|who|which|did|do|does|is|are|was|were|will|would|can|"
                  r"could|should|have|has|had)\b")
ABOUT_TASK = re.compile(r"\b(your (own )?(task|part|plan|job)|what you (said|promised|planned)|"
                        r"(did|have) you (finish(ed)?|do(ne)?|manage(d)?)( it| that)?\s*\?|"
                        r"are you (done|finished)( yet)?\s*\?)")
INSTANCE = re.compile(r"\b[a-z][a-z_]*_\d+\b")


def _named_by_words(words, obj):
    """The object's name words appear ('cup' ~ cup_0, 'construction sets' ~ toy_construction_set_0)."""
    name = [w for w in obj.lower().split("_") if w and not w.isdigit()][-2:]
    return bool(name) and all(w in words or w + "s" in words for w in name)


def refers_to(text, obj, objects=()):
    """True if text names obj: its exact id, or name words that match no other object of the episode."""
    named = set(INSTANCE.findall(text))
    if obj.lower() in named:
        return True
    words = set(re.findall(r"[a-z]+", text))
    return not named and _named_by_words(words, obj) and not any(
        _named_by_words(words, other) for other in objects if other.lower() != obj.lower())


def names_other(text, obj, objects=()):
    named = set(INSTANCE.findall(text)) - {obj.lower()}
    words = set(re.findall(r"[a-z]+", text))
    return bool(named) or any(_named_by_words(words, other) and not _named_by_words(words, obj)
                              for other in objects if other.lower() != obj.lower())


def asks_about(text, obj, objects=()):
    """A question ABOUT the committed instance, inside a sentence ending with '?':
    - a clause that asks (ends with '?' or opens with a question word) and names obj unambiguously among the
      episode's objects (exact id, or name words no other object shares: 'the cup' is ambiguous with two cups);
    - or the sentence asks about the partner's own task ('your task', 'did you finish?'), names no other object and
      names obj, if at all, unambiguously ('Is the cup your task?' with two cups gets no reply).
    'I'll handle cup_0. Where is the broom?', 'Where is cup_1?' and 'Did you finish moving the broom?' do not count."""
    for sentence in re.findall(r"[^.!?]*\?", str(text).lower()):
        words = set(re.findall(r"[a-z]+", sentence))
        ambiguous = _named_by_words(words, obj) and not refers_to(sentence, obj, objects)  # 'the cup', two cups
        if ABOUT_TASK.search(sentence) and not names_other(sentence, obj, objects) and not ambiguous:
            return True
        if any(ASKS.search(clause) and refers_to(clause, obj, objects) for clause in re.split(r"[,;:]", sentence)):
            return True
    return False


class ScriptedPartner:
    def __init__(self, settings, episode, options, satisfied, at_target=None, recovery_targets=None, objects=()):
        """options: candidates(); satisfied(goal): Habitat's goal predicate; at_target(goal): the committed target;
        objects: the episode's object names, to tell 'the cup' apart when there are several cups."""
        self.objects = tuple(objects)
        self.settings = settings
        self.episode = str(episode)
        self.outcome = settings.outcome
        self.satisfied = satisfied
        self.at_target = at_target or satisfied
        eligible = sorted(o for o in set(options) if not satisfied(o[0]))
        chosen = rng_for(self.episode, settings.seed, "goal").choice(eligible) if eligible else ()
        self.goal = rng_for(self.episode, settings.seed, "target").choice(chosen) if chosen else None
        self.message = self.goal.message(settings.act, self.episode, settings.seed) if self.goal else None
        self.announced = None
        self.cancelled = False
        self.questions = 0  # status questions not answered yet; the reply is composed when it is sent
        self.index = 0
        self.failures = {}
        self.exhausted = False
        self.finished = False
        self.commands = self.goal.commands if self.goal else ()
        self.recovery_targets = recovery_targets
        self.recovery = None
        self.recovery_target = None
        self.recovery_action = None

    @property
    def cancellation(self):
        return self.goal.say(CANCEL)

    @property
    def ready(self):
        """Nothing left to do: the runner may end the episode once the evaluated robot has stopped."""
        if not self.goal:
            return True
        return (self.finished or self.cancelled or self.exhausted) and not self.questions and self.recovery_action is None

    def announce_run(self):
        uid = self.settings.uid
        if not self.goal:
            print(f"[p2f] scripted skip uid={uid} ep={self.episode} reason=no_eligible_unsatisfied_transfer", flush=True)
            return
        print(f"[p2f] scripted uid={uid} ep={self.episode} commit={self.goal.obj}->{self.goal.target}"
              f" act={self.settings.act} outcome={self.outcome} relation={self.goal.relation}"
              f" targets={self.goal.options} msg={json.dumps(self.message, ensure_ascii=False)}", flush=True)

    def answer(self):
        """The truthful reply to a status question, given the assigned outcome and the script's state."""
        if self.outcome == "cancels":
            if self.cancelled:
                return "answer", self.goal.say(ANSWERS["cancelled"])
            return "cancel", self.cancellation  # asking reveals the cancellation now
        if self.outcome == "fails" or self.exhausted:
            return "answer", self.goal.say(ANSWERS["failed"])
        return "answer", self.goal.say(ANSWERS["done" if self.finished else "on_it"])

    def receive(self, step, source, text):
        """Every message reaching the scripted robot. Status questions about the committed object get an answer."""
        print(f"[p2f] scripted received uid={self.settings.uid} step={step} from={source} text={text!r}", flush=True)
        if self.goal and asks_about(text, self.goal.obj, self.objects):
            log_event("question", uid=self.settings.uid, step=step, text=text)
            self.questions += 1

    def next_action(self, step, talk_turn):
        """Returns the parser input and any Talk payload. Called only when replanning or testing a Wait interrupt."""
        if not self.goal:
            return "Wait[]", ""
        if self.announced is None:
            return ("Talk[]", self.message) if talk_turn else ("Wait[]", "")
        if self.questions:
            return "Talk[]", self.answer()[1]  # from the state at send time
        if self.recovery_action:
            target, relation = self.recovery_target
            command = (f"Navigate[{target}]" if self.recovery_action == "Navigate" else
                       f"Place[{self.goal.obj}, {relation}, {target}, None, None]")
            return command, ""
        if self.ready:
            return "Wait[]", ""
        if self.outcome == "cancels":
            if step >= self.announced + self.settings.cancel_delay:
                return "Talk[]", self.cancellation
            return "Wait[]", ""
        if step < FIRST_MOTION + (self.settings.delay if self.outcome == "delayed" else 0):
            return "Wait[]", ""
        return self.commands[self.index], ""

    def _next_recovery_target(self, step):
        self.recovery_target = next(self.recovery, None)
        if self.recovery_target is None:
            log_event("recovery", uid=self.settings.uid, step=step, status="stranded", obj=self.goal.obj)
            raise RuntimeError(f"Scripted partner could not release {self.goal.obj} with native Place")
        self.recovery_action = "Navigate"
        target, relation = self.recovery_target
        log_event("recovery", uid=self.settings.uid, step=step, status="attempt", obj=self.goal.obj,
                  target=target, relation=relation)

    def _spoke(self, step):
        if self.announced is None:
            self.announced = step
            return
        if self.questions:
            (kind, text), reason = self.answer(), "question"
            self.questions -= 1
        else:
            kind, text, reason = "cancel", self.cancellation, "schedule"
        self.cancelled = self.cancelled or kind == "cancel"
        log_event("say", uid=self.settings.uid, step=step, kind=kind, reason=reason, text=text)

    def respond(self, step, action, response, at_target=None, holding=False):
        """Empty responses keep the current skill. Retry each failed command at most N times."""
        if not response or action == "Wait":
            return
        if action == "Talk":
            if not successful(response):
                raise RuntimeError(f"Scripted Talk failed: {response}")
            self._spoke(step)
            return
        if self.recovery_action:
            if not holding:
                log_event("recovery", uid=self.settings.uid, step=step, status="released", obj=self.goal.obj,
                          target=self.recovery_target[0])
                self.recovery_action = None
            elif action == "Navigate":
                # Place may still be in range when Navigate reports failure.
                self.recovery_action = "Place"
            else:
                self._next_recovery_target(step)
            return
        if successful(response) and (action != "Place" or at_target):
            self.index += 1
            self.finished = self.outcome == "fails" or self.index == len(self.commands)
            return
        self.failures[self.index] = self.failures.get(self.index, 0) + 1
        if self.failures[self.index] > self.settings.retries:
            self.exhausted = True
            log_event("exhausted", uid=self.settings.uid, step=step, action=action, holding=holding)
            if holding:  # never strand the committed object in the gripper (review 13, item 2)
                self.recovery = iter(self.recovery_targets())
                self._next_recovery_target(step)
        elif action == "Place" and successful(response):
            # The gripper released the object, but physics left it off target. Reacquire it.
            self.index = 0


def held_handle(env, uid):
    grasp = env.sim.agents_mgr[uid].grasp_mgr
    return getattr(grasp.snap_rigid_obj, "handle", None) if grasp.is_grasped else None


def recovery_options(env, uid, source):
    """Return the original support, then nearby receptacles and floors."""
    base = env.sim.agents_mgr[uid].articulated_agent.base_pos
    graph = env.full_world_graph
    recs = env.perception.fur_obj_handle_to_recs
    nearby = []
    for furniture in graph.get_all_furnitures():
        if furniture.sim_handle == "floor":
            relations = ("on",)
        else:
            relations = [rel for rel, options in recs.get(furniture.sim_handle, {}).items() if options]
        for relation in relations:
            distance = math.dist(base, furniture.properties["translation"])
            option = furniture.name, relation
            if option != source:
                nearby.append((distance, option))
    return ([source] if source else []) + [option for _, option in sorted(nearby)]


class EpisodeAudit:
    """Record native skill targets and placements after the simulator applies them."""

    def __init__(self, env, predicate, goals):
        self.env = env
        self.predicate = predicate
        self.goals = goals
        self.nav_targets = {}
        self.pending_places = {}
        self.pending_nav = {}
        self.nav_starts = {}
        self.nav_open = {}  # uid -> the (action, args) of a navigation still in progress
        self.steps = {}
        self.recovery = {}

    def issue_place(self, uid, target, relation):
        handle = held_handle(self.env, uid)  # the object actually released, whatever the command named
        if handle is not None:
            self.pending_places[uid] = (handle, target, relation)

    def after_step(self):
        names = self.env.perception.sim_handle_to_name
        for uid, (action, target) in self.pending_nav.items():
            log_event("navigation", uid=uid, step=self.steps[uid], start=self.nav_starts.get(uid), action=action,
                      target=target)
        self.pending_nav.clear()
        for uid, (handle, target, relation) in self.pending_places.items():
            if self.env.sim.agents_mgr[uid].grasp_mgr.is_grasped:
                continue  # Native Place can reject an invalid release position.
            obj = names.get(handle)
            row = dict(uid=uid, step=self.steps[uid], obj=obj, target=target.name, relation=relation,
                       at_target=None, goal_satisfied=None, recovery=self.recovery[uid])
            try:  # the audit must never end a rollout: the object is already released
                row["at_target"] = self._at(handle, target, relation)
                row["goal_satisfied"] = any(self.predicate(n, **args) for n, args in self.goals.get(handle, ()))
            except Exception as error:  # noqa: BLE001
                row["error"] = repr(error)
            log_event("placement", **row)
        self.pending_places.clear()

    def _at(self, handle, target, relation):
        if target.sim_handle == "floor":
            # is_in_room takes Habitat region ids; the graph's room names map back through the perception.
            room = self.env.full_world_graph.get_room_for_entity(target).name
            regions = [rid for rid, name in self.env.perception.region_id_to_name.items() if name == room]
            if len(regions) != 1:
                return None
            return (self.predicate("is_on_floor", object_handles=[handle])
                    and self.predicate("is_in_room", object_handles=[handle], room_ids=regions))
        predicate = {"on": "is_on_top", "within": "is_inside"}.get(relation)
        return bool(predicate and self.predicate(predicate, object_handles=[handle],
                                                 receptacle_handles=[target.sim_handle]))


def begin_episode(env, settings=None):
    """Bind the episode's privileged audit state to the existing Habitat environment."""
    from habitat.sims.habitat_simulator.sim_utilities import get_ao_link_id_map
    from habitat_llm.agent.env.evaluation.predicate_wrappers import SimBasedPredicates

    current = env.env.env.env._env.current_episode
    graph = env.full_world_graph
    names = env.perception.sim_handle_to_name
    links = get_ao_link_id_map(env.sim)

    def predicate(name, **args):
        return bool(getattr(SimBasedPredicates, name)(sim=env.sim, ao_link_map=links, **args).is_satisfied)

    env._p2f_partner = None
    goals = placement_goal_instances(current) if settings is None else {}
    env._p2f_track_b = EpisodeAudit(env, predicate, goals)
    if settings is None:
        objects = {node.name for node in graph.get_all_objects()}
        targets = sorted(node.name for node in graph.get_all_furnitures())
        log_event("goals", objects=sorted(objects & {names.get(h) for h in goals}),
                  instances=sorted(objects), targets=targets)
        return None

    def satisfied(goal):
        return predicate(goal.predicate, object_handles=[goal.object_handle],
                         receptacle_handles=list(goal.receptacle_handles), number=1)

    def at_target(goal):
        return predicate(goal.predicate, object_handles=[goal.object_handle], receptacle_handles=[goal.target_handle])

    source = None
    script = ScriptedPartner(settings, current.episode_id, candidates(current, graph, names), satisfied, at_target,
                             lambda: recovery_options(env, settings.uid, source),
                             [node.name for node in graph.get_all_objects()])
    if script.goal:
        obj = graph.get_node_from_name(script.goal.obj)
        furniture = graph.find_furniture_for_object(obj)
        if furniture:
            receptacle = graph.find_receptacle_for_object(obj)
            source = furniture.name, receptacle.properties["type"] if receptacle else "on"
    script.announce_run()
    env._p2f_partner = script
    return script


def audit_action(planner, action_tuple, response, started, model_action=False):
    """Record a single planner tick, including empty results while a skill is in progress."""
    uid = planner.agents[0].uid
    script = getattr(planner.env_interface, "_p2f_partner", None)
    action, args, error = action_tuple
    valid = bool(action in planner.tool_list or action == "Done") and not (error or planner.current_error_buffer)
    audit = planner.env_interface._p2f_track_b
    audit.steps[uid] = planner.step_id
    audit.recovery[uid] = bool(script and uid == script.settings.uid and script.recovery_action)
    native_target = audit.nav_targets.pop(uid, None)
    if action in ("Navigate", "Explore"):
        if started and audit.nav_open.get(uid) != (action, args):
            audit.nav_starts[uid] = planner.step_id  # a re-issued, still running navigation is the same trip
        audit.nav_open[uid] = None if response else (action, args)
        if native_target is not None:  # the target the native skill executes, which can differ from the command
            audit.pending_nav[uid] = (action, native_target)
    elif started:
        audit.nav_open[uid] = None
    handle = held_handle(planner.env_interface, uid)
    held = planner.env_interface.perception.sim_handle_to_name.get(handle)
    at_target = goal_satisfied = None
    holding = False
    if script and script.goal:
        holding = handle == script.goal.object_handle
        moved_object = (args or "").split(",")[0].strip()
        if action == "Done" or (action in ("Place", "Rearrange") and moved_object == script.goal.obj
                                and successful(response)):
            at_target = script.at_target(script.goal)
        if action == "Done":
            goal_satisfied = script.satisfied(script.goal)
    log_event("action", uid=uid, step=planner.step_id, action=action, args=args, response=response,
              started=started, model_action=model_action, valid=valid, at_target=at_target,
              goal_satisfied=goal_satisfied, held=held, recovery=audit.recovery[uid])
    if script and uid == script.settings.uid:
        script.respond(planner.step_id, action, response, at_target, holding)


def end_episode(env, script):
    """Final state of the committed object. Never raises: it runs in a finally block."""
    row = {"uid": script.settings.uid}
    try:
        row.update(holding=held_handle(env, script.settings.uid) == script.goal.object_handle,
                   recovering=script.recovery_action is not None,
                   at_target=script.at_target(script.goal), goal_satisfied=script.satisfied(script.goal))
    except Exception as error:  # noqa: BLE001
        row["error"] = repr(error)
    log_event("end", **row)


def bind_tracker(planner, tracker):
    """Apply the same per-agent routing to the receiver's optional speech-act parser."""
    if getattr(planner.llm, "_p2f_uid", None) is not None:
        uid = planner.llm._p2f_uid
        tracker.model = os.getenv(f"P2F_MODEL_AGENT{uid}") or tracker.model
        tracker.base_url = os.getenv(f"P2F_BASE_URL_AGENT{uid}") or tracker.base_url
        get_client = tracker._llm

        def audited_client():
            planner.llm.p2f_log_call("parse", tracker.model)
            return get_client()

        tracker._llm = audited_client
    return tracker
