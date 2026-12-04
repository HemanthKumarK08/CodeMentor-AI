from dataclasses import dataclass

@dataclass
class ProductItem:
    """Represents a product item in the inventory system."""
    name: str
    price: float

    def get_display_name(self) -> str:
        return f"{self.name} (${self.price:.2f})"
