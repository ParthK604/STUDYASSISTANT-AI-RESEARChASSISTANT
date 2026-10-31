from langchain_core.messages import (
    AIMessage,
    HumanMessage,
)

from backend.graph.graph import app
from backend.services.message_service import (
    create_message,
    get_recent_messages_by_user,
)
from backend.models.message import Message
from backend.services.cache_service import get_cached_answer, set_cached_answer



async def run_agent(
    user_id: str,
    query: str,
    document_namespace: str = "user_documents",
) -> dict:
    cached_answer = await get_cached_answer(
        user_id=user_id,
        query=query,
        document_namespace=document_namespace,
    )
    if cached_answer is not None:
        await create_message(Message(user_id=user_id, role="user", content=query))
        await create_message(Message(user_id=user_id, role="assistant", content=cached_answer))
        return {"answer": cached_answer}

    previous_messages = (
        await get_recent_messages_by_user(
            user_id=user_id,
            limit=10,
        )
    )

    langchain_messages = []

    for message in previous_messages:

        if message["role"] == "user":

            langchain_messages.append(
                HumanMessage(
                    content=message["content"]
                )
            )

        else:

            langchain_messages.append(
                AIMessage(
                    content=message["content"]
                )
            )

    langchain_messages.append(
        HumanMessage(content=query)
    )

    state = {
        "user_query": query,
        "user_id": user_id,
        "messages": langchain_messages,
        "tool_calls": [],
        "tool_results": [],
        "final_answer": "",
        "iterations": 0,
    }

    

    result = app.invoke(state)

    final_answer = (
        result["messages"][-1].content
    )



    await create_message(
        Message(
            user_id=user_id,
            role="user",
            content=query,
        )
    )

    await create_message(
        Message(
            user_id=user_id,
            role="assistant",
            content=final_answer,
        )
    )

    await set_cached_answer(
        user_id=user_id,
        query=query,
        answer=final_answer,
        document_namespace=document_namespace,
    )

    return {
        "answer": final_answer,
    }