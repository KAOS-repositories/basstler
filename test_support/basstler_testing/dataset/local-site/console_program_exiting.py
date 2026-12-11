"""
A console program that writes to its standard output and error, which fails without a
console, then exits with the code its first argument names.
"""

from __future__ import annotations

import sys

sys.stdout.write("written to standard output\n")
sys.stderr.write("written to standard error\n")
sys.exit(int(sys.argv[1]))
