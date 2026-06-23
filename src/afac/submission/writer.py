from pathlib import Path

from afac.models import EvidenceRecord, SubmissionRow


class SubmissionWriter:
    def write_csv(self, rows: list[SubmissionRow], path: Path) -> None:
        raise NotImplementedError

    def write_evidence(self, records: list[EvidenceRecord], path: Path) -> None:
        raise NotImplementedError
