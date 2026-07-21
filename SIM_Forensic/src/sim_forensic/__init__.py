"""SIM forensic extraction and reporting toolkit."""

from .analyzer import analyze_case
from .cli import main
from .extractors import scan_evidence
from .models import Artifact, ArtifactType, CaseResult
from .report import generate_reports

__all__ = [
    "Artifact",
    "ArtifactType",
    "CaseResult",
    "analyze_case",
    "generate_reports",
    "main",
    "scan_evidence",
]

__version__ = "0.1.0"
