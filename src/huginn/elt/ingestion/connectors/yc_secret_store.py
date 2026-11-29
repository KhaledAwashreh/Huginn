"""Read and update the YC search key cached in AWS Secrets Manager."""

import re
from typing import Protocol

import boto3
from botocore.config import Config
from botocore.exceptions import ClientError

_SECRET_ARN = re.compile(
    r"arn:aws(?:-[a-z0-9]+)*:secretsmanager:([a-z0-9-]+):[0-9]{12}:secret:"
    r"[A-Za-z0-9/_+=.@-]+-[A-Za-z0-9]{6}"
)


class _SecretsManagerClient(Protocol):
    def get_secret_value(self, *, SecretId: str) -> dict[str, object]: ...
    def put_secret_value(
        self, *, SecretId: str, SecretString: str
    ) -> dict[str, object]: ...


class SecretsManagerYcKeyStore:
    def __init__(
        self, secret_id: str, *, client: _SecretsManagerClient | None = None
    ) -> None:
        match = _SECRET_ARN.fullmatch(secret_id) if isinstance(secret_id, str) else None
        if match is None:
            raise RuntimeError("YC key storage requires a full Secrets Manager ARN")
        self._secret_id = secret_id
        self._region = match.group(1)
        self._client = client

    def _get_client(self) -> _SecretsManagerClient:
        if self._client is None:
            self._client = boto3.client(
                "secretsmanager",
                region_name=self._region,
                config=Config(
                    connect_timeout=3,
                    read_timeout=5,
                    retries={"mode": "standard", "total_max_attempts": 2},
                ),
            )
        return self._client

    def read(self) -> str | None:
        try:
            response = self._get_client().get_secret_value(SecretId=self._secret_id)
            value = response.get("SecretString")
            if value is None and "SecretBinary" not in response:
                return None
            if not isinstance(value, str):
                raise ValueError
            return value.strip() or None
        except Exception as exc:
            if (
                isinstance(exc, ClientError)
                and exc.response.get("Error", {}).get("Code")
                == "ResourceNotFoundException"
            ):
                return None
            raise RuntimeError("Could not read YC key from Secrets Manager") from None

    def write(self, key: str) -> None:
        if not isinstance(key, str) or not key.strip():
            raise RuntimeError("YC key must be a nonempty string")
        try:
            self._get_client().put_secret_value(
                SecretId=self._secret_id, SecretString=key.strip()
            )
        except Exception:
            raise RuntimeError("Could not write YC key to Secrets Manager") from None
