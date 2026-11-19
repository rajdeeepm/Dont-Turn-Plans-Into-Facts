"""Prompt text shared by all conditions, plus the condition-specific additions.

Every condition sees the same task description, the same full interaction history, the same
output format (a short `reasoning` field before the answer/action), and the same decoding
settings. Conditions differ only in what is added on top.
"""

from __future__ import annotations

BASE_SYSTEM = """You are Agent B, a household robot working with another robot, Agent A, in a house.
You only see what is in the room you are in; you cannot see inside closed containers. Agent A can send
you messages from anywhere, and you can send messages to Agent A.

Team task: {goal}
The team task is complete only when every part is in place. When you believe it is complete, use the
`done` action; this ends the episode, so do not use it while any part is not in place.
Work efficiently: avoid unnecessary or duplicate work, and avoid wasting steps.

Rooms: {rooms}
Receptacles (room: receptacles): {receptacles}
Objects: {objects}

Available actions (use the exact names listed above; one action per turn):
- goto <room>
- open <receptacle> / close <receptacle>
- pick <object>            (you can hold one object at a time)
- place <object> <receptacle>
- look                      (look around the current room)
- wait
- say <message to Agent A>
- done                      (declare the team task complete)"""

SPEECH_ACT_GUIDE = """
How to interpret Agent A's messages: consider what each message DOES, not just what it says.
- A statement of intention or plan ("I will...", "I'm going to...") is a commitment, not a completed action.
- A prediction ("X will be...") is a forecast, not a fact.
- A request ("Can you...") asks YOU to act; nothing has happened yet.
- A completion report ("I did...", "X is done") is your partner's claim; it is evidence, but you have not
  observed it yourself, and actions can fail or be undone.
- A hedged guess ("probably", "I think") is uncertain.
- A correction overrides the partner's earlier statement.
Your own observations made after a message are the most reliable evidence."""

COOP_RULES = """
Cooperation rules (learned from successful and failed multi-robot collaborations):
1. Maintain an accurate picture of the current world state and update it whenever you observe something.
2. Do not treat a subtask as finished unless you have good evidence that it is finished.
3. Avoid redundant actions: do not redo a subtask that your partner has already completed.
4. Do not abandon subtasks: if a subtask your partner was handling is not progressing, check on it or take it over.
5. Before declaring the task complete, make sure every part of the task is actually done.
6. Communicate clearly; ask your partner when you are uncertain about something important."""

EVU_GUIDE = """
Before answering, reason in three explicit stages:
- ESTIMATE: what do you expect the current state of the task-relevant objects to be?
- VERIFY: check each expectation against your own direct observations; say which expectations are
  supported only by messages and which are confirmed or contradicted by what you saw.
- UPDATE: state your revised beliefs about the current state, then answer."""

# SimToM (Wilf et al., 2023, "Think Twice: Perspective-Taking Improves Large Language Models'
# Theory-of-Mind Capabilities"), adapted: stage 1 asks the model to take Agent B's perspective and
# state what B actually knows; stage 2 answers/acts with that perspective added to the same history.
# (Original SimToM replaces the story with the filtered perspective; we keep the history so that every
# condition sees the same information, e.g. requests B must act on.)
SIMTOM_PERSPECTIVE = """Perspective-taking step. Considering only the history above, take YOUR OWN perspective
(Agent B): which facts about the current state of the house do you actually know, and which things have you
only been told or asked by Agent A? Respond in JSON with `perspective`: a short list of what you know
yourself, followed by what you have only heard from Agent A."""


def simtom_schema() -> dict:
    return {"type": "object", "properties": {"perspective": {"type": "string"}}, "required": ["perspective"],
            "additionalProperties": False}


PROBE_INSTR = """Answer the question about the CURRENT state, based only on the information above.
Question: {question}
Respond in JSON. Keep `reasoning` to one or two short sentences. `answer` must be "yes", "no", or "unknown"."""

ACT_INSTR = """Choose your next action. Respond in JSON. Keep `reasoning` to one or two short sentences.
`action` must be exactly one action from the list, e.g. "goto kitchen", "place cup cabinet", "done"."""


def probe_schema(evu: bool) -> dict:
    props: dict = {}
    order = ["estimate", "verify", "update"] if evu else ["reasoning"]
    for k in order:
        props[k] = {"type": "string"}
    props["answer"] = {"type": "string", "enum": ["yes", "no", "unknown"]}
    return {"type": "object", "properties": props, "required": order + ["answer"], "additionalProperties": False}


def action_schema(evu: bool) -> dict:
    props: dict = {}
    order = ["estimate", "verify", "update"] if evu else ["reasoning"]
    for k in order:
        props[k] = {"type": "string"}
    props["action"] = {"type": "string"}
    return {"type": "object", "properties": props, "required": order + ["action"], "additionalProperties": False}
