from utils import calculate_tax

def test_calculate_tax_standard():
    result = calculate_tax(100.0, 0.05)
    assert result == 105.0

def test_calculate_tax_zero_rate():
    result = calculate_tax(50.0, 0.0)
    assert result == 50.0
