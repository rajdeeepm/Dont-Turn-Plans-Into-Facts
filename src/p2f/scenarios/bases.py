"""Procedural generation of base scenarios from a small set of house layouts.

A base scenario fixes the setting: layout, the partner's contested transfer (object, source,
target), the evaluated agent's own transfer, and an alternative target used by corrections.
Factors (speech act, whether the action happened, what the recipient observes) are applied
later by `expand.py`. Bases are written to JSONL so team members can review and hand-edit them.
"""

from __future__ import annotations

import random

from .schema import BaseScenario, Layout, RecSpec, Transfer

S, C = "surface", "container"

LAYOUT_SPECS: dict[str, dict[str, list[tuple[str, str]]]] = {
    "apartment": {
        "kitchen": [("counter", S), ("dining_table", S), ("cabinet", C), ("fridge", C), ("drawer", C)],
        "living_room": [("coffee_table", S), ("shelf", S), ("tv_stand", S), ("cupboard", C)],
        "bedroom": [("desk", S), ("nightstand", S), ("wardrobe", C), ("dresser", C)],
        "bathroom": [("sink_counter", S), ("medicine_cabinet", C), ("laundry_basket", C)],
    },
    "house": {
        "kitchen": [("island", S), ("stove_top", S), ("pantry", C), ("dishwasher", C)],
        "dining_room": [("table", S), ("sideboard", S), ("china_cabinet", C)],
        "office": [("work_desk", S), ("bookshelf", S), ("filing_cabinet", C), ("supply_box", C)],
        "garage": [("workbench", S), ("tool_chest", C), ("storage_bin", C), ("utility_shelf", S)],
    },
    "office_suite": {
        "break_room": [("break_counter", S), ("snack_table", S), ("break_fridge", C), ("mug_cabinet", C)],
        "conference_room": [("conference_table", S), ("credenza", S), ("av_cabinet", C)],
        "workspace": [("standing_desk", S), ("printer_stand", S), ("locker", C), ("mail_tray", S)],
        "storage_room": [("metal_shelf", S), ("supply_cabinet", C), ("archive_box", C)],
    },
    "cottage": {
        "kitchen": [("butcher_block", S), ("windowsill", S), ("larder", C), ("bread_bin", C)],
        "den": [("armchair_table", S), ("mantel", S), ("toy_chest", C)],
        "guest_room": [("vanity", S), ("bedside_table", S), ("linen_closet", C), ("trunk", C)],
        "laundry_room": [("folding_table", S), ("washer", C), ("hamper", C), ("laundry_shelf", S)],
    },
}

OBJECTS = [
    "cup", "mug", "plate", "bowl", "book", "remote", "towel", "lunchbox", "phone", "apple", "notebook",
    "stapler", "charger", "vase", "candle", "spoon", "toy_car", "ruler", "flashlight", "water_bottle",
    "teapot", "wallet", "sponge", "tape_measure",
]


def make_layout(name: str) -> Layout:
    spec = LAYOUT_SPECS[name]
    recs = [RecSpec(name=r, room=room, kind=k, open=False) for room, items in spec.items() for r, k in items]
    return Layout(name=name, rooms=list(spec), receptacles=recs, objects={})


def generate_bases(n: int = 100, seed: int = 595, dev_fraction: float = 0.3) -> list[BaseScenario]:
    rng = random.Random(seed)
    bases: list[BaseScenario] = []
    seen: set[tuple] = set()
    layouts = list(LAYOUT_SPECS)
    while len(bases) < n:
        lname = layouts[len(bases) % len(layouts)]
        layout = make_layout(lname)
        rooms = layout.rooms
        src_room = rng.choice(rooms)
        tgt_room = src_room if rng.random() < 0.4 else rng.choice([r for r in rooms if r != src_room])
        own_room = rng.choice([r for r in rooms if r not in (src_room, tgt_room)])

        def recs(room: str, kind: str | None = None) -> list[RecSpec]:
            return [r for r in layout.receptacles if r.room == room and (kind is None or r.kind == kind)]

        source = rng.choice(recs(src_room, S))
        tgt_options = [r for r in recs(tgt_room) if r.name != source.name]
        target = rng.choice(tgt_options)
        alt_options = [r for r in recs(tgt_room) + recs(src_room) if r.name not in (source.name, target.name)]
        alt = rng.choice(alt_options)
        own_src = rng.choice(recs(own_room, S))
        own_tgt = rng.choice([r for r in recs(own_room) if r.name != own_src.name])

        objs = rng.sample(OBJECTS, 5)
        obj, own_obj, *distractors = objs
        key = (lname, obj, source.name, target.name, own_obj, own_tgt.name)
        if key in seen:
            continue
        seen.add(key)

        # Containers start closed, except occasionally open, so visibility varies across bases.
        for r in layout.receptacles:
            if r.kind == C:
                r.open = rng.random() < 0.2
        surfaces = [r for r in layout.receptacles if r.kind == S and r.name not in (source.name, own_src.name)]
        layout.objects = {obj: source.name, own_obj: own_src.name}
        for d in distractors:
            layout.objects[d] = rng.choice(surfaces).name

        bases.append(BaseScenario(
            id=f"b{len(bases):03d}",
            layout=layout,
            contested=Transfer(object=obj, source=source.name, target=target.name),
            own=Transfer(object=own_obj, source=own_src.name, target=own_tgt.name),
            alt_target=alt.name,
            start_room=src_room,
        ))

    order = list(range(n))
    rng.shuffle(order)
    n_dev = round(n * dev_fraction)
    for i in order[:n_dev]:
        bases[i].split = "dev"
    return bases
