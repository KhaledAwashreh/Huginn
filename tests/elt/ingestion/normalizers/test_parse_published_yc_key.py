import pytest

from huginn.elt.ingestion.normalizers.yc_directory_credentials import (
    parse_published_yc_key,
)


def test_reads_the_expected_inline_script_assignment():
    html = """
        <!-- window.AlgoliaOpts = {"app":"expected","key":"fake"}; -->
        <script>window.AlgoliaOpts = {"app":"expected","key":"published"};</script>
    """
    assert parse_published_yc_key(html, expected_app="expected") == "published"


@pytest.mark.parametrize(
    "html",
    [
        '<p>window.AlgoliaOpts = {"app":"expected","key":"fake"};</p>',
        '<script>window.AlgoliaOpts = {"app":"other","key":"sentinel"};</script>',
        '<script>window.AlgoliaOpts = {"app":"expected","key":false};</script>',
        '<script>window.AlgoliaOpts = {"app":"expected","key":"broken</script>',
        '<script>window.AlgoliaOpts = {"app":"expected","key":"new line\n"};</script>',
        '<script>window.AlgoliaOpts = {"app":"expected","key":"first"};</script>'
        '<script>window.AlgoliaOpts = {"app":"expected","key":"second"};</script>',
    ],
)
def test_rejects_missing_ambiguous_or_malformed_publication(html):
    with pytest.raises(ValueError) as error:
        parse_published_yc_key(html, expected_app="expected")
    assert "sentinel" not in str(error.value)
    assert "window.AlgoliaOpts" not in str(error.value)
