import asyncio
from typing import List

from backend.db.mongo import db
from backend.models.document import Document
from backend.storage.s3 import delete_object


async def create_document(
    doc_data: Document,
) -> str:

    collection = db["documents"]

    result = await collection.insert_one(
        doc_data.model_dump()
    )

    return str(result.inserted_id)


async def get_documents_by_user(
    user_id: str,
) -> List[dict]:

    collection = db["documents"]

    cursor = collection.find(
        {"user_id": user_id}
    ).sort("created_at", -1)

    documents = await cursor.to_list(
        length=1000
    )

    for document in documents:
        document["_id"] = str(document["_id"])

    return documents


async def get_document_namespace(user_id: str) -> str:
    documents = await get_documents_by_user(user_id)
    document_ids = sorted(
        document["document_id"]
        for document in documents
        if document.get("document_id")
    )
    return ",".join(document_ids) or "no_documents"


async def delete_document(
    document_id: str,
) -> bool:

    collection = db["documents"]

    document = await collection.find_one(
        {"document_id": document_id}
    )

    if document is None:
        return False

    s3_key = document.get("s3_key")
    if s3_key:
        await asyncio.to_thread(delete_object, s3_key)

    result = await collection.delete_one(
        {"_id": document["_id"]}
    )

    return result.deleted_count > 0