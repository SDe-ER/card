# Copyright (c) 2026, SDCE and contributors
# For license information, please see LICENSE
"""v4.20.0 (FR-217): create the Card Meter Recorder role before the DocTypes sync.

Runs in pre_model_sync because the Equipment Meter Reading DocType now names the role in a DocPerm. Uses the same
idempotent ensure_card_roles() as before_install, so a fresh install and an upgraded site end up identical. Existing
roles are left as they are and no user is given the role: the owner assigns it."""

from card.install import ensure_card_roles


def execute():
	ensure_card_roles()
