#!/usr/bin/env python3
"""Install Framefield Swarm for Codex, Meta Muse Code, Gemini CLI and Claude Code."""

import argparse
import hashlib
import os
from pathlib import Path
import shutil
import sys
import tempfile


SKILL = Path(__file__).resolve().parent / "skills" / "swarm"
GEMINI_COMMAND = Path(__file__).resolve().parent / "hosts" / "gemini" / "swarm.toml"
IGNORE = shutil.ignore_patterns("__pycache__", "*.pyc", ".DS_Store")


def inventory(directory):
    """Compare installed content, including empty directories and symlinks."""
    entries = {}
    for parent, dirs, files in os.walk(directory):
        ignored = IGNORE(parent, dirs + files)
        dirs[:] = [name for name in dirs if name not in ignored]
        for name in dirs + [name for name in files if name not in ignored]:
            path = Path(parent, name)
            if path.is_symlink():
                value = ("link", os.readlink(path))
            elif path.is_dir():
                value = ("dir", None)
            elif path.is_file():
                value = ("file", hashlib.sha256(path.read_bytes()).digest())
            else:
                value = ("special", None)
            entries[path.relative_to(directory)] = value
    return entries


def needs_copy(source, destination):
    if destination.is_symlink():
        raise ValueError(f"Existing installation is a symbolic link: {destination}")
    if not destination.exists():
        return True
    if source.is_dir() and destination.is_dir() and inventory(destination) == inventory(source):
        return False
    if source.is_file() and destination.is_file() and destination.read_bytes() == source.read_bytes():
        return False
    raise ValueError(f"A different version exists at {destination}. "
                     "To replace it, move the existing copy to a backup location and rerun.")


def install(base):
    if not (SKILL / "SKILL.md").is_file() or not GEMINI_COMMAND.is_file():
        raise ValueError("Missing package files. Run install.py from a complete checkout.")
    if not base.is_dir():
        raise ValueError(f"Choose an existing project directory: {base}")

    resources = [(SKILL, base / ".agents" / "skills" / "swarm"),
                 (SKILL, base / ".claude" / "skills" / "swarm"),
                 (GEMINI_COMMAND, base / ".gemini" / "commands" / "swarm.toml")]
    pending = []
    for source, destination in resources:
        for path in (destination.parent.parent, destination.parent):
            if path.is_symlink() or (path.exists() and not path.is_dir()):
                raise ValueError(f"Expected an ordinary directory at {path}")
        if needs_copy(source, destination):
            pending.append((source, destination))

    for source, destination in pending:
        destination.parent.mkdir(parents=True, exist_ok=True)
        # Publish a complete resource in one operation. Existing files stay intact.
        with tempfile.TemporaryDirectory(prefix=".framefield-", dir=destination.parent) as stage:
            ready = Path(stage) / source.name
            try:
                if source.is_dir():
                    shutil.copytree(source, ready, ignore=IGNORE)
                    ready.rename(destination)
                else:
                    shutil.copyfile(source, ready)
                    os.link(ready, destination)
            except OSError:
                # A concurrent install may have published an identical resource first.
                if needs_copy(source, destination):
                    raise
    prefix = "Installed" if pending else "Already installed"
    return "\n".join(f"{prefix} at {destination}" for _, destination in resources)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    scope = parser.add_mutually_exclusive_group()
    scope.add_argument("--user", action="store_true", help="install for your user (default)")
    scope.add_argument("--project", type=Path, metavar="DIR", help="install in an existing project")
    args = parser.parse_args()
    base = args.project.expanduser().resolve() if args.project else Path.home()
    try:
        print(install(base))
    except (OSError, ValueError) as error:
        print(f"Install failed: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
