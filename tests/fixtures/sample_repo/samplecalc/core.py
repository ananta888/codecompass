"""Core arithmetic primitives used by the fixture service layer."""


class ValidationError(ValueError):
    """Raised when an input value violates a domain rule."""


def validate_positive(value: float, *, name: str = "value") -> float:
    """Return value when it is strictly positive, otherwise raise."""
    if value <= 0:
        raise ValidationError(f"{name} must be positive, got {value}")
    return value


class Calculator:
    """Small deterministic calculator used as the slice fixture."""

    def add(self, left: float, right: float) -> float:
        """Return the sum of two validated numbers."""
        return validate_positive(left, name="left") + validate_positive(right, name="right")

    def multiply(self, left: float, right: float) -> float:
        """Return the product of two numbers."""
        return left * right

    def divide(self, left: float, right: float) -> float:
        """Return left divided by right; right must be positive."""
        divisor = validate_positive(right, name="right")
        return left / divisor
