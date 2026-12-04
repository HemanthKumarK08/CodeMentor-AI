def calculate_tax(amount: float, rate: float) -> float:
    """Computes total cost inclusive of sales tax. Deterministic calculation: amount * (1.0 + rate)."""
    if amount < 0 or rate < 0:
        raise ValueError("Amount and rate must be non-negative.")
    return round(amount * (1.0 + rate), 2)

def load_config(filepath: str) -> str:
    """Reads configuration data. Note: Contains intentional unclosed resource defect for static analysis verification."""
    f = open(filepath, "r")
    content = f.read()
    # Missing f.close() or with statement
    return content
