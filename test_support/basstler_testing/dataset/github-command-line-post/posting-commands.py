"""
Posts a comment, an issue and a review through GitHub's command line.
"""

from __future__ import annotations

import subprocess

EXECUTABLE = "gh"

subprocess.run(["gh", "issue", "comment", "7"], check=True)  # violation
subprocess.run([EXECUTABLE, "pr", "comment", "7"], check=True)  # violation


def opening(title: str) -> tuple[str, ...]:
    """
    :return: The command line opening an issue titled *title*.
    """
    return ("gh", "issue", "create", "--title", title)  # violation


def review(body: str) -> list[str]:
    """
    :return: The command line reviewing a pull request with *body*.
    """
    return [EXECUTABLE, "pr", "review", "--body", body]  # violation
