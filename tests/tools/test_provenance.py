"""The provenance stamp names a UTC time, a commit and package versions."""

import re

from tools import provenance


def test_stamp_has_utc_time_revision_and_versions():
    stamp = provenance.stamp("pytest")
    assert re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ", stamp["generated_utc"])
    assert re.fullmatch(r"[0-9a-f]{40}|unknown", stamp["git_revision"])
    assert stamp["versions"]["pytest"]


def test_an_unreadable_revision_is_reported_as_unknown(monkeypatch):
    def broken(*args, **kwargs):
        raise OSError("no git")

    monkeypatch.setattr(provenance.subprocess, "run", broken)
    assert provenance.git_revision() == "unknown"
