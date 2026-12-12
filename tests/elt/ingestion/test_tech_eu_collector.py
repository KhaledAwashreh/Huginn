from __future__ import annotations

import pytest

from huginn.elt.bronze.models.tech_eu_page import TechEuPage
from huginn.elt.ingestion.services.tech_eu_collector import TechEuCollector


def test_repeated_cursor_is_rejected_before_another_page_can_commit():
    page = TechEuPage(records=(), next_cursor="cursor-a")
    with pytest.raises(RuntimeError, match="repeated cursor"):
        TechEuCollector._guard_cursor(page, {"cursor-a"}, "companies_changes")
