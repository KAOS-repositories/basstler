"""
Stands in for :mod:`basstler.plan_site.site_workflow_refresh`'s command: prints the file
``STUB_SITE_WORKFLOW_REFRESH_OUTPUT`` names, or ``STUB_SITE_WORKFLOW_REFRESH_FAILURE``
to the error stream with status 1; with neither, nothing, as for a current site
workflow.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

from basstler.text_file import TextFile

failure = os.environ.get("STUB_SITE_WORKFLOW_REFRESH_FAILURE")
output = os.environ.get("STUB_SITE_WORKFLOW_REFRESH_OUTPUT")
if failure:
    print(failure, file=sys.stderr)
    sys.exit(1)
if output:
    print(TextFile(Path(output)).read().rstrip("\n"))
