#!/usr/bin/env python3

# Copyright (c) Meta Platforms, Inc. and affiliates.
# This source code is licensed under the MIT license found in the
# LICENSE file in the root directory of this source tree

# SPDX-License-Identifier: MIT

import os
from typing import Dict, List, Optional

from omegaconf import DictConfig, OmegaConf
from openai import AzureOpenAI

from habitat_llm.llm.base_llm import BaseLLM, Prompt


def generate_message(multimodal_prompt, image_detail="auto"):
    # Converts the multimodal prompt to the OpenAI format.
    content = []
    for prompt_type, prompt_value in multimodal_prompt:
        if prompt_type == "text":
            message_item = {"type": "text", "text": prompt_value}
        else:
            message_item = {
                "type": "image_url",
                "image_url": {
                    "url": prompt_value,
                    "detail": image_detail,
                },
            }
        content.append(message_item)
    return {"role": "user", "content": content}


class OpenAIChat(BaseLLM):
    def __init__(self, conf: DictConfig):
        """
        Initialize the chat model.
        :param conf: the configuration of the language model
        """
        self.llm_conf = conf
        self.generation_params = self.llm_conf.generation_params
        try:
            api_key = os.getenv("OPENAI_API_KEY")
            assert len(api_key) > 0, ValueError("No OPENAI_API_KEY keys provided")
        except Exception:
            raise ValueError("No OPENAI API keys provided")
        try:
            endpoint = os.getenv("OPENAI_ENDPOINT")
            assert len(endpoint) > 0, ValueError("No OPENAI_ENDPOINT keys provided")
        except Exception:
            raise ValueError("No OPENAI endpoint keys provided")
        # >>> p2f patch: plain OpenAI-compatible endpoint (vLLM) when OPENAI_BASE_URL is set
        if os.getenv("OPENAI_BASE_URL"):
            from openai import OpenAI as _OpenAI
            self.client = _OpenAI(base_url=os.environ["OPENAI_BASE_URL"], api_key=api_key)
        else:
            self.client = AzureOpenAI(
                api_version="2024-06-01",
                api_key=api_key,
                azure_endpoint=f"https://{endpoint}",
            )
        self._validate_conf()
        self.verbose = self.llm_conf.verbose
        self.verbose = True
        self.message_history: List[Dict] = []
        self.keep_message_history = self.llm_conf.keep_message_history

    def _validate_conf(self):
        if self.generation_params.stream:
            raise ValueError("Streaming not supported")

    def generate(
        self,
        prompt: Prompt,
        stop: Optional[str] = None,
        max_length: Optional[int] = None,
        generation_args=None,
        request_timeout: int = 40,
    ):
        """
        Generate a response autoregressively.
        :param prompt: A string with the input to the language model.
        :param image: Image input
        :param stop: A string that determines when to stop generation
        :param max_length: The max number of tokens to generate.
        :param request_timeout: maximum time before timeout.
        :param generation_args: contains arguments like the grammar definition. We don't use this here
        """

        params = OmegaConf.to_object(self.generation_params)

        # Override stop if provided
        if stop is None and len(self.generation_params.stop) > 0:
            stop = self.generation_params.stop
        params["stop"] = stop

        # Override max_length if provided
        if max_length is not None:
            params["max_tokens"] = max_length

        messages = self.message_history.copy()
        # Add system message if no messages
        if len(messages) == 0:
            messages.append({"role": "system", "content": self.llm_conf.system_message})

        params["request_timeout"] = request_timeout
        if type(prompt) is str:
            # Add current message
            messages.append({"role": "user", "content": prompt})

        else:
            # Multimodal prompt
            image_detail = "low"  # high/low/auto
            messages.append(generate_message(prompt, image_detail=image_detail))

        if os.getenv("OPENAI_BASE_URL"):  # same decoding as Stage 1: greedy, seeded, thinking off
            text_response = self.client.chat.completions.create(
                model=os.getenv("P2F_MODEL", params["model"]), messages=messages,
                seed=int(os.getenv("P2F_SEED", "0")),  # >>> p2f patch: thinking
                **(dict(temperature=0.6, top_p=0.95, max_tokens=params.get("max_tokens", 250) + 6000, presence_penalty=float(os.getenv("P2F_PRESENCE_PENALTY", "0"))) if os.getenv("P2F_THINKING") == "1"
                   else dict(temperature=0, max_tokens=int(os.getenv("P2F_MAX_TOKENS", params.get("max_tokens", 250))), stop=[stop] if stop else None)),  # >>> p2f patch: s0c
                extra_body=({"top_k": int(os.environ["P2F_TOP_K"])} if os.getenv("P2F_TOP_K") and os.getenv("P2F_THINKING") == "1" else {}) | (  # >>> p2f patch: s0d
                {} if os.getenv("P2F_NO_TEMPLATE_KWARGS") else
                {"chat_template_kwargs": {"enable_thinking": os.getenv("P2F_THINKING") == "1"}}) | (
                {"skip_special_tokens": False} if os.getenv("P2F_THINKING") == "1" else {}))  # >>> p2f patch: s0f
        else:
            text_response = self.client.chat.completions.create(model=params["model"], messages=messages)
        _p2f_fr = getattr(text_response.choices[0], 'finish_reason', None)  # >>> p2f patch: s0g
        if getattr(text_response.choices[0], 'finish_reason', None) == 'length':  # >>> p2f patch: s0 cut-off log
            print(f"[p2f] llm cut off at max_tokens: {str(text_response.choices[0].message.content)[-120:]!r}")
        text_response = text_response.choices[0].message.content
        if os.getenv('P2F_THINKING') == '1':  # >>> p2f patch: s0 drop the reasoning, keep the answer (as in Stage 1)
            import re as _re
            _raw = text_response or ''
            text_response = _re.sub(r'<think>.*?</think>', '', _raw, flags=_re.S)
            text_response = _re.sub(r'<\|channel>.*?<channel\|>', '', text_response, flags=_re.S)  # >>> p2f patch: s0f Gemma 4
            text_response = _re.sub(r'(<\|im_end\|>|<\|endoftext\|>|<turn\|>|<eos>|<end_of_turn>)\s*$', '', text_response)
            _qwen_open = 'qwen' in os.getenv('P2F_MODEL', '').lower() and '</think>' not in _raw
            _gemma_bare = 'gemma' in os.getenv('P2F_MODEL', '').lower() and text_response.lstrip().startswith('thought\n')
            if '<think>' in text_response or '<|channel>' in text_response or _qwen_open or _gemma_bare or _p2f_fr == 'length':  # >>> p2f patch: s0g (was # >>> p2f patch: s0f)
                print(f"[p2f] thinking unclosed, answer dropped ({len(_raw)} chars) reason="
                      f"{'cut off' if _p2f_fr == 'length' else 'bare thought label' if _gemma_bare else 'unclosed'}")
                text_response = ''
            if '</think>' in text_response:  # template opened <think> in the prompt
                text_response = text_response.split('</think>')[-1]
            text_response = text_response.lstrip()
            print(f"[p2f] thinking chars={len(_raw) - len(text_response)} answer={text_response[:80]!r}")
        self.response = text_response

        # Update message history
        if self.keep_message_history:
            self.message_history = messages.copy()
            self.message_history.append({"role": "assistant", "content": text_response})

        if stop is not None:
            text_response = text_response.split(stop)[0]
        return text_response
