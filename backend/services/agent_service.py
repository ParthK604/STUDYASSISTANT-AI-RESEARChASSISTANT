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
from backend.guardrails.guardrail_service import (
    validate_agent_input,
    validate_agent_output,
)


UNSAFE_REQUEST_MESSAGE = (
    "I can't help with that request because it may be unsafe. "
    "Please rephrase it for a safe, educational purpose."
)
INVALID_REQUEST_MESSAGE = "I couldn't process that request: {}"
INVALID_RESPONSE_MESSAGE = (
    "I couldn't provide a response that passed safety validation. "
    "Please try rephrasing your request."
)


async def _save_exchange(user_id: str, query: str, answer: str) -> None:
    await create_message(Message(user_id=user_id, role="user", content=query))
    await create_message(Message(user_id=user_id, role="assistant", content=answer))



async def run_agent(
    user_id: str,
    query: str,
    document_namespace: str = "user_documents",
) -> dict:
    input_error = validate_agent_input(query)
    if input_error:
        if input_error == "Unsafe query detected.":
            answer = UNSAFE_REQUEST_MESSAGE
        else:
            answer = INVALID_REQUEST_MESSAGE.format(input_error)
        await _save_exchange(user_id, query, answer)
        return {"answer": answer}

    cached_answer = await get_cached_answer(
        user_id=user_id,
        query=query,
        document_namespace=document_namespace,
    )
    if cached_answer is not None:
        if validate_agent_output(cached_answer):
            await _save_exchange(user_id, query, INVALID_RESPONSE_MESSAGE)
            return {"answer": INVALID_RESPONSE_MESSAGE}

        await _save_exchange(user_id, query, cached_answer)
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

    output_error = validate_agent_output(final_answer)
    if output_error:
        final_answer = INVALID_RESPONSE_MESSAGE


    await _save_exchange(user_id, query, final_answer)

    if output_error is None:
        await set_cached_answer(
            user_id=user_id,
            query=query,
            answer=final_answer,
            document_namespace=document_namespace,
        )

    return {
        "answer": final_answer,
    }