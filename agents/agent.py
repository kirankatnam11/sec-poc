"""
ADK web entry point.

The ADK web server discovers agents by importing each app package and then
accessing `<package>.agent.root_agent`. This file satisfies that contract:

    importlib.import_module("agents")       → agents package
    agent_module.agent.root_agent           → this module's root_agent

Nothing else lives here. All logic stays in orchestrator.py.
"""

from agents.orchestrator import root_agent  # noqa: F401

__all__ = ["root_agent"]
