"""
A command group a personal playbook under test adds to the ``basstler`` command.
"""

from __future__ import annotations

from cyclopts import App

GREETING = "Hello from the personal playbook."
"""
What the group's command prints.
"""

greeting_app = App(name="greeting", help="Greet from a personal playbook.")
"""
The command group.
"""


@greeting_app.default
def greet() -> None:
    """
    Print :data:`GREETING`.
    """
    print(GREETING)
