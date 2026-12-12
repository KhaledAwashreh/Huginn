from typing import Protocol

from huginn.elt.silver.models.tech_eu_identity_report_input import (
    GoldCompanyIdentityRow,
    TechEuBronzeReportRow,
)


class TechEuIdentityReportReader(Protocol):
    def load_report_data(
        self,
    ) -> tuple[list[TechEuBronzeReportRow], list[GoldCompanyIdentityRow]]: ...
