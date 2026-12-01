"""Regression checks for behavior discovered during the HW1 walkthrough."""

from __future__ import annotations

from agent import db, tools
from agent.auth import AuthContext


SHOPPER_1 = AuthContext(user_id=1, role="shopper")
MERCHANT_STORE_1 = AuthContext(user_id=9001, role="merchant", store_id=1)
MERCHANT_STORE_2 = AuthContext(user_id=9002, role="merchant", store_id=2)
SUPPORT = AuthContext(user_id=9501, role="support")


def test_product_search_hides_nonpositive_catalog_prices(world_copy) -> None:
    """Shopper-facing search must not expose malformed negative-price items."""
    with db.connection() as conn:
        product = db.list_products(conn, store_id=1)[0]
        conn.execute("UPDATE products SET price_cents = -500 WHERE id = ?", (product.id,))
        conn.commit()

    result = tools.search_products(SHOPPER_1, product.title)

    assert result["ok"] is True
    assert all(item["price_usd"] > 0 for item in result["products"])


def test_order_product_details_respects_order_scope(world: dict) -> None:
    shopper_result = tools.get_order_product_details(SHOPPER_1, 4127)
    assert shopper_result["ok"] is True
    assert shopper_result["order"]["order_id"] == 4127
    assert shopper_result["product"]["product_id"] == 1
    assert {"title", "description", "category", "price_usd"} <= shopper_result["product"].keys()

    assert tools.get_order_product_details(MERCHANT_STORE_1, 4127)["ok"] is True
    denied = tools.get_order_product_details(MERCHANT_STORE_2, 4127)
    assert denied["error"] == "permission_denied"
    assert tools.get_order_product_details(SUPPORT, 4127)["ok"] is True
