"""S3Storage with fake S3 replies. The real check against LocalStack is described in local-deployment/readme.md."""
import io

import boto3
import pytest
from botocore.exceptions import EndpointConnectionError
from botocore.stub import Stubber

from triage.lib.errors import AppError
from triage.lib.storage import FolderStorage, S3Storage


@pytest.fixture
def s3():
    client = boto3.client("s3", region_name="us-east-1", aws_access_key_id="test", aws_secret_access_key="test")
    with Stubber(client) as stub:
        yield S3Storage("bucket", client), stub


def test_reads_a_file(s3):
    storage, stub = s3
    stub.add_response("get_object", {"Body": io.BytesIO(b"hello")}, {"Bucket": "bucket", "Key": "a.txt"})
    assert storage.read("a.txt") == "hello"


def test_a_missing_file_is_none_in_both(s3, tmp_path):
    storage, stub = s3
    stub.add_client_error("get_object", "NoSuchKey")
    assert storage.read("a.txt") is None and FolderStorage(tmp_path).read("a.txt") is None


def test_s3_being_down_is_an_error_not_missing_data(s3, monkeypatch):
    storage, stub = s3
    stub.add_client_error("get_object", "AccessDenied")
    with pytest.raises(AppError) as e:
        storage.read("a.txt")
    assert e.value.code == "E-204"

    def no_connection(**_):
        raise EndpointConnectionError(endpoint_url="x")
    monkeypatch.setattr(storage.client, "get_object", no_connection)
    with pytest.raises(AppError) as e:
        storage.read("a.txt")
    assert e.value.code == "E-204"


def test_lists_files_and_folders(s3):
    storage, stub = s3
    page = {"Contents": [{"Key": "x/b.json"}, {"Key": "x/a.json"}], "CommonPrefixes": [{"Prefix": "x/two/"}, {"Prefix": "x/one/"}]}
    asked = {"Bucket": "bucket", "Prefix": "x/", "Delimiter": "/"}
    stub.add_response("list_objects_v2", page, asked)
    stub.add_response("list_objects_v2", page, asked)
    assert storage.files("x") == ["x/a.json", "x/b.json"] and storage.folders("x") == ["one", "two"]
