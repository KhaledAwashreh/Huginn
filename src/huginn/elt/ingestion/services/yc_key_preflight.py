"""Resolve the YC credential for one collection run."""

import logging
from collections.abc import Callable
from datetime import UTC, datetime

from huginn.elt.ingestion.policies.yc_key_validity import yc_key_is_unexpired
from huginn.elt.ingestion.ports import YcKeyStore

logger = logging.getLogger(__name__)


def resolve_yc_key(
    store: YcKeyStore,
    fetch_published: Callable[[], str],
    validate: Callable[[str], bool],
    *,
    clock: Callable[[], datetime] | None = None,
) -> str:
    """Keep the last known-good key when the upstream check cannot replace it."""
    now = clock or (lambda: datetime.now(UTC))
    stored = store.read()
    try:
        published = fetch_published()
    except RuntimeError:
        published = None

    if published and yc_key_is_unexpired(published, now()):
        if published == stored:
            return published
        if validate(published) and yc_key_is_unexpired(published, now()):
            try:
                store.write(published)
            except RuntimeError:
                logger.warning("YC key preflight: could not confirm replacement write")
            else:
                if yc_key_is_unexpired(published, now()):
                    logger.info("YC key preflight: saved a validated replacement")
                    return published

    if (
        stored
        and yc_key_is_unexpired(stored, now())
        and validate(stored)
        and yc_key_is_unexpired(stored, now())
    ):
        logger.warning(
            "YC key preflight: using the previously read, unexpired stored key"
        )
        return stored
    raise RuntimeError("YC key preflight failed: no usable published or stored key")
