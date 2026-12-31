# SPDX-License-Identifier: GPL-3.0-or-later
"""Read the scenario's file-backed secret store."""
from __future__ import annotations

import os
from pathlib import Path

from ansible.plugins.lookup import LookupBase

DOCUMENTATION = """
name: onepassword_cached
short_description: Scenario stand-in for the real lookup
description: Returns the content of the fixture secret file, or an empty string.
author: Richard Lynch (@Richard-Lynch)
"""


class LookupModule(LookupBase):
    def run(self, terms, variables=None, **kwargs):
        store = Path(os.environ['KUMA_FAKE_STORE'])
        return [store.read_text() if store.exists() else '']
