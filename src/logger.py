"""Run Logger for P13 Vending Machine FSM Agent.

Saves structured JSONL attempt logs and per-run summaries with request text,
attempt number, AI model name and version, test outcome, flip-flop count, and gate count.
"""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional


@dataclass
class AttemptLogEntry:
    """Single attempt record inside an agent run (attempt 0 = AI alone, 1..3 = repairs)."""

    timestamp_utc: str
    task_id: str
    request_text: str
    run_index: int
    attempt_number: int
    attempt_label: str  # "initial" or "repair_1", "repair_2", "repair_3"
    provider: str
    model_name: str
    model_version: str
    is_synthetic_test: bool
    checker_valid: bool
    passed: bool
    error_category: str
    failure_summary: str
    failing_sequence: Optional[List[int]]
    flip_flop_count: Optional[int]
    gate_count: Optional[int]
    max_fan_in: Optional[int]
    hand_ff_count: int
    hand_gate_count: int
    latency_ms: float


class RunLogger:
    """Appends structured attempt records to JSONL and builds run summaries."""

    def __init__(self, log_dir: Path | str):
        self.log_dir = Path(log_dir)
        self.log_dir.mkdir(parents=True, exist_ok=True)
        self.jsonl_path = self.log_dir / "agent_runs.jsonl"

    def log_attempt(self, entry: AttemptLogEntry) -> None:
        with self.jsonl_path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(asdict(entry)) + "\n")

    @staticmethod
    def now_iso() -> str:
        return datetime.now(timezone.utc).isoformat(timespec="seconds")

    def save_run_artifact(self, filename: str, payload: Dict[str, Any]) -> Path:
        out_path = self.log_dir / filename
        out_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
        return out_path
