# SPDX-License-Identifier: GPL-3.0-or-later
"""Read the scenario's file-backed secret store."""
from __future__ import annotations

import os
from pathlib import Path

from ansible.errors import AnsibleError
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
        if store.exists() and os.environ['KUMA_FAKE_CASE'] == 'key-read-fails':
            if kwargs.get('missing') == 'empty':
                return ['']
            raise AnsibleError('fixture store could not be read')
        if not store.exists() and kwargs.get('missing') != 'empty':
            raise AnsibleError('fixture item is missing')
        return [store.read_text() if store.exists() else '']
