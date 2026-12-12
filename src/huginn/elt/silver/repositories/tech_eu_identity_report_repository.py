import json
from decimal import Decimal

import psycopg

from huginn.elt.silver.models.tech_eu_identity_report_input import (
    GoldCompanyIdentityRow,
    TechEuBronzeReportRow,
)


class PostgresTechEuIdentityReportRepository:
    """Read-only view of Bronze observations and current Gold identity."""

    def __init__(self, database_url: str) -> None:
        self.database_url = database_url

    def load_report_data(
        self,
    ) -> tuple[list[TechEuBronzeReportRow], list[GoldCompanyIdentityRow]]:
        with (
            psycopg.connect(self.database_url) as connection,
            connection.cursor() as cursor,
        ):
            cursor.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")
            cursor.execute(
                "SELECT stable_id, payload::text, fetched_at, content_hash FROM bronze.api_ingest "
                "WHERE source = %s ORDER BY stable_id",
                ("tech_eu",),
            )
            observations: list[TechEuBronzeReportRow] = [
                {
                    "stable_id": row[0],
                    "payload": json.loads(row[1], parse_float=Decimal),
                    "observed_at": row[2],
                    "content_hash": row[3],
                }
                for row in cursor.fetchall()
            ]
            cursor.execute("SELECT id, domain, name FROM gold.company ORDER BY id")
            companies: list[GoldCompanyIdentityRow] = [
                {"id": str(row[0]), "domain": row[1], "name": row[2]}
                for row in cursor.fetchall()
            ]
            return observations, companies
