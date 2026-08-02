"""
BaseAgent — the shared backbone for every Cravent AI agent.

Each concrete agent (Lead Intelligence, Research, Proposal, Communication)
subclasses BaseAgent and supplies its role/goal/backstory and tools. The base
class handles the repetitive, production-critical plumbing:

  * building a CrewAI ``Agent`` with the configured LLM (cached per instance),
  * running a single task as a one-agent ``Crew`` with **structured Pydantic
    output** (no free-form responses — a hard requirement of the spec),
  * timing the run and emitting a structured log line,
  * converting CrewAI/LLM failures into a clean ``AgentError``.

Subclasses typically expose a high-level method (e.g. ``qualify(lead)``) that
constructs the task description and calls ``self.run_task(...)``.
"""

from __future__ import annotations

import time
from abc import ABC, abstractmethod
from typing import Any, Optional, Sequence, TypeVar

from crewai import Agent, Crew, Process, Task
from pydantic import BaseModel

from app.core.exceptions import AgentError
from app.core.llm import get_llm
from app.core.logging_config import get_logger

logger = get_logger(__name__)

# Output schema type — every task returns a validated Pydantic model.
TOutput = TypeVar("TOutput", bound=BaseModel)


class BaseAgent(ABC):
    """Abstract base for all Cravent agents."""

    #: Human-readable name used in logs and activity records.
    name: str = "base_agent"

    #: Per-agent temperature override (None => use global default).
    temperature: Optional[float] = None

    #: Per-agent output-token cap (None => use global LLM_MAX_TOKENS). Agents that
    #: emit long structured output (e.g. proposals) raise this.
    max_output_tokens: Optional[int] = None

    #: Cap on the agent's internal reasoning iterations (cost & safety guard).
    max_iterations: int = 5

    def __init__(self) -> None:
        self._agent: Optional[Agent] = None

    # --- Subclasses must define the agent's persona ----------------------
    @property
    @abstractmethod
    def role(self) -> str:
        """Short professional role, e.g. 'Lead Qualification Specialist'."""

    @property
    @abstractmethod
    def goal(self) -> str:
        """The agent's objective in one or two sentences."""

    @property
    @abstractmethod
    def backstory(self) -> str:
        """Context that primes the agent's behavior and domain expertise."""

    @property
    def tools(self) -> Sequence[Any]:
        """Tools available to the agent (default: none)."""
        return ()

    # --- Agent construction ----------------------------------------------
    def build_agent(self) -> Agent:
        """Construct (once) and return the underlying CrewAI Agent."""
        if self._agent is None:
            self._agent = Agent(
                role=self.role,
                goal=self.goal,
                backstory=self.backstory,
                llm=get_llm(
                    temperature=self.temperature,
                    max_tokens=self.max_output_tokens,
                ),
                tools=list(self.tools),
                allow_delegation=False,  # orchestration is explicit, not agent-driven
                max_iter=self.max_iterations,
                verbose=False,
            )
        return self._agent

    # --- Task execution with structured output ---------------------------
    def run_task(
        self,
        *,
        description: str,
        expected_output: str,
        output_schema: type[TOutput],
        inputs: Optional[dict[str, Any]] = None,
    ) -> TOutput:
        """Run a single task and return its validated Pydantic output.

        Args:
            description: The full task prompt for the agent.
            expected_output: A description of the required output shape (CrewAI
                uses this to steer the model toward the schema).
            output_schema: The Pydantic model the result is parsed into.
            inputs: Optional values interpolated into the task by CrewAI.

        Returns:
            An instance of ``output_schema`` populated by the agent.

        Raises:
            AgentError: if the agent fails or returns unparseable output.
        """
        agent = self.build_agent()
        task = Task(
            description=description,
            expected_output=expected_output,
            agent=agent,
            output_pydantic=output_schema,
        )
        crew = Crew(
            agents=[agent],
            tasks=[task],
            process=Process.sequential,
            verbose=False,
        )

        started = time.perf_counter()
        try:
            result = crew.kickoff(inputs=inputs or {})
        except Exception as exc:  # noqa: BLE001 - normalize any LLM/tool failure
            elapsed_ms = int((time.perf_counter() - started) * 1000)
            logger.error("[%s] failed after %dms: %s", self.name, elapsed_ms, exc)
            raise AgentError(
                f"Agent '{self.name}' failed to complete its task.",
                details=str(exc),
            ) from exc

        elapsed_ms = int((time.perf_counter() - started) * 1000)
        parsed = getattr(result, "pydantic", None)
        if not isinstance(parsed, output_schema):
            logger.error("[%s] returned no valid %s output. Raw: %s",
                         self.name, output_schema.__name__, getattr(result, "raw", ""))
            raise AgentError(
                f"Agent '{self.name}' did not return valid "
                f"{output_schema.__name__} output."
            )

        logger.info("[%s] completed in %dms -> %s",
                    self.name, elapsed_ms, output_schema.__name__)
        return parsed
