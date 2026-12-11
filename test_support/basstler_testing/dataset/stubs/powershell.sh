#!/bin/bash
# Stands in for `powershell` on PATH: appends its arguments to STUB_POWERSHELL_LOG and
# exits with STUB_POWERSHELL_EXIT_CODE.
printf '%s\n' "$*" >> "${STUB_POWERSHELL_LOG}"
exit "${STUB_POWERSHELL_EXIT_CODE:-0}"
