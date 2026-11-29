"""
Stands in for :mod:`basstler.plan_site.local_commands`' commands.

It prints ``STUB_SERVICE_UPDATE_OUTPUT``, and with ``STUB_SERVICE_UPDATE_FAILURE`` set
it prints that to the error stream and exits with status 1 instead. With neither set it
prints nothing, as ``update-service`` does for a service already on this release.
"""

from __future__ import annotations

import os
import sys

failure = os.environ.get("STUB_SERVICE_UPDATE_FAILURE")
output = os.environ.get("STUB_SERVICE_UPDATE_OUTPUT")
if failure:
    print(failure, file=sys.stderr)
    sys.exit(1)
if output:
    print(output)
