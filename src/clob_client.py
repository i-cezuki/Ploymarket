import logging
from dataclasses import dataclass

from py_clob_client.client import ClobClient
from py_clob_client.clob_types import OrderArgs, OrderType

from config.settings import (
    CHAIN_ID,
    CLOB_API_KEY,
    CLOB_API_PASSPHRASE,
    CLOB_API_SECRET,
    CLOB_API_URL,
    FUNDER_ADDRESS,
    PRIVATE_KEY,
)

logger = logging.getLogger(__name__)


@dataclass
class OrderbookSummary:
    best_bid: float
    best_ask: float
    bid_depth_usdc: float
    ask_depth_usdc: float


class PolymarketClobClient:
    def __init__(self):
        self.client = ClobClient(
            CLOB_API_URL,
            key=CLOB_API_KEY,
            chain_id=CHAIN_ID,
            signature_type=2,  # POLY_GNOSIS_SAFE
            funder=FUNDER_ADDRESS,
        )
        if CLOB_API_KEY and CLOB_API_SECRET and CLOB_API_PASSPHRASE:
            self.client.set_api_creds(
                self.client.create_or_derive_api_creds()
            )
        logger.info("CLOB client initialized")

    def get_orderbook(self, token_id: str) -> OrderbookSummary | None:
        try:
            book = self.client.get_order_book(token_id)
            bids = book.bids or []
            asks = book.asks or []

            if not bids or not asks:
                return None

            best_bid = float(bids[0].price)
            best_ask = float(asks[0].price)

            bid_depth = sum(float(b.price) * float(b.size) for b in bids)
            ask_depth = sum(float(a.price) * float(a.size) for a in asks)

            return OrderbookSummary(
                best_bid=best_bid,
                best_ask=best_ask,
                bid_depth_usdc=bid_depth,
                ask_depth_usdc=ask_depth,
            )
        except Exception as e:
            logger.error("Failed to get orderbook for %s: %s", token_id, e)
            return None

    def get_executable_size(self, token_id: str, side: str, max_usdc: float) -> list[tuple[float, float]]:
        """Return list of (price, size) tuples fillable up to max_usdc."""
        try:
            book = self.client.get_order_book(token_id)
            levels = book.bids if side == "sell" else book.asks
            if not levels:
                return []

            fills = []
            remaining = max_usdc
            for level in levels:
                price = float(level.price)
                size = float(level.size)
                level_cost = price * size
                if level_cost <= remaining:
                    fills.append((price, size))
                    remaining -= level_cost
                else:
                    partial_size = remaining / price
                    if partial_size > 0:
                        fills.append((price, partial_size))
                    break
            return fills
        except Exception as e:
            logger.error("Failed to get executable size: %s", e)
            return []

    def place_limit_order(
        self, token_id: str, price: float, size: float, side: str
    ) -> dict | None:
        try:
            order_args = OrderArgs(
                token_id=token_id,
                price=price,
                size=size,
                side=side,
            )
            signed_order = self.client.create_order(order_args)
            resp = self.client.post_order(signed_order, OrderType.GTC)
            logger.info(
                "Placed %s order: token=%s price=%.4f size=%.2f resp=%s",
                side, token_id[:10], price, size, resp,
            )
            return resp
        except Exception as e:
            logger.error("Failed to place %s order: %s", side, e)
            return None

    def place_fok_order(
        self, token_id: str, price: float, size: float, side: str
    ) -> dict | None:
        try:
            order_args = OrderArgs(
                token_id=token_id,
                price=price,
                size=size,
                side=side,
            )
            signed_order = self.client.create_order(order_args)
            resp = self.client.post_order(signed_order, OrderType.FOK)
            logger.info(
                "Placed FOK %s order: token=%s price=%.4f size=%.2f resp=%s",
                side, token_id[:10], price, size, resp,
            )
            return resp
        except Exception as e:
            logger.error("Failed to place FOK %s order: %s", side, e)
            return None

    def cancel_order(self, order_id: str) -> bool:
        try:
            resp = self.client.cancel(order_id)
            logger.info("Cancelled order %s: %s", order_id, resp)
            return True
        except Exception as e:
            logger.error("Failed to cancel order %s: %s", order_id, e)
            return False

    def cancel_all_orders(self) -> bool:
        try:
            resp = self.client.cancel_all()
            logger.info("Cancelled all orders: %s", resp)
            return True
        except Exception as e:
            logger.error("Failed to cancel all orders: %s", e)
            return False
