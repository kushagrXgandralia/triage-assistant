"""Reads the data files. FolderStorage and S3Storage have the same methods, so the rest of the app can't tell which it has."""
import json
from pathlib import Path

import boto3
from botocore.config import Config
from botocore.exceptions import BotoCoreError, ClientError

from .. import messages
from .errors import AppError


class FolderStorage:
    def __init__(self, root: str | Path = "data"):
        self.root = Path(root)

    def read(self, key: str) -> str | None:
        path = self.root / key
        return path.read_text() if path.is_file() else None

    def files(self, prefix: str) -> list[str]:
        return sorted(p.relative_to(self.root).as_posix() for p in (self.root / prefix).glob("*") if p.is_file())

    def folders(self, prefix: str) -> list[str]:
        return sorted(p.name for p in (self.root / prefix).iterdir() if p.is_dir())


class S3Storage:
    """Real S3, or a fake one if AWS_ENDPOINT_URL is set."""

    def __init__(self, bucket: str, client=None):
        self.bucket = bucket
        self.client = client or boto3.client("s3", config=Config(s3={"addressing_style": "path"}))

    def read(self, key: str) -> str | None:
        try:
            return self.client.get_object(Bucket=self.bucket, Key=key)["Body"].read().decode()
        except ClientError as e:
            if e.response["Error"]["Code"] == "NoSuchKey":
                return None
            raise AppError(messages.STORAGE_FAILED, problem=e.response["Error"]["Code"]) from e
        except BotoCoreError as e:
            raise AppError(messages.STORAGE_FAILED, problem=type(e).__name__) from e

    def files(self, prefix: str) -> list[str]:
        return sorted(item["Key"] for page in self._pages(prefix) for item in page.get("Contents", []))

    def folders(self, prefix: str) -> list[str]:
        return sorted(item["Prefix"].split("/")[-2] for page in self._pages(prefix) for item in page.get("CommonPrefixes", []))

    def _pages(self, prefix: str) -> list[dict]:
        try:
            pages = self.client.get_paginator("list_objects_v2").paginate(Bucket=self.bucket, Prefix=f"{prefix}/", Delimiter="/")
            return list(pages)
        except (ClientError, BotoCoreError) as e:
            raise AppError(messages.STORAGE_FAILED, problem=type(e).__name__) from e


def read_json(storage, key: str):
    """The parsed file, or None if there is no such file."""
    text = storage.read(key)
    return None if text is None else json.loads(text)


def read_report(storage, case: str) -> dict:
    report = read_json(storage, f"cases/{case}/report.json")
    if report is None:
        raise AppError(messages.CASE_NOT_FOUND, case=case)
    return report
