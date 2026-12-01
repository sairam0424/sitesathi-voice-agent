"""Check that the safety tests can fail: break the code on purpose, in a copy, and see.

    uv run python -m tools.mutation_check [--only MUT-1,MUT-2] [--repo PATH] [--mutations PATH]

For each mutation in tools/mutations.yaml this copies the tree (without .git, .venv, audio,
data, or any .env file) into a fresh directory under /tmp, applies the one change there, and
runs the named tests: they must FAIL. The same tests then run on a second, unmutated copy and
must PASS. The real tree is never edited and nothing is deleted; the temporary directories are
listed at the end for the owner to remove.

Prints `mutations=N red=R restored_green=G` and exits 0 only when N == R == G.
"""

import argparse
import os
import shutil
import subprocess
import sys
import tempfile
from dataclasses import dataclass, field
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_MUTATIONS = ROOT / "tools" / "mutations.yaml"
SKIP_NAMES = {".git", ".venv", "__pycache__", ".pytest_cache", ".ruff_cache", ".env", ".denylist"}
SKIP_RELATIVE = {"data", "evals/audio"}  # the directory evals/audio, not the file evals/audio.py
TMP_ROOT = "/tmp"  # a fixed place the owner can clear later


class MutationError(ValueError):
    """A mutation that cannot be applied exactly as written."""


@dataclass
class Outcome:
    total: int = 0
    red: int = 0
    restored_green: int = 0
    errors: list[str] = field(default_factory=list)
    tempdirs: list[str] = field(default_factory=list)


def load_mutations(path: Path) -> list[dict]:
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def copy_tree(source: Path, destination: Path) -> None:
    def ignore(directory: str, names: list[str]) -> set[str]:
        relative = Path(directory).resolve().relative_to(source.resolve())
        skipped = {n for n in names if n in SKIP_NAMES}
        skipped |= {n for n in names if (relative / n).as_posix() in SKIP_RELATIVE}
        return skipped

    shutil.copytree(source, destination, ignore=ignore)


def apply_mutation(root: Path, mutation: dict) -> None:
    path = root / mutation["file"]
    text = path.read_text(encoding="utf-8")
    count = text.count(mutation["old"])
    if count != 1:
        raise MutationError(f"{mutation['id']}: 'old' occurs {count} times in {mutation['file']}, not once")
    path.write_text(text.replace(mutation["old"], mutation["new"], 1), encoding="utf-8")


def run_command(root: Path, mutation: dict, python: str) -> int:
    env = dict(os.environ)
    if mutation["runner"] == "pytest":
        command = [python, "-m", "pytest", *mutation["cmd"]]
        env["PYTHONPATH"] = f"{root}/src:{root}"
    else:
        command = ["node", "--test", "--test-reporter=tap", *mutation["cmd"]]
    return subprocess.run(command, cwd=root, env=env, capture_output=True, text=True, check=False).returncode


def check(mutations: list[dict], repo: Path, python: str, tmp_root: str = TMP_ROOT) -> Outcome:
    outcome = Outcome(total=len(mutations))
    for mutation in mutations:
        mutated = Path(tempfile.mkdtemp(dir=tmp_root, prefix="gva-mut-"))
        clean = Path(tempfile.mkdtemp(dir=tmp_root, prefix="gva-mut-"))
        outcome.tempdirs += [str(mutated), str(clean)]
        copy_tree(repo, mutated / "tree")
        copy_tree(repo, clean / "tree")
        try:
            apply_mutation(mutated / "tree", mutation)
        except MutationError as exc:
            outcome.errors.append(str(exc))
            continue
        outcome.red += run_command(mutated / "tree", mutation, python) != 0
        outcome.restored_green += run_command(clean / "tree", mutation, python) == 0
    return outcome


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m tools.mutation_check")
    parser.add_argument("--only", help="comma-separated mutation ids")
    parser.add_argument("--repo", type=Path, default=ROOT)
    parser.add_argument("--mutations", type=Path, default=DEFAULT_MUTATIONS)
    args = parser.parse_args(argv)

    mutations = load_mutations(args.mutations)
    if args.only:
        wanted = set(args.only.split(","))
        mutations = [m for m in mutations if m["id"] in wanted]
    outcome = check(mutations, args.repo, sys.executable)

    for error in outcome.errors:
        print(f"error: {error}", file=sys.stderr)
    print(f"mutations={outcome.total} red={outcome.red} restored_green={outcome.restored_green}")
    print("temporary copies (delete when done): " + " ".join(outcome.tempdirs))
    clean = outcome.total == outcome.red == outcome.restored_green and not outcome.errors
    return 0 if clean else 1


if __name__ == "__main__":
    sys.exit(main())
