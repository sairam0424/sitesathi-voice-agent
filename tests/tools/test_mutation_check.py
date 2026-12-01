"""The mutation checker, on a tiny repository: a mutant must turn the tests red in a copy,
the same tests must stay green on an untouched copy, and the real tree is never edited."""

import sys
from pathlib import Path

import pytest

from tools import mutation_check


@pytest.fixture
def repo(tmp_path):
    root = tmp_path / "repo"
    (root / "src").mkdir(parents=True)
    (root / "tests").mkdir()
    (root / "src" / "calc.py").write_text("def add(a, b):\n    return a + b\n", encoding="utf-8")
    (root / "tests" / "test_calc.py").write_text(
        "from calc import add\n\n\ndef test_add():\n    assert add(2, 3) == 5\n", encoding="utf-8"
    )
    (root / ".env").write_text("SECRET_NAME=placeholder\n", encoding="utf-8")
    return root


def mutation(**overrides):
    base = {
        "id": "MUT-X", "file": "src/calc.py", "old": "return a + b", "new": "return a - b",
        "runner": "pytest", "cmd": ["tests/test_calc.py", "-q"],
    }
    return {**base, **overrides}


def run(repo, mutations, tmp_path):
    work = tmp_path / "work"
    work.mkdir(exist_ok=True)
    return mutation_check.check(mutations, repo, sys.executable, tmp_root=str(work))


def test_a_breaking_mutant_is_red_and_the_clean_copy_is_green(repo, tmp_path):
    outcome = run(repo, [mutation()], tmp_path)
    assert (outcome.total, outcome.red, outcome.restored_green) == (1, 1, 1)
    assert outcome.errors == []
    assert (repo / "src" / "calc.py").read_text(encoding="utf-8").count("a + b") == 1  # untouched


def test_a_mutant_the_tests_do_not_notice_is_not_counted_red(repo, tmp_path):
    harmless = mutation(old="def add(a, b):", new="def add(a, b):  # a comment only")
    outcome = run(repo, [harmless], tmp_path)
    assert (outcome.total, outcome.red, outcome.restored_green) == (1, 0, 1)


def test_old_text_must_occur_exactly_once(repo, tmp_path):
    outcome = run(repo, [mutation(old="return")], tmp_path)  # matches once; sanity
    assert outcome.errors == []
    twice = repo / "src" / "calc.py"
    twice.write_text("def add(a, b):\n    return a + b\n\n\ndef sub(a, b):\n    return a - b\n", encoding="utf-8")
    outcome = run(repo, [mutation(old="return")], tmp_path)
    assert len(outcome.errors) == 1 and "occurs 2 times" in outcome.errors[0]
    missing = run(repo, [mutation(old="not in the file")], tmp_path)
    assert "occurs 0 times" in missing.errors[0]


def test_the_copy_leaves_out_secrets_and_big_directories(repo, tmp_path):
    (repo / "data").mkdir()
    (repo / "data" / "demo.db").write_text("x", encoding="utf-8")
    (repo / "evals").mkdir()
    (repo / "evals" / "audio").mkdir()
    (repo / "evals" / "audio" / "clip.wav").write_text("x", encoding="utf-8")
    (repo / "evals" / "audio.py").write_text("# a file, not the directory\n", encoding="utf-8")

    copy = tmp_path / "copy"
    mutation_check.copy_tree(repo, copy)

    assert not (copy / ".env").exists()
    assert not (copy / "data").exists() and not (copy / "evals" / "audio").exists()
    assert (copy / "evals" / "audio.py").exists()
    assert (copy / "src" / "calc.py").exists()
    assert isinstance(copy, Path)
