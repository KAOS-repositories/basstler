"""
A GitHub account, as issues and pull requests name the people on them.
"""

from __future__ import annotations

from basstler.json_model import ValidatedJSONModel

# %% an account as GitHub returns it


class Account(ValidatedJSONModel):
    """
    One GitHub account.
    """

    login: str
    """
    The name the account signs in with.
    """
