"""Claude API-powered research agent with tool use."""

from __future__ import annotations

import json
import time
from typing import Any

import anthropic

from src.agent.prompts import SYSTEM_PROMPT, STRATEGY_REVIEW_PROMPT, VERIFICATION_SYSTEM_PROMPT, build_state_context
from src.agent.tools import TOOL_DEFINITIONS, dispatch_tool

# Max characters for a single tool result in conversation history.
# Full results are still returned in iteration_result for logging.
MAX_TOOL_RESULT_CHARS = 1500


def _truncate_tool_result(result_str: str) -> str:
    """Truncate a tool result string for conversation history."""
    if len(result_str) <= MAX_TOOL_RESULT_CHARS:
        return result_str
    # Try to truncate at a valid JSON boundary
    truncated = result_str[:MAX_TOOL_RESULT_CHARS]
    return truncated + '\n... [truncated for context efficiency]"}'


def _api_call_with_retry(client, max_retries=5, **kwargs):
    """Make an API call with exponential backoff on rate limit errors."""
    for attempt in range(max_retries):
        try:
            return client.messages.create(**kwargs)
        except anthropic.RateLimitError as e:
            if attempt == max_retries - 1:
                raise
            wait = min(2 ** attempt * 15, 120)  # 15s, 30s, 60s, 120s
            print(f"  [Rate limited, waiting {wait}s before retry {attempt + 2}/{max_retries}...]", flush=True)
            time.sleep(wait)
        except anthropic.APIStatusError as e:
            if "rate_limit" in str(e).lower() and attempt < max_retries - 1:
                wait = min(2 ** attempt * 15, 120)
                print(f"  [API error (rate limit), waiting {wait}s before retry...]", flush=True)
                time.sleep(wait)
            else:
                raise


