import traceback
from unittest.mock import Mock

import pytest
from botocore.exceptions import ClientError

from huginn.elt.ingestion.connectors.yc_secret_store import SecretsManagerYcKeyStore

_SECRET_ARN = "arn:aws:secretsmanager:eu-north-1:123456789012:secret:huginn/yc-aB1cD2"


def test_client_is_lazy_and_uses_the_secret_region_and_bounded_requests(monkeypatch):
    client = Mock()
    client.get_secret_value.return_value = {"SecretString": "  current-key\n"}
    make_client = Mock(return_value=client)
    monkeypatch.setattr(
        "huginn.elt.ingestion.connectors.yc_secret_store.boto3.client", make_client
    )
    store = SecretsManagerYcKeyStore(_SECRET_ARN)
    make_client.assert_not_called()

    assert store.read() == "current-key"
    args, kwargs = make_client.call_args
    assert args == ("secretsmanager",)
    assert kwargs["region_name"] == "eu-north-1"
    assert kwargs["config"].connect_timeout == 3
    assert kwargs["config"].read_timeout == 5
    assert kwargs["config"].retries == {
        "mode": "standard",
        "total_max_attempts": 2,
    }
    client.get_secret_value.assert_called_once_with(SecretId=_SECRET_ARN)

    store.write(" updated-key ")
    make_client.assert_called_once()
    client.put_secret_value.assert_called_once_with(
        SecretId=_SECRET_ARN, SecretString="updated-key"
    )


def test_first_write_creates_the_client_when_needed(monkeypatch):
    client = Mock()
    make_client = Mock(return_value=client)
    monkeypatch.setattr(
        "huginn.elt.ingestion.connectors.yc_secret_store.boto3.client", make_client
    )
    SecretsManagerYcKeyStore(_SECRET_ARN).write("new-key")
    make_client.assert_called_once()
    client.put_secret_value.assert_called_once_with(
        SecretId=_SECRET_ARN, SecretString="new-key"
    )


@pytest.mark.parametrize("value", [{}, {"SecretString": "  "}])
def test_read_empty_value(value):
    client = Mock()
    client.get_secret_value.return_value = value
    assert SecretsManagerYcKeyStore(_SECRET_ARN, client=client).read() is None


def test_read_treats_missing_current_version_as_empty():
    client = Mock()
    client.get_secret_value.side_effect = ClientError(
        {"Error": {"Code": "ResourceNotFoundException", "Message": "missing version"}},
        "GetSecretValue",
    )
    assert SecretsManagerYcKeyStore(_SECRET_ARN, client=client).read() is None


@pytest.mark.parametrize("operation", ["read", "write"])
def test_sdk_failures_do_not_expose_key_details(operation):
    client = Mock()
    failure = ClientError(
        {
            "Error": {
                "Code": "AccessDeniedException",
                "Message": "sensitive-provider-key",
            }
        },
        "AccessSecret",
    )
    client.get_secret_value.side_effect = failure
    client.put_secret_value.side_effect = failure
    store = SecretsManagerYcKeyStore(_SECRET_ARN, client=client)
    with pytest.raises(RuntimeError) as raised:
        if operation == "read":
            store.read()
        else:
            store.write("sensitive-input-key")
    output = "".join(traceback.format_exception(raised.value))
    assert "sensitive-provider-key" not in output
    assert "sensitive-input-key" not in str(raised.value)
    assert raised.value.__suppress_context__


def test_client_creation_failure_is_sanitized(monkeypatch):
    make_client = Mock(side_effect=OSError("sensitive-credential-details"))
    monkeypatch.setattr(
        "huginn.elt.ingestion.connectors.yc_secret_store.boto3.client", make_client
    )
    with pytest.raises(RuntimeError) as raised:
        SecretsManagerYcKeyStore(_SECRET_ARN).read()
    assert "sensitive-credential-details" not in "".join(
        traceback.format_exception(raised.value)
    )


def test_binary_secret_and_blank_write_are_rejected():
    client = Mock()
    client.get_secret_value.return_value = {"SecretBinary": b"binary"}
    store = SecretsManagerYcKeyStore(_SECRET_ARN, client=client)
    with pytest.raises(RuntimeError):
        store.read()
    with pytest.raises(RuntimeError):
        store.write(" ")
    client.put_secret_value.assert_not_called()


def test_store_requires_a_complete_secret_arn():
    with pytest.raises(RuntimeError, match="full Secrets Manager ARN"):
        SecretsManagerYcKeyStore("alias-with-sensitive-input")
