from __future__ import annotations
from dataclasses import asdict, is_dataclass
from datetime import datetime, timezone
from enum import Enum
import json
import logging
from pathlib import Path
from threading import Lock
from time import perf_counter
from typing import Any
from uuid import uuid4

from .models import (
    ContextSelectionRecord,
    ContextualisationRecord,
    ErrorRecord,
    GenerationRecord,
    InspectionTrace,
    RequestRecord,
    RetrievalRecord,
    TraceStatus,
)


logger = logging.getLogger(__name__)
"""
Protect JSONL writes when multiple requests are handled by different
threads within the same Python process.
"""
_WRITE_LOCK = Lock()


class TraceRecorder:
    """
    Owns, updates, finalises, and persists one InspectionTrace.

    One TraceRecorder instance must be created for each application request.
    """

    def __init__(
        self,
        session_id: str,
        original_question: str,
        trace_path: str | Path,
    ):
        """
        Create a new running trace.

        Responsibilities:
        - Store the output path.
        - Start the monotonic total-duration timer.
        - Track whether the trace has already been written.
        - Generate a run ID.
        - Create the root InspectionTrace.
        """
        self.trace_path = Path(trace_path)
        self.started_counter = perf_counter()
        self.has_been_written = False

        self.trace = InspectionTrace(
            run_id = str(uuid4()),
            session_id = session_id,
            started_at = datetime.now(timezone.utc),
            request = RequestRecord(
                original_question=original_question
            )
        )

    def record_contextualisation(
        self,
        record: ContextualisationRecord,
        elapsed_ms: float,
    ) -> None:
        """
        Attach the contextualisation result and its duration.
        """
        self._ensure_running()
        self.trace.contextualisation = record
        self.trace.timings.contextualisation_ms = elapsed_ms

    def record_retrieval(
        self,
        record: RetrievalRecord,
        elapsed_ms: float,
    ) -> None:
        """
        Attach ranked retrieval candidates and retrieval duration.
        """
        self._ensure_running()
        self.trace.retrieval = record
        self.trace.timings.retrieval_ms = elapsed_ms



    def record_context_selection(
        self,
        record: ContextSelectionRecord,
        elapsed_ms: float,
    ) -> None:
        """
        Attach selected context information and selection duration.
        """
        self._ensure_running()
        self.trace.context_selection = record
        self.trace.timings.context_selection_ms = elapsed_ms

    def record_generation(
        self,
        record: GenerationRecord,
        elapsed_ms: float,
    ) -> None:
        """
        Attach the exact model input, output, and generation duration.
        """
        self._ensure_running()
        self.trace.generation = record
        self.trace.timings.generation_ms = elapsed_ms



    def complete(self) -> bool:
        """
        Mark the trace as completed and persist it.

        Returns True when the trace was written successfully.
        """
        self._finalise(TraceStatus.COMPLETED)
        return self._write()


    def abstain(self) -> bool:
        """
        Mark the trace as a controlled abstention and persist it.
        """
        self._finalise(TraceStatus.ABSTAINED)
        return self._write()


    def fail(
        self,
        stage: str,
        error: Exception,
    ) -> bool:
        """
        Record safe exception information, mark the trace failed, and persist it.
        """

        self._ensure_running()

        self.trace.error = ErrorRecord(
            stage=stage,
            error_type=type(error).__name__,
            message=str(error),
        )

        self._finalise(TraceStatus.FAILED)
        return self._write()




    def _finalise(
        self,
        status: TraceStatus,
    ) -> None:
        """
        Apply common completion information to the trace.
        """
        self._ensure_running()

        self.trace.status = status
        self.trace.completed_at = datetime.now(timezone.utc)

        elapsed_seconds = perf_counter() - self.started_counter
        self.trace.timings.total_ms = elapsed_seconds * 1000




    def _ensure_running(self) -> None:
        """
        Prevent a finalised trace from being modified.
        """
        if self.trace.status is not TraceStatus.RUNNING:
            raise RuntimeError(
                "The trace has already been finalised and cannot be modified."
            )

        

    def _write(self) -> bool:
        """
        Serialise and append the trace as one JSONL record.

        Recording failures must be logged rather than propagated into chat.
        """
        if self.has_been_written:
            logger.warning(
                "Trace %s has already been written.",
                self.trace.run_id,
            )
            return False

        try:
            trace_data = _to_json_compatible(self.trace)

            json_line = json.dumps(
                trace_data,
                ensure_ascii=False,
            )

            self.trace_path.parent.mkdir(
                parents=True,
                exist_ok=True,
            )

            with _WRITE_LOCK:
                with self.trace_path.open(
                    mode="a",
                    encoding="utf-8",
                ) as trace_file:
                    trace_file.write(json_line)
                    trace_file.write("\n")

            self.has_been_written = True
            return True

        except Exception:
            logger.exception(
                "Could not write Inspector trace %s.",
                self.trace.run_id,
            )
            return False




def _to_json_compatible(value: Any) -> Any:
    """
    Recursively convert trace values into JSON-compatible values.

    Required conversions include:
    - dataclasses to dictionaries;
    - Enum values to strings;
    - datetime values to ISO-8601 strings;
    - lists, tuples, and dictionaries recursively.
    """
    if is_dataclass(value) and not isinstance(value,type):
        return _to_json_compatible(asdict(value))

    if isinstance(value,Enum):
        return value.value

    if isinstance(value,datetime):
        return value.isoformat()

    if isinstance(value,dict):
        converted_dictionary  = {}
        for key, item in value.items():
            converted_dictionary [key] = _to_json_compatible(item)
        return converted_dictionary 

    if isinstance(value,(list,tuple)):
        converted_items = []
        for item in value:
            converted_item = _to_json_compatible(item)
            converted_items.append(converted_item)
        return converted_items
    
    return value