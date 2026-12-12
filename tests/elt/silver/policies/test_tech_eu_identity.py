from huginn.elt.silver.policies.tech_eu_identity import (
    identity_outcome,
    is_shared_platform_host,
    names_compatible,
    summarize_identity,
)


def test_identity_outcomes_require_a_single_exact_host_candidate():
    assert identity_outcome(None, []) == "unresolved"
    assert identity_outcome("acme.example", []) == "unverified_no_hit"
    assert (
        identity_outcome("acme.example", ["acme.example"]) == "proposed_existing_link"
    )
    assert (
        identity_outcome("acme.example", ["acme.example", "acme.example"])
        == "ambiguous"
    )
    assert summarize_identity(
        [{"outcome": "ambiguous"}, {"outcome": "unresolved"}]
    ) == {
        "ambiguous": 1,
        "unresolved": 1,
    }


def test_shared_platforms_and_name_compatibility_are_screened():
    assert is_shared_platform_host("linkedin.com")
    assert is_shared_platform_host("de.linkedin.com")
    assert is_shared_platform_host("venturekick.ch")
    assert not is_shared_platform_host("acme.example")
    assert not names_compatible("OOAK", "Ooak Data")
    assert not names_compatible("ARQ", "ARQ Finance")
    assert names_compatible("Model ML", "Model ML")
