"""Bounded LangGraph tool loop for AI chat."""

# from langchain_core.messages import AIMessage, HumanMessage, SystemMessage
# from langgraph.graph import END, START, MessagesState, StateGraph
# from langgraph.prebuilt import ToolNode, tools_condition

# from app.core.config import AGENT_MAX_STEPS
# from app.mcp.client import load_tools_and_resources
# from app.schemas.ai_chat import Turn
# from app.services.llm.client import get_chat_model
# from app.services.llm.tools import calculate, current_utc_time
# from app.services.prompts.templates import chat_system_prompt


# async def generate_answer(
#     *,
#     message: str,
#     history: list[Turn],
#     context: str,
#     model_id: str | None = None,
#     region_name: str | None = None,
# ) -> tuple[str, list[str]]:
#     # remote, resources = await load_tools_and_resources()
#     # tools = [current_utc_time, calculate, *remote]
#     # if len({item.name for item in tools}) != len(tools):
#     #     raise ValueError("Duplicate tool names")
#     # model = get_chat_model(model_id=model_id, region_name=region_name).bind_tools(tools)
#     model = get_chat_model(model_id=model_id, region_name=region_name)

#     async def call_model(state: MessagesState):
#         reply = await model.ainvoke(state["messages"])
#         return {"messages": [reply]}

#     graph = StateGraph(MessagesState)
#     graph.add_node("agent", call_model)
#     # graph.add_node("tools", ToolNode(tools))
#     graph.add_edge(START, "agent")
#     # graph.add_conditional_edges("agent", tools_condition, {"tools": "tools", END: END})
#     # graph.add_edge("tools", "agent")
#     compiled = graph.compile()
#     # messages = [SystemMessage(content=chat_system_prompt(context, resources))]
#     messages = [SystemMessage(content=chat_system_prompt(context))]
#     for turn in history:
#         messages.append(
#             HumanMessage(content=turn.content)
#             if turn.role == "user"
#             else AIMessage(content=turn.content)
#         )
#     messages.append(HumanMessage(content=message))
#     result = await compiled.ainvoke(
#         {"messages": messages}, config={"recursion_limit": AGENT_MAX_STEPS * 2 + 2}
#     )
#     answer = result["messages"][-1].content
#     if isinstance(answer, list):
#         answer = "".join(block.get("text", "") for block in answer if isinstance(block, dict))
#     used = [item.name for item in result["messages"] if getattr(item, "type", None) == "tool"]
#     return str(answer).strip(), used


"""Bounded LangGraph tool loop for AI chat."""

from langchain_core.messages import AIMessage, AnyMessage, HumanMessage, SystemMessage
from langgraph.graph import END, START, MessagesState, StateGraph
from langgraph.prebuilt import ToolNode, tools_condition

from app.core.config import AGENT_MAX_STEPS
from app.mcp.client import load_tools_and_resources
from app.schemas.ai_chat import Turn
from app.services.llm.client import get_chat_model
from app.services.llm.tools import calculate, current_utc_time
from app.services.prompts.templates import chat_system_prompt


async def generate_answer(
    *,
    message: str,
    history: list[Turn],
    context: str,
    model_id: str | None = None,
    region_name: str | None = None,
) -> tuple[str, list[str]]:
    remote, resources = await load_tools_and_resources()
    tools = [current_utc_time, calculate, *remote]
    if len({item.name for item in tools}) != len(tools):
        raise ValueError("Duplicate tool names")
    model = get_chat_model(model_id=model_id, region_name=region_name).bind_tools(tools)
    # model = get_chat_model(model_id=model_id, region_name=region_name)

    async def call_model(state: MessagesState):
        reply = await model.ainvoke(state["messages"])
        return {"messages": [reply]}

    graph = StateGraph(MessagesState)
    graph.add_node("agent", call_model)
    graph.add_node("tools", ToolNode(tools))
    graph.add_edge(START, "agent")
    graph.add_conditional_edges("agent", tools_condition, {"tools": "tools", END: END})
    graph.add_edge("tools", "agent")
    compiled = graph.compile()
    # messages = [SystemMessage(content=chat_system_prompt(context, resources))]
    messages: list[AnyMessage] = [
        SystemMessage(content=chat_system_prompt(context, resources))
    ]

    for turn in history:
        messages.append(
            HumanMessage(content=turn.content)
            if turn.role == "user"
            else AIMessage(content=turn.content)
        )

    messages.append(HumanMessage(content=message))

    result = await compiled.ainvoke(
        {"messages": messages}, config={"recursion_limit": AGENT_MAX_STEPS * 2 + 2}
    )

    answer = result["messages"][-1].content
    if isinstance(answer, list):
        answer = "".join(
            block.get("text", "")
            for block in answer
            if isinstance(block, dict)
        )

    used = [
        item.name
        for item in result["messages"]
        if getattr(item, "type", None) == "tool"
    ]

    return str(answer).strip(), used