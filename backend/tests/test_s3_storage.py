import asyncio
from io import BytesIO
from pathlib import Path
from types import SimpleNamespace

import pytest
from botocore.exceptions import ClientError
from fastapi import HTTPException, UploadFile

from backend.api import upload as upload_api
from backend.services import document_service
from backend.storage import s3


def test_s3_helpers_use_configured_bucket_and_tempfile(monkeypatch, tmp_path) -> None:
    calls = []

    class FakeClient:
        def put_object(self, **kwargs):
            calls.append(("put", kwargs))

        def download_fileobj(self, bucket, key, file_object):
            calls.append(("download", bucket, key))
            file_object.write(b"stored bytes")

        def delete_object(self, **kwargs):
            calls.append(("delete", kwargs))

    original_named_temporary_file = s3.NamedTemporaryFile
    monkeypatch.setattr(s3, "_client", FakeClient())
    monkeypatch.setenv("S3_BUCKET", "studyai-uploads")
    monkeypatch.setattr(
        s3,
        "NamedTemporaryFile",
        lambda **kwargs: original_named_temporary_file(dir=tmp_path, **kwargs),
    )

    s3.upload_bytes("user/document/notes.pdf", b"pdf bytes", "application/pdf")
    downloaded_path = Path(s3.download_to_tempfile("user/document/notes.pdf"))
    s3.delete_object("user/document/notes.pdf")

    assert calls[0] == (
        "put",
        {
            "Bucket": "studyai-uploads",
            "Key": "user/document/notes.pdf",
            "Body": b"pdf bytes",
            "ContentType": "application/pdf",
        },
    )
    assert calls[1] == ("download", "studyai-uploads", "user/document/notes.pdf")
    assert downloaded_path.suffix == ".pdf"
    assert downloaded_path.read_bytes() == b"stored bytes"
    assert calls[2] == (
        "delete",
        {"Bucket": "studyai-uploads", "Key": "user/document/notes.pdf"},
    )
    downloaded_path.unlink()


def test_s3_client_is_lazy_and_uses_localstack_configuration(monkeypatch) -> None:
    client = object()
    calls = []

    def create_client(service, **kwargs):
        calls.append((service, kwargs))
        return client

    monkeypatch.setenv("AWS_ENDPOINT_URL", "http://localstack:4566")
    monkeypatch.setenv("AWS_DEFAULT_REGION", "us-east-1")
    monkeypatch.setattr(s3, "_client", None)
    monkeypatch.setattr(s3.boto3, "client", create_client)

    assert calls == []
    assert s3._get_client() is client
    assert s3._get_client() is client
    assert len(calls) == 1
    assert calls[0][0] == "s3"
    assert calls[0][1]["endpoint_url"] == "http://localstack:4566"
    assert calls[0][1]["region_name"] == "us-east-1"
    assert calls[0][1]["config"].s3 == {"addressing_style": "path"}


def test_upload_stores_s3_object_before_ingesting_tempfile(monkeypatch, tmp_path) -> None:
    calls = {}
    monkeypatch.setattr(upload_api.tempfile, "tempdir", str(tmp_path))

    def upload_bytes(key, data, content_type):
        calls["s3"] = (key, data, content_type)

    class Ingestor:
        def ingest_file(self, file_path, user_id, document_id):
            path = Path(file_path)
            calls["temp_exists_during_ingest"] = path.exists()
            calls["ingest"] = (user_id, document_id)
            return {
                "status": "success",
                "document_id": document_id,
                "vectors_uploaded": 2,
            }

    async def create_document(document):
        calls["document"] = document
        return "mongo-id"

    monkeypatch.setattr(upload_api, "upload_bytes", upload_bytes)
    monkeypatch.setattr(upload_api, "IngestionService", Ingestor)
    monkeypatch.setattr(upload_api, "create_document", create_document)

    response = asyncio.run(
        upload_api.upload_file(
            UploadFile(filename="notes.pdf", file=BytesIO(b"pdf bytes")),
            user_id="user-1",
        )
    )

    key, data, content_type = calls["s3"]
    assert key.startswith("user-1/")
    assert key.endswith("/notes.pdf")
    assert data == b"pdf bytes"
    assert content_type is None
    assert calls["temp_exists_during_ingest"] is True
    assert calls["ingest"][0] == "user-1"
    assert calls["ingest"][1] == response["document_id"]
    assert calls["document"].s3_key == key
    assert response["s3_key"] == key
    assert list(tmp_path.iterdir()) == []


def test_s3_upload_failure_does_not_start_ingestion(monkeypatch, tmp_path) -> None:
    monkeypatch.setattr(upload_api.tempfile, "tempdir", str(tmp_path))

    def fail_upload(*args):
        raise ClientError(
            {"Error": {"Code": "AccessDenied", "Message": "upload denied"}},
            "PutObject",
        )

    def unexpected_ingestion():
        pytest.fail("Ingestion must not run when S3 upload fails.")

    monkeypatch.setattr(upload_api, "upload_bytes", fail_upload)
    monkeypatch.setattr(upload_api, "IngestionService", unexpected_ingestion)

    with pytest.raises(HTTPException) as error:
        asyncio.run(
            upload_api.upload_file(
                UploadFile(filename="notes.pdf", file=BytesIO(b"pdf bytes")),
                user_id="user-1",
            )
        )

    assert error.value.status_code == 502
    assert "S3" in error.value.detail
    assert list(tmp_path.iterdir()) == []


def test_delete_document_removes_s3_object_before_mongo_record(monkeypatch) -> None:
    calls = []

    class FakeCollection:
        async def find_one(self, query):
            return {"_id": "mongo-id", "s3_key": "user-1/document-1/notes.pdf"}

        async def delete_one(self, query):
            calls.append(("mongo", query))
            return SimpleNamespace(deleted_count=1)

    class FakeDatabase:
        def __getitem__(self, name):
            assert name == "documents"
            return FakeCollection()

    monkeypatch.setattr(document_service, "db", FakeDatabase())
    monkeypatch.setattr(
        document_service,
        "delete_object",
        lambda key: calls.append(("s3", key)),
    )

    result = asyncio.run(document_service.delete_document("document-1"))

    assert result is True
    assert calls == [
        ("s3", "user-1/document-1/notes.pdf"),
        ("mongo", {"_id": "mongo-id"}),
    ]
