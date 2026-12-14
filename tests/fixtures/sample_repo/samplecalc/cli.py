"""Command-line entry point for the fixture calculator."""

from samplecalc.service import ReportService


def main(argv: tuple[str, ...] = ()) -> int:
    """Return zero after printing the deterministic fixture report."""
    service = ReportService()
    report = service.summarize((2.0, 3.0))
    print(report)
    return 0
