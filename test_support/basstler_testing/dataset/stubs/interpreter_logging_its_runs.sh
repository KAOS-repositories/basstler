#!/bin/sh
# Test stub standing in for the package environment's interpreter, so a test can
# count how often a hook starts Python.
#   STUB_INTERPRETER_RUN_LOG - file each run's arguments are appended to, one line a run
#   STUB_INTERPRETER         - the interpreter each run is handed to
printf '%s\n' "$*" >> "${STUB_INTERPRETER_RUN_LOG}"
exec "${STUB_INTERPRETER}" "$@"
