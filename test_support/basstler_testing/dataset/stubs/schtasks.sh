#!/bin/bash
# Stands in for `schtasks` on PATH: appends its arguments to STUB_SCHTASKS_LOG, prints
# the file STUB_SCHTASKS_ANSWER names, if any, and exits with STUB_SCHTASKS_EXIT_CODE.
printf '%s\n' "$*" >> "${STUB_SCHTASKS_LOG}"
if [ -n "${STUB_SCHTASKS_ANSWER:-}" ]; then
  cat "${STUB_SCHTASKS_ANSWER}"
fi
exit "${STUB_SCHTASKS_EXIT_CODE:-0}"
