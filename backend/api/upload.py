import asyncio
import logging
import tempfile
import uuid
from pathlib import Path

from botocore.exceptions import BotoCoreError, ClientError
from fastapi import (
    APIRouter,
    File,
    Form,
    HTTPException,
    UploadFile,
)

from backend.models.document import Document
from backend.rag.ingest import IngestionService
from backend.services.document_service import create_document
from backend.storage.s3 import S3ConfigurationError, upload_bytes


router = APIRouter()
logger = logging.getLogger(__name__)

SUPPORTED_EXTENSIONS = {
    ".pdf",
    ".docx",
    ".txt",
    ".csv",
    ".xlsx",
    ".xls",
}


def _sanitize_filename(filename: str) -> str:
    filename = filename.replace("\\", "/").rsplit("/", 1)[-1]
    filename = "".join(character for character in filename if character.isprintable()).strip()

    if filename in {"", ".", ".."}:
        raise HTTPException(status_code=400, detail="Invalid filename.")

    return filename


@router.post("/upload")
async def upload_file(
    file: UploadFile = File(...),
    user_id: str = Form("default_user"),
):

    if not file.filename:
        raise HTTPException(
            status_code=400,
            detail="No file uploaded."
        )

    filename = _sanitize_filename(file.filename)
    extension = Path(filename).suffix.lower()

    if extension not in SUPPORTED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file type: {extension}"
        )

    contents = await file.read()
    document_id = uuid.uuid4().hex
    s3_key = f"{user_id}/{document_id}/{filename}"
    temporary_path = None

    try:
        with tempfile.NamedTemporaryFile(
            mode="wb",
            suffix=extension,
            delete=False,
        ) as temporary_file:
            temporary_path = Path(temporary_file.name)
            temporary_file.write(contents)

        try:
            await asyncio.to_thread(
                upload_bytes,
                s3_key,
                contents,
                file.content_type,
            )
        except (BotoCoreError, ClientError, S3ConfigurationError) as exc:
            logger.exception("Failed to upload document to S3: %s", s3_key)
            raise HTTPException(
                status_code=502,
                detail="Failed to store uploaded document in S3.",
            ) from exc

        ingestor = IngestionService()
        result = ingestor.ingest_file(
            str(temporary_path),
            user_id=user_id,
            document_id=document_id,
        )

        doc = Document(
            user_id=user_id,
            document_id=result["document_id"],
            filename=filename,
            vector_count=result["vectors_uploaded"],
            s3_key=s3_key,
        )

        mongo_id = await create_document(doc)

        result["mongo_document_id"] = mongo_id
        result["s3_key"] = s3_key

        return result
    finally:
        if temporary_path is not None:
            temporary_path.unlink(missing_ok=True)