"""Case Knowledge Base (KB) for storing SBA 1919 loan cases and accumulated research artifacts.

Implements an in-memory thread-safe state store for:
- Canonical SBA 1919 Loan cases
- Research outputs from business vetting, principal background, and exploratory agents
- Loan officer human-in-the-loop annotations
- Final synthesized credit risk profile & formatted outputs
- Complete execution step trace events exported to JSON logs
"""

from __future__ import annotations

import datetime
import json
import threading
from pathlib import Path
from typing import Any

from .schemas import FormattedOutput, HumanFeedback, Profile, ResearchOutput, SbaCase

_KB_INSTANCE = None
_KB_LOCK = threading.Lock()


class CaseKB:
    """Thread-safe state store for active loan vetting cases."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._cases: dict[str, SbaCase] = {}
        self._research: dict[str, list[ResearchOutput]] = {}
        self._feedback: dict[str, HumanFeedback] = {}
        self._profiles: dict[str, Profile] = {}
        self._formatted: dict[str, FormattedOutput] = {}
        self._step_events: dict[str, list[dict[str, Any]]] = {}

    def clear(self) -> None:
        """Clear all stored cases and research state (used at start of a new workflow run)."""
        with self._lock:
            self._cases.clear()
            self._research.clear()
            self._feedback.clear()
            self._profiles.clear()
            self._formatted.clear()
            self._step_events.clear()

    def get_latest_case_id(self) -> str:
        """Return the most recently inserted case ID."""
        with self._lock:
            if self._cases:
                return list(self._cases.keys())[-1]
            return "CASE-DEFAULT"

    def upsert_case(self, case: SbaCase) -> None:
        with self._lock:
            self._cases[case.case_id] = case
            if case.case_id not in self._research:
                self._research[case.case_id] = []
            if case.case_id not in self._step_events:
                self._step_events[case.case_id] = []
            
            self.record_step_event(
                case_id=case.case_id,
                step="sba_parser",
                event_type="case_parsed",
                data=case.model_dump(mode="json"),
            )

    def get_case(self, case_id: str) -> SbaCase | None:
        with self._lock:
            return self._cases.get(case_id)

    def has_case(self, case_id: str) -> bool:
        with self._lock:
            return case_id in self._cases

    def add_research(self, case_id: str, output: ResearchOutput) -> None:
        with self._lock:
            if case_id not in self._research:
                self._research[case_id] = []
            self._research[case_id].append(output)
            
            self.record_step_event(
                case_id=case_id,
                step=output.agent_name,
                event_type="research_completed",
                data=output.model_dump(mode="json"),
            )

    def list_research(self, case_id: str) -> list[ResearchOutput]:
        with self._lock:
            return list(self._research.get(case_id, []))

    def set_feedback(self, case_id: str, feedback: HumanFeedback) -> None:
        with self._lock:
            self._feedback[case_id] = feedback
            self.record_step_event(
                case_id=case_id,
                step="human_in_the_loop",
                event_type="feedback_received",
                data=feedback.model_dump(mode="json"),
            )

    def get_feedback(self, case_id: str) -> HumanFeedback | None:
        with self._lock:
            return self._feedback.get(case_id)

    def set_profile(self, case_id: str, profile: Profile) -> None:
        with self._lock:
            self._profiles[case_id] = profile
            self.record_step_event(
                case_id=case_id,
                step="evidence_processing",
                event_type="profile_synthesized",
                data=profile.model_dump(mode="json"),
            )

    def get_profile(self, case_id: str) -> Profile | None:
        with self._lock:
            return self._profiles.get(case_id)

    def set_formatted(self, case_id: str, output: FormattedOutput) -> None:
        with self._lock:
            self._formatted[case_id] = output
            self.record_step_event(
                case_id=case_id,
                step="formatter",
                event_type="output_formatted",
                data=output.model_dump(mode="json"),
            )

    def get_formatted(self, case_id: str) -> FormattedOutput | None:
        with self._lock:
            return self._formatted.get(case_id)

    def record_step_event(
        self, case_id: str, step: str, event_type: str, data: dict[str, Any]
    ) -> None:
        timestamp = datetime.datetime.now().isoformat()
        event = {
            "timestamp": timestamp,
            "case_id": case_id,
            "step": step,
            "event_type": event_type,
            "data": data,
        }
        if case_id not in self._step_events:
            self._step_events[case_id] = []
        self._step_events[case_id].append(event)

    def get_trace(self, case_id: str) -> list[dict[str, Any]]:
        with self._lock:
            return list(self._step_events.get(case_id, []))

    def save_full_trace(
        self, case_id: str, output_dir: str | Path = "research_logs"
    ) -> Path:
        """Export the complete execution step trace to a JSON log file in output_dir."""
        out_path = Path(output_dir)
        out_path.mkdir(parents=True, exist_ok=True)

        timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"case_{case_id}_{timestamp}.json"
        target_file = out_path / filename

        with self._lock:
            case = self._cases.get(case_id)
            case_dict = case.model_dump(mode="json") if case else None
            research_list = [r.model_dump(mode="json") for r in self._research.get(case_id, [])]
            feedback_dict = (
                self._feedback[case_id].model_dump(mode="json")
                if case_id in self._feedback
                else None
            )
            profile_dict = (
                self._profiles[case_id].model_dump(mode="json")
                if case_id in self._profiles
                else None
            )
            formatted_dict = (
                self._formatted[case_id].model_dump(mode="json")
                if case_id in self._formatted
                else None
            )
            events = list(self._step_events.get(case_id, []))

        trace_data = {
            "case_id": case_id,
            "exported_at": datetime.datetime.now().isoformat(),
            "canonical_case": case_dict,
            "step_history": events,
            "accumulated_research": research_list,
            "human_feedback": feedback_dict,
            "synthesized_profile": profile_dict,
            "formatted_output": formatted_dict,
        }

        target_file.write_text(json.dumps(trace_data, indent=2), encoding="utf-8")
        return target_file


def get_kb() -> CaseKB:
    """Return the global singleton CaseKB instance."""
    global _KB_INSTANCE
    if _KB_INSTANCE is None:
        with _KB_LOCK:
            if _KB_INSTANCE is None:
                _KB_INSTANCE = CaseKB()
    return _KB_INSTANCE


# Alias for backward compatibility
CaseKnowledgeBase = CaseKB