class ResearchAgent:
    """Autonomous research agent that uses Claude to reason about the conjecture."""

    def __init__(
        self,
        api_key: str,
        model: str = "claude-sonnet-4-20250514",
        strategy_model: str | None = None,
        max_tool_rounds: int = 15,
    ):
        self.client = anthropic.Anthropic(api_key=api_key)
        self.model = model
        self.strategy_model = strategy_model  # e.g. "claude-opus-4-20250514" for strategic reviews
        self.max_tool_rounds = max_tool_rounds
        self.conversation_history: list[dict] = []

    def reset_conversation(self):
        """Clear conversation history for a fresh research session."""
        self.conversation_history = []

    def run_iteration(self, state_summary: str, research_plan: str = "") -> dict:
        """Run one research iteration: agent reasons, calls tools, analyzes results.

        Conversation is reset each iteration — the state_summary carries all
        context forward, so there's no need to accumulate history across iterations.
        This dramatically reduces input tokens per API call.

        Returns a dict with:
          - reasoning: the agent's text reasoning
          - tool_calls: list of {tool, input, result} dicts
          - conjectures: any conjectures submitted
          - proof_steps: any proof steps submitted
          - summary: brief summary of what was accomplished
        """
        # Fresh conversation each iteration — state summary has all context
        self.reset_conversation()

        context_message = build_state_context(state_summary, research_plan=research_plan)

        self.conversation_history.append({
            "role": "user",
            "content": context_message,
        })

        iteration_result = {
            "reasoning": [],
            "tool_calls": [],
            "conjectures": [],
            "proof_steps": [],
            "summary": "",
        }

        # Run the agent loop (tool use rounds)
        for round_num in range(self.max_tool_rounds):
            response = _api_call_with_retry(
                self.client,
                model=self.model,
                max_tokens=4096,
                system=SYSTEM_PROMPT,
                messages=self.conversation_history,
                tools=TOOL_DEFINITIONS,
            )

            # Process response
            assistant_content = response.content
            self.conversation_history.append({
                "role": "assistant",
                "content": assistant_content,
            })

            # Extract text blocks and tool use blocks
            has_tool_use = False
            tool_results = []

            for block in assistant_content:
                if block.type == "text":
                    iteration_result["reasoning"].append(block.text)
                elif block.type == "tool_use":
                    has_tool_use = True
                    tool_name = block.name
                    tool_input = block.input

                    # Dispatch the tool call
                    result_str = dispatch_tool(tool_name, tool_input)
                    result_data = json.loads(result_str)

                    iteration_result["tool_calls"].append({
                        "tool": tool_name,
                        "input": tool_input,
                        "result": result_data,
                    })

                    # Track conjectures and proof steps
                    if tool_name == "submit_conjecture":
                        iteration_result["conjectures"].append(tool_input)
                    elif tool_name == "submit_proof_step":
                        iteration_result["proof_steps"].append(tool_input)

                    # Truncate result for conversation history to save tokens
                    truncated_result = _truncate_tool_result(result_str)
                    tool_results.append({
                        "type": "tool_result",
                        "tool_use_id": block.id,
                        "content": truncated_result,
                    })

            # If no tool use, we're done with this iteration
            if not has_tool_use:
                break

            # Feed tool results back to the agent
            self.conversation_history.append({
                "role": "user",
                "content": tool_results,
            })

            # Check stop reason
            if response.stop_reason == "end_turn":
                break

        # Generate summary from the last text block
        if iteration_result["reasoning"]:
            iteration_result["summary"] = iteration_result["reasoning"][-1][:500]

        return iteration_result

    def run_verification(self, verification_prompt: str) -> dict:
        """Run a verification iteration focused on falsifying a conjecture.

        Similar to run_iteration but uses the verification system prompt
        and the provided verification-focused user prompt.
        """
        self.reset_conversation()

        self.conversation_history.append({
            "role": "user",
            "content": verification_prompt,
        })

        iteration_result = {
            "reasoning": [],
            "tool_calls": [],
            "conjectures": [],
            "proof_steps": [],
            "summary": "",
        }

        for round_num in range(self.max_tool_rounds):
            response = _api_call_with_retry(
                self.client,
                model=self.model,
                max_tokens=4096,
                system=VERIFICATION_SYSTEM_PROMPT,
                messages=self.conversation_history,
                tools=TOOL_DEFINITIONS,
            )

            assistant_content = response.content
            self.conversation_history.append({
                "role": "assistant",
                "content": assistant_content,
            })

            has_tool_use = False
            tool_results = []

            for block in assistant_content:
                if block.type == "text":
                    iteration_result["reasoning"].append(block.text)
                elif block.type == "tool_use":
                    has_tool_use = True
                    tool_name = block.name
                    tool_input = block.input

                    result_str = dispatch_tool(tool_name, tool_input)
                    result_data = json.loads(result_str)

                    iteration_result["tool_calls"].append({
                        "tool": tool_name,
                        "input": tool_input,
                        "result": result_data,
                    })

                    truncated_result = _truncate_tool_result(result_str)
                    tool_results.append({
                        "type": "tool_result",
                        "tool_use_id": block.id,
                        "content": truncated_result,
                    })

            if not has_tool_use:
                break

            self.conversation_history.append({
                "role": "user",
                "content": tool_results,
            })

            if response.stop_reason == "end_turn":
                break

        if iteration_result["reasoning"]:
            iteration_result["summary"] = iteration_result["reasoning"][-1][:500]

        return iteration_result

    def strategic_review(self, state_summary: str) -> str:
        """Use the strategy model (Opus) for a high-level review of research progress.

        Called periodically (e.g. every 5 iterations) to get deeper reasoning
        about which strategies to pursue next, what's been learned, and what
        the most promising path forward is.
        """
        model = self.strategy_model or self.model
        print(f"  [Strategic review using {model}...]", flush=True)

        response = _api_call_with_retry(
            self.client,
            model=model,
            max_tokens=4096,
            system=STRATEGY_REVIEW_PROMPT,
            messages=[{
                "role": "user",
                "content": state_summary,
            }],
        )
        return response.content[0].text

    def critique_conjecture(self, conjecture: str, evidence: str) -> str:
        """Use a separate Claude call to critique a conjecture."""
        model = self.strategy_model or self.model
        response = _api_call_with_retry(
            self.client,
            model=model,
            max_tokens=4096,
            messages=[{
                "role": "user",
                "content": (
                    f"You are a rigorous mathematical reviewer. Critique this conjecture:\n\n"
                    f"**Conjecture**: {conjecture}\n\n"
                    f"**Evidence**: {evidence}\n\n"
                    f"Identify:\n"
                    f"1. Logical gaps or unstated assumptions\n"
                    f"2. Potential counterexamples to check\n"
                    f"3. Whether the evidence actually supports the claim\n"
                    f"4. What additional evidence would strengthen or refute it\n"
                    f"Be specific and rigorous."
                ),
            }],
        )
        return response.content[0].text

    def generate_proof_sketch(self, conjecture: str, evidence: str) -> str:
        """Ask the agent to generate a proof sketch for a conjecture."""
        model = self.strategy_model or self.model
        response = _api_call_with_retry(
            self.client,
            model=model,
            max_tokens=8192,
            system=SYSTEM_PROMPT,
            messages=[{
                "role": "user",
                "content": (
                    f"Generate a rigorous proof sketch for this conjecture:\n\n"
                    f"**Conjecture**: {conjecture}\n\n"
                    f"**Evidence**: {evidence}\n\n"
                    f"Structure your proof as numbered steps, each with:\n"
                    f"- Statement: what is being claimed\n"
                    f"- Justification: computation, theorem reference, or deduction from prior steps\n"
                    f"- Details: the mathematical argument\n\n"
                    f"Be completely rigorous. Flag any steps you cannot fully justify."
                ),
            }],
        )
        return response.content[0].text
