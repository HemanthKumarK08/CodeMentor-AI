import sys
from utils import calculate_tax, load_config
from models import ProductItem

def process_order(item_name: str, base_price: float, tax_rate: float) -> dict:
    """Processes a single item order and computes the final billed total."""
    item = ProductItem(name=item_name, price=base_price)
    total = calculate_tax(item.price, tax_rate)
    return {
        "item": item.name,
        "base_price": item.price,
        "total": total,
    }

def main():
    config = load_config("config.json")
    order = process_order("Mechanical Keyboard", 100.0, 0.05)
    print(f"Order processed: {order['item']} -> ${order['total']:.2f}")

if __name__ == "__main__":
    main()
