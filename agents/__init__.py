"""
Agents package.

ADK web discovers agents via `<package>.agent.root_agent`.
Exposing the `agent` submodule here makes that path resolvable when ADK does:

    agent_module = importlib.import_module("agents")
    root_agent   = agent_module.agent.root_agent
"""

from agents import agent  # exposes agents.agent for ADK web discovery
from agents.orchestrator import root_agent  # convenience re-export

__all__ = ["agent", "root_agent"]
