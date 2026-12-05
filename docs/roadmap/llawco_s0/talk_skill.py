# -*- coding: utf-8 -*-
# Copyright (c) Meta Platforms, Inc. and affiliates.
# This source code is licensed under the MIT license found in the
# LICENSE file in the root directory of this source tree.
#
# Modifications and additional code:
# Copyright (C) 2026 Mitsubishi Electric Research Laboratories (MERL)
#
# SPDX-License-Identifier: AGPL-3.0-or-later
# SPDX-License-Identifier: MIT
#
# The original MIT-licensed components remain under the MIT License.
# See LICENSE and LICENSES/ for full license texts.


from typing import List

import torch

from habitat_llm.tools.tool import Tool

TALK_SEP_TOKEN = "<|SEP|>"


class TalkSkill(Tool):
    def __init__(self, config):
        self.config = config

    @property
    def name(self) -> str:
        return self.config["name"]

    def get_state_description(self) -> str:
        return self.description

    @property
    def description(self) -> str:
        return self.config["description"]

    def process_high_level_action(self, input_query, observations):
        if TALK_SEP_TOKEN not in input_query:  # >>> p2f patch: s0g split once: the body may contain the token
            return None, f"SEP token {TALK_SEP_TOKEN} is required in query!"
        source, content = input_query.split(TALK_SEP_TOKEN, 1)
        return {"source": source, "content": content, "type": "speech"}, "Success, your message has been delivered!"

    @property
    def argument_types(self) -> List[str]:
        return []
