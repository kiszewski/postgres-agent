"""LangGraph Studio entry point — exports the SQL agent."""

from postgres_agent.agent import build_agent

agent = build_agent(hitl=False)
