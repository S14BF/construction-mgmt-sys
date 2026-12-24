from pathlib import Path, PurePosixPath
from urllib.parse import quote

import boto3
from botocore.exceptions import BotoCoreError, ClientError
from flask import current_app


class DocumentStorageError(RuntimeError):
    pass


def storage_provider():
    provider = current_app.config["DOCUMENT_STORAGE_PROVIDER"]
    if provider not in {"local", "s3"}:
        raise DocumentStorageError("Unsupported document storage provider")
    return provider


def _local_root():
    configured_root = Path(current_app.config["DOCUMENT_STORAGE_LOCAL_ROOT"])
    if not configured_root.is_absolute():
        configured_root = Path(current_app.root_path).parent / configured_root
    return configured_root.resolve()


def local_file_path(storage_key):
    if "\\" in storage_key:
        raise DocumentStorageError("Invalid document storage key")
    key_path = PurePosixPath(storage_key)
    if key_path.is_absolute() or not key_path.parts or ".." in key_path.parts:
        raise DocumentStorageError("Invalid document storage key")

    root = _local_root()
    file_path = root.joinpath(*key_path.parts).resolve()
    try:
        file_path.relative_to(root)
    except ValueError as exc:
        raise DocumentStorageError("Invalid document storage key") from exc
    return file_path


def _s3_client():
    bucket = current_app.config.get("S3_BUCKET")
    if not bucket:
        raise DocumentStorageError("S3_BUCKET is required for S3 storage")

    client = current_app.extensions.get("document_s3_client")
    if client is None:
        try:
            client = boto3.client(
                "s3",
                endpoint_url=current_app.config.get("S3_ENDPOINT_URL"),
                aws_access_key_id=current_app.config.get("S3_ACCESS_KEY_ID"),
                aws_secret_access_key=current_app.config.get("S3_SECRET_ACCESS_KEY"),
                region_name=current_app.config.get("S3_REGION") or "auto",
            )
        except BotoCoreError as exc:
            raise DocumentStorageError("Could not configure S3 storage") from exc
        current_app.extensions["document_s3_client"] = client
    return client, bucket


def store_document(storage_key, content, content_type):
    if storage_provider() == "local":
        file_path = local_file_path(storage_key)
        try:
            file_path.parent.mkdir(parents=True, exist_ok=True)
            with file_path.open("xb") as target:
                target.write(content)
        except OSError as exc:
            raise DocumentStorageError("Could not store document locally") from exc
        return

    client, bucket = _s3_client()
    try:
        client.put_object(
            Bucket=bucket,
            Key=storage_key,
            Body=content,
            ContentType=content_type,
        )
    except (BotoCoreError, ClientError) as exc:
        raise DocumentStorageError("Could not store document in S3") from exc


def delete_document(storage_key):
    if storage_provider() == "local":
        try:
            local_file_path(storage_key).unlink(missing_ok=True)
        except OSError as exc:
            raise DocumentStorageError("Could not delete local document") from exc
        return

    client, bucket = _s3_client()
    try:
        client.delete_object(Bucket=bucket, Key=storage_key)
    except (BotoCoreError, ClientError) as exc:
        raise DocumentStorageError("Could not delete document from S3") from exc


def create_s3_download_url(storage_key, content_type, filename, disposition):
    ttl = current_app.config["DOCUMENT_URL_TTL_SECONDS"]
    if not 1 <= ttl <= 900:
        raise DocumentStorageError("Document URL expiry must be between 1 and 900 seconds")

    client, bucket = _s3_client()
    safe_filename = quote(filename, safe="")
    try:
        return client.generate_presigned_url(
            "get_object",
            Params={
                "Bucket": bucket,
                "Key": storage_key,
                "ResponseContentType": content_type,
                "ResponseContentDisposition": (
                    f"{disposition}; filename*=UTF-8''{safe_filename}"
                ),
            },
            ExpiresIn=ttl,
        )
    except (BotoCoreError, ClientError) as exc:
        raise DocumentStorageError("Could not create a signed document URL") from exc
