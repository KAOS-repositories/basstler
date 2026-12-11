"""
A GitHub account, as issues and pull requests name the people on them.
"""

from __future__ import annotations

from basstler.account import Account
from basstler.json_model import ValidatedJSONModel

# %% an account as GitHub returns it


class GitHubAccount(Account, ValidatedJSONModel):
    """
    One GitHub account.
    """
