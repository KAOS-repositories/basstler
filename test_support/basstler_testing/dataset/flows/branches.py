"""
A function deciding in every way a branch can be written.
"""

from __future__ import annotations


def decide(items, mode, path, log):
    """
    Decide, in loops, handlers, cases and ifs.
    """
    for item in items:
        log(item)
    while mode > 3:
        mode -= 1
    try:
        path.read_text()
    except OSError:
        log("missing")
    match mode:
        case 0:
            log("zero")
        case _:
            log("other")
    # checks the mode is known
    if mode == 1:
        log("one")
    elif mode == 2:
        log("two")
    else:
        log("many")
    if not items:
        return None
    return log(items)


def report(items, log):
    """
    Write the items, sorted, to a log opened for as many.
    """
    log.opened(len(items)).write(sorted(items))
