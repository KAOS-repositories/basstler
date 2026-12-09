"""
Tests for a program started with arguments.
"""

from __future__ import annotations

import sys

from basstler.program_call import ProgramCall

# %% the words of a call


def test_a_call_reads_back_from_the_words_it_makes():
    """
    The program and then each argument are the call's words, which make the call again.
    """
    call = ProgramCall("git", ("status", "--short"))

    assert call.words == ("git", "status", "--short")
    assert ProgramCall.from_words(call.words) == call


def test_a_program_alone_is_a_call_without_arguments():
    """
    One word names the program and nothing it is started with.
    """
    assert ProgramCall.from_words(["git"]) == ProgramCall("git")


# %% running a call


def test_running_a_call_answers_with_the_programs_status_and_output():
    """
    The program runs with its arguments, and its output is read as UTF-8, which the
    interpreter started here is told to write on every platform.
    """
    script = "import sys; print(sys.argv[1]); sys.exit(3)"

    answer = ProgramCall(
        sys.executable, ("-X", "utf8", "-c", script, "caf\u00e9")
    ).run()

    assert (answer.returncode, answer.stdout.strip()) == (3, "caf\u00e9")
