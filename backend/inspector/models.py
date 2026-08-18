from __future__ import annotations
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any


class TraceStatus(str, Enum):
    """
    The lifecycle state of one inspection trace.
    """
    RUNNING = "running"
    COMPLETED = "completed"
    ABSTAINED = "abstained"
    FAILED = "failed"


@dataclass
class RequestRecord:
    """
    The original request received by the application.
    """
    original_question: str


@dataclass
class ContextualisationRecord:
    """
    Records how the original question was converted into a standalone
    retrieval query.
    """
    resolved_query : str 
    method  : str
    resolved_articles : list[str] = field(default_factory=list)


@dataclass
class RetrievalCandidate:
    """
    One ranked candidate returned by a retriever.
    """
    rank : int
    chunk_id : str
    text : str
    article_number : str | None = None
    distance : float | None = None
    metadata : dict[str,Any] = field(default_factory=dict)



@dataclass
class RetrievalRecord:
    """
    Records the complete output of one retrieval operation.
    """
    method : str
    candidates : list[RetrievalCandidate] = field(default_factory=list)
    top_k : int | None = None
    threshold : float | None = None


@dataclass
class ContextSelectionRecord:
    """
    Records which retrieved candidates were selected for the model context.
    """
    selected_chunk_ids : list[str] = field(default_factory=list)
    context_text : str = ""
    context_character_count : int = 0 
    


@dataclass
class GenerationRecord:
    """
    Records the exact model input, configuration, and generated answer.
    """

    model : str
    options : dict[str,Any] = field(default_factory=dict)
    messages : list[dict[str,Any]] = field(default_factory=list)
    answer : str | None = None
    cited_source_ids : list[str] = field(default_factory=list)



@dataclass
class TimingRecord:
    """
    Records the duration of each pipeline stage in milliseconds.
    """
    contextualisation_ms : float | None = None
    retrieval_ms : float | None = None
    context_selection_ms : float | None = None
    generation_ms : float | None = None
    total_ms : float | None = None
    


@dataclass
class ErrorRecord:
    """
    Records safe information about a failed pipeline stage.
    """
    stage : str
    error_type : str
    message : str


@dataclass
class InspectionTrace:
    """
    The complete trace for one application request.
    """
    # Required fields
    run_id: str
    session_id: str
    started_at: datetime
    request: RequestRecord

    # Lifecycle fields
    schema_version: str = "0.1"
    status: TraceStatus = TraceStatus.RUNNING
    completed_at: datetime | None = None

    # Pipeline stage records
    contextualisation: ContextualisationRecord | None = None
    retrieval: RetrievalRecord | None = None
    context_selection: ContextSelectionRecord | None = None
    generation: GenerationRecord | None = None

    # Timing and failure information
    timings: TimingRecord = field(default_factory=TimingRecord)
    error: ErrorRecord | None = None