import os
from pathlib import Path
from tempfile import NamedTemporaryFile
from threading import Lock

import boto3
from botocore.client import BaseClient
from botocore.config import Config


class S3ConfigurationError(RuntimeError):
    pass


_client: BaseClient | None = None
_client_lock = Lock()


def _get_client() -> BaseClient:
    global _client

    if _client is None:
        with _client_lock:
            if _client is None:
                _client = boto3.client(
                    "s3",
                    endpoint_url=os.getenv("AWS_ENDPOINT_URL") or None,
                    region_name=os.getenv("AWS_DEFAULT_REGION") or None,
                    config=Config(s3={"addressing_style": "path"}),
                )

    return _client


def _get_bucket_name() -> str:
    bucket = os.getenv("S3_BUCKET")
    if not bucket:
        raise S3ConfigurationError("S3_BUCKET environment variable is required.")
    return bucket


def upload_bytes(key: str, data: bytes, content_type: str | None) -> None:
    request = {
        "Bucket": _get_bucket_name(),
        "Key": key,
        "Body": data,
    }
    if content_type:
        request["ContentType"] = content_type

    _get_client().put_object(**request)


def download_to_tempfile(key: str) -> str:
    temporary_path = None
    try:
        with NamedTemporaryFile(
            mode="wb",
            suffix=Path(key).suffix,
            delete=False,
        ) as temporary_file:
            temporary_path = temporary_file.name
            _get_client().download_fileobj(
                _get_bucket_name(),
                key,
                temporary_file,
            )

        return temporary_path
    except Exception:
        if temporary_path is not None:
            Path(temporary_path).unlink(missing_ok=True)
        raise


def delete_object(key: str) -> None:
    _get_client().delete_object(
        Bucket=_get_bucket_name(),
        Key=key,
    )
