"""Check that the lock file follows requirements-overrides.txt.

check_overrides.py [overrides] [lock]

Dependabot recompiles the lock file without the overrides, which silently
brings back the versions they are there to replace.
"""

import re
import sys
from pathlib import Path

PIN = re.compile(r"^([A-Za-z0-9._-]+)==([^\s;\\]+)")


def pins(text):
    """Return (name, version) for every pinned line, names normalised."""
    matches = (PIN.match(line) for line in text.splitlines())
    return [(re.sub(r"[-_.]+", "-", m[1]).lower(), m[2]) for m in matches if m]


def check(overrides, lock):
    """Return what is wrong, one line per problem."""
    locked = pins(lock)
    problems = []
    for line in overrides.splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        if not (wanted := pins(line)):
            problems.append(f"cannot read the override '{line}', use name==version")
            continue
        name, version = wanted[0]
        found = sorted({v for n, v in locked if n == name})
        if found != [version]:
            got = ", ".join(found) or "nothing"
            problems.append(f"{name} must be {version}, the lock file has {got}")
    return problems


def main():
    args = sys.argv[1:]
    overrides = Path(args[0] if args else "requirements-overrides.txt")
    lock = Path(args[1] if len(args) > 1 else "requirements-dev.txt")
    if problems := check(overrides.read_text(), lock.read_text()):
        sys.exit(
            "\n".join(problems)
            + "\nRegenerate the lock file with the command in .github/CONTRIBUTING.md"
        )
    print(f"{lock} follows {overrides}")


if __name__ == "__main__":
    main()
