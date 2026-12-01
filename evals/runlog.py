"""events.jsonl and summary.json for a results directory, with resume support."""

import json
from dataclasses import asdict
from pathlib import Path

from evals.trial import TrialResult

RESUME_KEY_FIELDS = ("row", "set", "cond", "variant", "utt_id", "rep", "followup")


def trial_key(trial: dict) -> tuple:
    return tuple(trial.get(field) for field in RESUME_KEY_FIELDS)


class RunLog:
    """Append-only trial log. Existing lines are kept so a run can be resumed."""

    def __init__(self, out_dir: str | Path) -> None:
        self.out = Path(out_dir)
        self.out.mkdir(parents=True, exist_ok=True)
        self.events_path = self.out / "events.jsonl"
        self.events_path.touch(exist_ok=True)

    def lines(self) -> list[dict]:
        text = self.events_path.read_text(encoding="utf-8")
        return [json.loads(line) for line in text.splitlines() if line.strip()]

    def trials(self) -> list[dict]:
        return [line for line in self.lines() if line.get("type") == "trial"]

    def done_keys(self) -> set[tuple]:
        return {trial_key(t) for t in self.trials()}

    def append_trial(self, result: TrialResult) -> None:
        self._append({"type": "trial", **asdict(result)})

    def note(self, **fields: object) -> None:
        self._append({"type": "note", **fields})

    def cuts(self) -> list[str]:
        return [
            n["cut"] for n in self.lines() if n.get("type") == "note" and "cut" in n
        ]

    def _append(self, payload: dict) -> None:
        with self.events_path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(payload, default=str, ensure_ascii=False) + "\n")

    def write_summary(self, summary: dict) -> Path:
        path = self.out / "summary.json"
        path.write_text(
            json.dumps(summary, indent=1, sort_keys=True, default=str), encoding="utf-8"
        )
        return path
