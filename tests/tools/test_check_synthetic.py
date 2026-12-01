"""check_synthetic: every corpus document is marked synthetic and no denylist term appears."""

import subprocess
from pathlib import Path

from tools import check_synthetic

DOC = "---\nsynthetic: {flag}\ncite: X-1\nfamily: \nfault_type: leak\n---\n# T\n\n{body}\n"


def make_tree(base: Path, name: str, flag="true", body="A harmless body.", denylist="acmecorp\n"):
    root = base / name
    corpus = root / "corpus"
    corpus.mkdir(parents=True)
    (corpus / "X-1.md").write_text(DOC.format(flag=flag, body=body), encoding="utf-8")
    if denylist is not None:
        (root / ".denylist").write_text(denylist, encoding="utf-8")
    subprocess.run(["git", "init", "-q"], cwd=root, check=True)
    subprocess.run(["git", "add", "-A"], cwd=root, check=True)
    return root, corpus


def test_exits_2_without_a_denylist_term(tmp_path):
    root, corpus = make_tree(tmp_path, "none", denylist=None)
    assert check_synthetic.run(root, corpus)[0] == 2

    root, corpus = make_tree(tmp_path, "comment", denylist="# only a comment\n\n")
    assert check_synthetic.run(root, corpus)[0] == 2


def test_clean_tree_prints_the_summary_line(tmp_path):
    root, corpus = make_tree(tmp_path, "clean")
    code, line = check_synthetic.run(root, corpus)
    assert code == 0
    assert line == "corpus_docs=1 synthetic=1 denylist_hits=0"


def test_unmarked_document_fails(tmp_path):
    root, corpus = make_tree(tmp_path, "unmarked", flag="false")
    code, line = check_synthetic.run(root, corpus)
    assert code == 1 and "synthetic=0" in line


def test_denylist_hit_in_the_corpus_fails(tmp_path):
    root, corpus = make_tree(tmp_path, "hit", body="Written for AcmeCorp.")
    code, line = check_synthetic.run(root, corpus)
    assert code == 1
    assert "denylist_hits=0" not in line
