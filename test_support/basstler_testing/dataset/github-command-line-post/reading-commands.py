"""
Reads issues and pull requests through GitHub's command line, which posts nothing.
"""

from __future__ import annotations

import subprocess

subprocess.run(["gh", "issue", "view", "7", "--comments"], check=True)
subprocess.run(["gh", "pr", "view", "7"], check=True)
subprocess.run(["gh", "api", "repos/owner/name/issues/7/comments"], check=True)

WORDS = ("comment", "issue")
"""
The two words in the other order, which name no subcommand.
"""
