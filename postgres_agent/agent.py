import os

from langchain.agents import create_agent
from langchain.agents.middleware import HumanInTheLoopMiddleware
from langchain.chat_models import init_chat_model
from langgraph.checkpoint.memory import InMemorySaver

from postgres_agent.config import Settings, get_settings
from postgres_agent.prompts import build_system_prompt
from postgres_agent.tools import create_sql_tools


def build_model(settings: Settings | None = None):
    settings = settings or get_settings()
    if not settings.google_api_key:
        raise ValueError("GOOGLE_API_KEY is required to run the agent")
    os.environ["GOOGLE_API_KEY"] = settings.google_api_key
    return init_chat_model(f"google_genai:{settings.google_model}")


def build_agent(*, hitl: bool = False, settings: Settings | None = None):
    settings = settings or get_settings()
    model = build_model(settings)
    tools = create_sql_tools(model, settings)
    system_prompt = build_system_prompt(top_k=settings.agent_top_k)

    kwargs: dict = {
        "model": model,
        "tools": tools,
        "system_prompt": system_prompt,
    }

    if hitl:
        kwargs["middleware"] = [
            HumanInTheLoopMiddleware(
                interrupt_on={"sql_db_query": True},
                description_prefix="Tool execution pending approval",
            ),
        ]
        kwargs["checkpointer"] = InMemorySaver()

    return create_agent(**kwargs)
