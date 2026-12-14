"""Service layer composing core primitives into a deterministic report."""

from samplecalc.core import Calculator, validate_positive


class ReportService:
    """Build deterministic arithmetic reports from the core calculator."""

    def __init__(self, calculator: Calculator | None = None) -> None:
        self._calculator = calculator or Calculator()

    def summarize(self, values: tuple[float, ...]) -> dict:
        """Return a deterministic summary dict for validated values."""
        cleaned = tuple(validate_positive(value, name="value") for value in values)
        head = self._calculator.add(cleaned[0], cleaned[1]) if len(cleaned) >= 2 else 0.0
        return {"count": len(cleaned), "head": head}
