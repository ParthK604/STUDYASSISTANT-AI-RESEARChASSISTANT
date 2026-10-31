from fastapi import APIRouter
from pydantic import BaseModel

from backend.services.agent_service import run_agent
from backend.services.document_service import get_document_namespace


routerq = APIRouter()


class QueryRequest(BaseModel):
    user_id: str = "default_user"
    question: str
    document_namespace: str | None = None


@routerq.post("/query")
async def query(req: QueryRequest):
    document_namespace = req.document_namespace or await get_document_namespace(
        req.user_id
    )

    response = await run_agent(
        user_id=req.user_id,
        query=req.question,
        document_namespace=document_namespace,
    )

    return response["answer"]