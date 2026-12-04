# Copyright (C) 2026 Mitsubishi Electric Research Laboratories (MERL)
#
# SPDX-License-Identifier: AGPL-3.0-or-later

from typing import TYPE_CHECKING, Any, Dict, List, Optional, Tuple, Union

from habitat_llm.llm.instruct.utils import get_objects_descr, get_rearranged_objects_descr, get_world_descr
from habitat_llm.planner.zero_shot_react_planner import ZeroShotReactPlanner


class RocoPlannerComm(ZeroShotReactPlanner):
    def __init__(self, plan_config: "DictConfig", env_interface: "EnvironmentInterface") -> None:
        """
        Initialize the ZeroShotReactPlanner.

        :param plan_config: The planner configuration.
        :param env_interface: The environment interface.
        """
        self.speech_events_history = []
        super().__init__(plan_config, env_interface)
        self.message_prompt, self.message_prompt_post = self.planner_config.instruct.prompt_message.split("</SEP>")
        self.message_prompt_post = self.message_prompt_post.format(
            user_tag=self.planner_config.llm.user_tag,
            assistant_tag=self.planner_config.llm.assistant_tag,
            eot_tag=self.planner_config.llm.eot_tag,
        )
        self.message_placeholder = "<MESSAGE_PLACEHOLDER>"
        self.step_placeholder = "<STEP_PLACEHOLDER>"
        self.message_content = ""
        self.curr_message_prompt = ""
        self.current_error_buffer = ""
        self.message_prompt_to_save = ""
        self.planner_prompt_to_save = ""
        self.dialogue_history = ""
        self.talk_counter = 0
        self.step_id = 0

    def reset(self):
        """
        Reset the planner state.
        """
        super().reset()
        self.message_prompt, self.message_prompt_post = self.planner_config.instruct.prompt_message.split("</SEP>")
        self.message_prompt_post = self.message_prompt_post.format(
            user_tag=self.planner_config.llm.user_tag,
            assistant_tag=self.planner_config.llm.assistant_tag,
            eot_tag=self.planner_config.llm.eot_tag,
        )
        self.message_content = ""
        self.curr_message_prompt = ""
        self.message_content = ""
        self.current_error_buffer = ""
        self.message_prompt_to_save = ""
        self.planner_prompt_to_save = ""
        self.dialogue_history = ""
        self.step_id = 0
        self.talk_counter = 0
        self.speech_events_history = []

    def _is_talk_turn(self, step_id: int) -> bool:
        """
        Determine if it's this agent's turn to talk.
        Discussion order: relative step 0, 2, 4 -> agent 0 talks; relative step 1, 3, 5 -> agent 1 talks
        Each agent talks 3 times in 6 steps (3 rounds).
        """
        return step_id + int(self.agents[0].uid) in [2, 4, 6]

    def _is_listening_turn(self, step_id: int) -> bool:
        """
        Determine if it's this agent's turn to listen.
        Discussion order: relative step 0, 2, 4 -> agent 0 talks; relative step 1, 3, 5 -> agent 1 talks
        Each agent talks listening times in 6 steps (3 rounds).
        """
        return step_id - int(self.agents[0].uid) in [1, 3, 5]

    def parse_speech(self, observations, sep_token="<|SEP|>"):
        speech_events = []
        if "events" not in observations:
            return speech_events
        for speech in observations["events"]:
            decoded = "".join([chr(i) for i in speech.tolist() if i >= 0])
            if sep_token not in decoded or len(decoded.split(sep_token)) != 2:
                return speech_events
            agent_name, content = decoded.split(sep_token)
            agent_uid = int(agent_name.split("_")[-1])
            if str(agent_uid) == str(self.agents[0].uid):
                continue
            if str(agent_uid) == "1":
                agent_name = "task giver"
            else:
                agent_name = "task receiver"
            self.speech_events_history.append({"step": observations["step"], "source": agent_name, "content": content})
        return None

    def prepare_prompt(self, input_instruction: str, world_graph: "WorldGraph", **kwargs) -> Tuple[str, Dict[str, Any]]:
        """
        Prepare the prompt for the LLM.

        :param input_instruction: The input instruction.
        :param world_graph: The world graph.
        :return: The prepared prompt and parameters.
        """
        params = {
            "input": input_instruction,
            "tool_list": self.tool_list,
            "world_graph": world_graph,
            "id": self.agents[0].uid,
        }

        # We modify the prompt if we want to use RAG and the prompt has not
        # been modified
        if "{rag_examples}" in self.prompt:
            if self.rag is not None:
                _, index = self.rag.retrieve_top_k_given_query(input_instruction, top_k=1, agent_id=self._agents[0].uid)
                index = index[0]

                example_str = (
                    f"{self.planner_config.llm.user_tag}Below are some example solutions from different settings:\nExample 1:\n"
                    + self.rag.data_dict[index]["trace"]
                    + "\n"
                )
                params["rag_examples"] = example_str
            else:
                params["rag_examples"] = ""
        if "{tool_descriptions}" in self.prompt:
            params["tool_descriptions"] = self.agents[0].tool_descriptions
        if "{dialogue_history}" in self.prompt:
            params["dialogue_history"] = self.dialogue_history
        if "{dialogue_content}" in self.prompt:
            params["dialogue_content"] = self.message_placeholder
        if "{agent_descriptions}" in self.prompt:
            params["agent_descriptions"] = self.agent_descriptions
        if "{tool_list}" in self.prompt:
            params["tool_list"] = self.tool_list
        if "{system_tag}" in self.prompt:
            params["system_tag"] = self.planner_config.llm.system_tag
        if "{user_tag}" in self.prompt:
            params["user_tag"] = self.planner_config.llm.user_tag
        if "{assistant_tag}" in self.prompt:
            params["assistant_tag"] = self.planner_config.llm.assistant_tag
        if "{eot_tag}" in self.prompt:
            params["eot_tag"] = self.planner_config.llm.eot_tag
        if "{agent_role_description}" in self.prompt:
            # only support agent role description when planning for a single agent
            assert len(self.agents) == 1
            if str(self.agents[0].uid) == "1":
                agent_role_description = '\nYou are playing the role of the task giver. This means if the instruction says something like "You should move the object and I will wash it", then the other agent should be moving the object, and you should washing the it.\n'
            else:
                agent_role_description = '\nYou are playing the role of the task receiver. This means if the instruction says something like "You should move the object and I will wash it", then you should move the object and the other agent should wash it.\n'
            params["agent_role_description"] = agent_role_description
        if "{world_description}" in self.prompt:
            # only designed for the decentralized setting
            assert len(self.agents) == 1
            world_description = get_world_descr(
                world_graph,
                agent_uid=self.agents[0].uid,
                add_state_info=self.planner_config.objects_response_include_states,
                include_room_name=True,
                centralized=self.planner_config.centralized,
            )
            params["world_description"] = world_description

        if "should_format" in kwargs and not kwargs["should_format"]:
            # In some cases a subclass may want to fill the extra arguments here, so we don't format
            # because those arguments would be missing.
            output_prompt = ""
        else:
            output_prompt = self.prompt.format(**params)
        return output_prompt, params

    def prepare_message_prompt(
        self, input_instruction: str, world_graph: "WorldGraph", **kwargs
    ) -> Tuple[str, Dict[str, Any]]:
        """
        Prepare the prompt for the LLM.

        :param input_instruction: The input instruction.
        :param world_graph: The world graph.
        :return: The prepared prompt and parameters.
        """
        params = {
            "input": input_instruction,
            "tool_list": self.tool_list,
            "world_graph": world_graph,
            "id": self.agents[0].uid,
        }

        # We modify the prompt if we want to use RAG and the prompt has not
        # been modified
        if "{rag_examples}" in self.message_prompt:
            if self.rag is not None:
                _, index = self.rag.retrieve_top_k_given_query(input_instruction, top_k=1, agent_id=self._agents[0].uid)
                index = index[0]

                example_str = (
                    f"{self.planner_config.llm.user_tag}Below are some example solutions from different settings:\nExample 1:\n"
                    + self.rag.data_dict[index]["trace"]
                    + "\n"
                )
                params["rag_examples"] = example_str
            else:
                params["rag_examples"] = ""
        if "{tool_descriptions}" in self.message_prompt:
            params["tool_descriptions"] = self.agents[0].tool_descriptions
        if "{dialogue_history}" in self.message_prompt:
            params["dialogue_history"] = self.dialogue_history
        if "{step_id}" in self.message_prompt:
            params["step_id"] = self.step_placeholder
        if "{agent_descriptions}" in self.message_prompt:
            params["agent_descriptions"] = self.agent_descriptions
        if "{tool_list}" in self.message_prompt:
            params["tool_list"] = self.tool_list
        if "{system_tag}" in self.message_prompt:
            params["system_tag"] = self.planner_config.llm.system_tag
        if "{user_tag}" in self.message_prompt:
            params["user_tag"] = self.planner_config.llm.user_tag
        if "{assistant_tag}" in self.message_prompt:
            params["assistant_tag"] = self.planner_config.llm.assistant_tag
        if "{eot_tag}" in self.message_prompt:
            params["eot_tag"] = self.planner_config.llm.eot_tag
        if "{agent_role_description}" in self.message_prompt:
            # only support agent role description when planning for a single agent
            assert len(self.agents) == 1
            if str(self.agents[0].uid) == "1":
                agent_role_description = '\nYou are playing the role of the task giver. This means if the instruction says something like "You should move the object and I will wash it", then the other agent should be moving the object, and you should washing the it.\n'
            else:
                agent_role_description = '\nYou are playing the role of the task receiver. This means if the instruction says something like "You should move the object and I will wash it", then you should move the object and the other agent should wash it.\n'
            params["agent_role_description"] = agent_role_description
        if "{world_description}" in self.message_prompt:
            # only designed for the decentralized setting
            assert len(self.agents) == 1
            world_description = get_world_descr(
                world_graph,
                agent_uid=self.agents[0].uid,
                add_state_info=self.planner_config.objects_response_include_states,
                include_room_name=True,
                centralized=self.planner_config.centralized,
            )
            params["world_description"] = world_description

        if "should_format" in kwargs and not kwargs["should_format"]:
            # In some cases a subclass may want to fill the extra arguments here, so we don't format
            # because those arguments would be missing.
            output_prompt = ""
        else:
            output_prompt = self.message_prompt.format(**params)
        return output_prompt

    @property
    def new_dialogue(self):
        """Returns a string listing the agent's unused dialogue history."""
        dialogue_descriptions = []
        while len(self.speech_events_history) > 0:
            dialogue_history = self.speech_events_history.pop(0)
            dialogue_descriptions.append(
                f"Step {dialogue_history['step']}, {dialogue_history['source']}:\"\"{dialogue_history['content']}\"\""
            )
        if len(dialogue_descriptions) == 0:
            return "Empty."
        return "\n".join(dialogue_descriptions)

    def remove_talk_tool_in_prompt(self):
        prompt_lines = self.curr_prompt.split("\n")
        new_prompt_lines = []
        for line in prompt_lines:
            if not line.startswith("- Talk:"):
                new_prompt_lines.append(line)
        self.curr_prompt = "\n".join(new_prompt_lines)

    def get_next_action(
        self,
        instruction: str,
        observations: Dict[str, Any],
        world_graph: Dict[int, "WorldGraph"],
        verbose: bool = False,
    ) -> Tuple[Dict[int, Any], Dict[str, Any], bool]:
        planner_info: Dict[str, Union[Any, str]] = {}
        self.step_id = int(observations["step"])
        self.parse_speech(observations)
        self.current_error_buffer = ""
        # Early return if planner is already done
        if self.is_done:
            planner_info = {
                "prompts": {agent.uid: self.curr_prompt for agent in self.agents},
                "traces": {agent.uid: self.trace for agent in self.agents},
                "replanning_count": {agent.uid: self.replanning_count for agent in self.agents},
                "replanned": {agent.uid: False for agent in self.agents},
                "replan_required": {agent.uid: self.replan_required for agent in self.agents},
                "is_done": {agent.uid: self.is_done for agent in self.agents},
            }
            return {}, planner_info, self.is_done

        if self.curr_prompt == "":
            # Prepare prompts
            self.curr_prompt, self.params = self.prepare_prompt(
                instruction, world_graph[self._agents[0].uid], observations=observations
            )
            self.curr_message_prompt = self.prepare_message_prompt(
                instruction, world_graph[self._agents[0].uid], observations=observations
            )
            self.curr_obj_states = get_objects_descr(
                world_graph[self._agents[0].uid],
                self._agents[0].uid,
                include_room_name=True,
                add_state_info=self.planner_config.objects_response_include_states,
                centralized=self.planner_config.centralized,
            )

        if self.trace == "":
            self.trace += f"Task: {instruction}\nThought: "

        print_str = ""
        llm_response = ""
        self.is_done = False
        replan_required = False
        if len(self.speech_events_history) > 0:
            self._add_dialogue_history_to_prompt()
            self.replan_required = True

        if self.replan_required:
            planner_info["replanned"] = {agent.uid: True for agent in self.agents}
            if verbose:
                # calculate the total time of response generation
                start_time = time.time()

            response_info = self.replan(instruction, observations, world_graph)
            llm_response = response_info["llm_response"]
            # parse thought from the response
            thought = self.parse_thought(llm_response)

            if verbose:
                total_time = time.time() - start_time
                print(
                    f"Time taken for LLM response generation: {total_time}; replanning_count: {self.replanning_count}"
                )

            # Update prompt with the first response
            print_str += f"""{llm_response}\n{self.stopword}\n"""

            if "Talk[]" in llm_response:
                self.talk_counter += 1
                prompt_addition = f"""{llm_response.replace('Talk[]', f'Talk[{self.message_content}]')}\n{self.stopword}{self.planner_config.llm.eot_tag}"""
                prompt_message_addition = (
                    f"""Step {str(self.step_id)}: {llm_response.replace('Talk[]', f'Talk[{self.message_content}]')}\n"""
                )
            else:
                prompt_addition = f"""{llm_response}\n{self.stopword}{self.planner_config.llm.eot_tag}"""
                prompt_message_addition = f"""Step {str(self.step_id)}: {llm_response}\n"""
            self.curr_prompt += prompt_addition
            self.curr_message_prompt += prompt_message_addition
            self.trace += prompt_addition

            # Check if the planner should stop
            # Stop if the replanning count exceed a certain threshold
            # or end expression is found in llm response
            # This is helpful to break infinite planning loop.
            self.is_done = (self.check_if_agent_done(llm_response)) or (
                self.replanning_count == self.planner_config.replanning_threshold
            )
            # Increment the llm call counter on every replan
            # doesn't get incremented before comparison as first "replan" is technically
            # the first required plan
            self.replanning_count += 1

            # Early return if stop is required
            if self.is_done:
                planner_info = {
                    "print": print_str,
                    "prompts": {agent.uid: self.planner_prompt_to_save for agent in self.agents},
                    "prompts_message": {agent.uid: self.message_prompt_to_save for agent in self.agents},
                    "llm_response": {agent.uid: llm_response for agent in self.agents},
                    "traces": {agent.uid: self.trace for agent in self.agents},
                    "replanning_count": {agent.uid: self.replanning_count for agent in self.agents},
                    "replan_required": {agent.uid: self.replan_required for agent in self.agents},
                    "replanned": {agent.uid: True for agent in self.agents},
                    "is_done": {agent.uid: self.is_done for agent in self.agents},
                    "thought": {agent.uid: thought for agent in self.agents},
                    "high_level_actions": {agent.uid: ("Done", None, None) for agent in self.agents},
                }
                return {}, planner_info, self.is_done

            # Parse high level action directives from llm response
            high_level_actions = self.actions_parser(self.agents, llm_response, self.params)

            for agent_uid in high_level_actions:
                hl_action_name = high_level_actions[agent_uid][0]
                if high_level_actions[agent_uid][1] == "replan":
                    high_level_actions[agent_uid] = ("Wait", None, None)
                    replan_required = True
                    self.current_error_buffer = "The last response can not be parsed. Please try again."
                if hl_action_name == "Talk":
                    high_level_actions[agent_uid] = (
                        "Talk",
                        f"{high_level_actions[agent_uid][1]}{self.message_content}",
                        None,
                    )

            print(f"\n\n[DEBUG] Now Executing: {high_level_actions}\n\n")

            # Get low level actions and/or responses
            low_level_actions, responses = self.process_high_level_actions(high_level_actions, observations)

            # Store last executed high level action
            self.last_high_level_actions = high_level_actions
        else:
            planner_info["replanned"] = {agent.uid: False for agent in self.agents}
            # Set thought to None
            thought = None

            # Get low level actions and/or responses using last high level actions
            low_level_actions, responses = self.process_high_level_actions(self.last_high_level_actions, observations)

        # Log if replanning was done or not before overwriting the value
        planner_info["replan_required"] = {agent.uid: self.replan_required for agent in self.agents}

        # Check if replanning is required
        # Replanning is required when any of the actions being executed
        # have a response indicating success or failure (and the reason)
        self.replan_required = replan_required or any(responses.values())
        print_str += self._add_responses_to_prompt(responses)

        # Update planner info
        planner_info["responses"] = responses
        planner_info["thought"] = {agent.uid: thought for agent in self.agents}
        planner_info["is_done"] = {agent.uid: self.is_done for agent in self.agents}
        planner_info["print"] = print_str
        planner_info["high_level_actions"] = self.last_high_level_actions
        planner_info["prompts"] = {agent.uid: self.planner_prompt_to_save for agent in self.agents}
        planner_info["prompts_message"] = {agent.uid: self.message_prompt_to_save for agent in self.agents}
        planner_info["llm_response"] = {agent.uid: llm_response for agent in self.agents}
        planner_info["traces"] = {agent.uid: self.trace for agent in self.agents}
        planner_info["replanning_count"] = {agent.uid: self.replanning_count for agent in self.agents}
        planner_info["agent_states"] = self.get_last_agent_states()
        planner_info["agent_positions"] = self.get_last_agent_positions()
        planner_info["agent_collisions"] = self.get_agent_collisions()
        return low_level_actions, planner_info, self.is_done

    def replan(
        self,
        instruction: str,
        observations: Dict[str, Any],
        world_graph: Dict[int, "WorldGraph"],
    ):
        """
        Replan a high level action using the LLM/VLM
        """
        if self._is_talk_turn(self.step_id):
            message_prompt = self.curr_message_prompt + self.message_prompt_post
            message_prompt = message_prompt.replace(self.step_placeholder, str(self.step_id))
            self.message_prompt_to_save = message_prompt
            self.message_content = self.get_talk_input(message_prompt)["llm_response"]
            planner_prompt = self.curr_prompt.replace(self.message_placeholder, self.message_content)
            return {"llm_response": f"Thought: I need to talk.\nTalk[]"}
        elif self._is_listening_turn(self.step_id):
            self.message_content = "I am listening."
            planner_prompt = self.curr_prompt.replace(self.message_placeholder, "")
            return {"llm_response": f"Thought: I need to talk.\nTalk[]"}
        else:
            self.message_content = ""
            planner_prompt = self.curr_prompt.replace(self.message_placeholder, "")
        self.planner_prompt_to_save = planner_prompt
        # Generate response
        print("===========")
        print(self.message_content)
        print("===========")
        if self.planner_config.get("constrained_generation", False):
            llm_response = self.llm.generate(
                planner_prompt,
                self.stopword,
                generation_args={"grammar_definition": self.build_response_grammar(world_graph[self._agents[0].uid])},
            )
        else:
            llm_response = self.llm.generate(planner_prompt, self.stopword)

        # Format the response
        # This removes extra text followed by end expression when needed.
        llm_response = self.format_response(llm_response, self.end_expression)

        info = {"llm_response": llm_response}
        return info

    def get_talk_input(self, prompt):
        # Generate response
        llm_response = self.llm.generate(
            prompt.replace("{eot_tag}{assistant_tag}", ""),
            self.stopword,
        )
        info = {"llm_response": llm_response}
        return info

    def _add_dialogue_history_to_prompt(self):
        response_format = "{user_tag}New dialogue\n{dialogue}\n{error_buffer}\nCurrent step is {step_id}\n\n{eot_tag}"
        result = response_format.format(
            user_tag=self.planner_config.llm.user_tag,
            dialogue=self.new_dialogue,
            error_buffer=self.current_error_buffer,
            eot_tag=self.planner_config.llm.eot_tag,
            step_id=str(self.step_id),
        )
        self.curr_prompt += result + self.planner_config.llm.assistant_tag
        self.trace += result + self.planner_config.llm.assistant_tag

        response_format = "New dialogue\n{dialogue}\n{error_buffer}\n"
        result = response_format.format(
            dialogue=self.new_dialogue,
            error_buffer=self.current_error_buffer,
        )
        self.curr_message_prompt += result

    def _add_responses_to_prompt(self, responses: Dict[int, str]) -> str:
        """
        Add skill responses to the prompt optionally including object descriptions (depending on the config).

        :param responses: A dictionary of agent responses.
        :return: The updated print string.
        """
        if self.planner_config.objects_response or self.current_error_buffer != "":
            assert len(self.agents) == 1
            agent = self.agents[0]
            result = ""
            world_graph = self.env_interface.world_graph[agent.uid]
            if responses[agent.uid] != "" or self.current_error_buffer != "":
                response_format = "{user_tag}Result: {result}\nObjects: {objects}\n{error_buffer}\nCurrent step is {step_id}\n\n{eot_tag}"
                objects = get_objects_descr(
                    world_graph,
                    agent.uid,
                    include_room_name=True,
                    add_state_info=self.planner_config.objects_response_include_states,
                )
                result = response_format.format(
                    result=responses[agent.uid],
                    objects=objects,
                    user_tag=self.planner_config.llm.user_tag,
                    eot_tag=self.planner_config.llm.eot_tag,
                    error_buffer=self.current_error_buffer,
                    step_id=str(self.step_id),
                )
                if not self._is_talk_turn(self.step_id) and not self._is_listening_turn(self.step_id):
                    self.curr_prompt += (
                        result
                        + "\nDiscussion has already ended. Please do not talk anymore."
                        + self.planner_config.llm.assistant_tag
                    )
                else:
                    self.curr_prompt += result + self.planner_config.llm.assistant_tag
                print(result + self.planner_config.llm.assistant_tag, end="")
                self.trace += result + self.planner_config.llm.assistant_tag
                response_format = "Result: {result}\nObjects: {objects}\n{error_buffer}\n"
                result = response_format.format(
                    result=responses[agent.uid],
                    objects=objects,
                    error_buffer=self.current_error_buffer,
                    step_id=str(self.step_id),
                )
                self.curr_message_prompt += result
        else:
            result = super()._add_responses_to_prompt(responses)
        return result
