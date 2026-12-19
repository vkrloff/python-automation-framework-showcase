"""Reusable parts of pages: navbar, product card, dialogs, table rows."""

from framework.ui.components.dialogs import ProductDetailsDialog
from framework.ui.components.navbar import Navbar
from framework.ui.components.product_card import ProductCard
from framework.ui.components.table import row_with_cell

__all__ = ["Navbar", "ProductCard", "ProductDetailsDialog", "row_with_cell"]
