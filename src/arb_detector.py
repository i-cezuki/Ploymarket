import logging
from dataclasses import dataclass

from config.settings import (
    GAS_BUFFER_USDC,
    MAX_TRADE_SIZE_USDC,
    MIN_ORDERBOOK_DEPTH_USDC,
    MIN_PROFIT_THRESHOLD,
    MIN_TRADE_SIZE_USDC,
)
from src.clob_client import OrderbookSummary, PolymarketClobClient
from src.market_scanner import MarketInfo

logger = logging.getLogger(__name__)


@dataclass
class ArbOpportunity:
    arb_type: str  # "split" or "merge"
    market: MarketInfo
    yes_price: float  # bid for split, ask for merge
    no_price: float   # bid for split, ask for merge
    spread: float     # total price deviation from 1.0
    profit_pct: float
    max_size_usdc: float
    estimated_profit_usdc: float


class ArbDetector:
    def __init__(self, clob: PolymarketClobClient):
        self.clob = clob

    def scan_market(self, market: MarketInfo) -> ArbOpportunity | None:
        yes_book = self.clob.get_orderbook(market.token_yes)
        no_book = self.clob.get_orderbook(market.token_no)

        if not yes_book or not no_book:
            return None

        # Check both arb types
        split = self._check_split_arb(market, yes_book, no_book)
        if split:
            return split

        merge = self._check_merge_arb(market, yes_book, no_book)
        if merge:
            return merge

        return None

    def _check_split_arb(
        self, market: MarketInfo, yes_book: OrderbookSummary, no_book: OrderbookSummary
    ) -> ArbOpportunity | None:
        """
        Split Arb: best_yes_bid + best_no_bid > 1.0 + threshold + gas
        Strategy: Split 1 USDC -> Yes + No, sell both at bid prices.
        """
        bid_sum = yes_book.best_bid + no_book.best_bid
        threshold = 1.0 + MIN_PROFIT_THRESHOLD + GAS_BUFFER_USDC

        if bid_sum <= threshold:
            return None

        # Check minimum orderbook depth
        if yes_book.bid_depth_usdc < MIN_ORDERBOOK_DEPTH_USDC:
            return None
        if no_book.bid_depth_usdc < MIN_ORDERBOOK_DEPTH_USDC:
            return None

        # Calculate executable size (limited by both sides' bid depth)
        max_size = min(
            yes_book.bid_depth_usdc / yes_book.best_bid,
            no_book.bid_depth_usdc / no_book.best_bid,
            MAX_TRADE_SIZE_USDC,
        )
        max_size = max(max_size, 0)

        if max_size < MIN_TRADE_SIZE_USDC:
            return None

        spread = bid_sum - 1.0
        profit_pct = spread - GAS_BUFFER_USDC
        estimated_profit = profit_pct * max_size

        logger.info(
            "SPLIT ARB: %s | Yes bid=%.4f No bid=%.4f | sum=%.4f | profit≈$%.4f",
            market.question[:50], yes_book.best_bid, no_book.best_bid,
            bid_sum, estimated_profit,
        )

        return ArbOpportunity(
            arb_type="split",
            market=market,
            yes_price=yes_book.best_bid,
            no_price=no_book.best_bid,
            spread=spread,
            profit_pct=profit_pct,
            max_size_usdc=max_size,
            estimated_profit_usdc=estimated_profit,
        )

    def _check_merge_arb(
        self, market: MarketInfo, yes_book: OrderbookSummary, no_book: OrderbookSummary
    ) -> ArbOpportunity | None:
        """
        Merge Arb: best_yes_ask + best_no_ask < 1.0 - threshold - gas
        Strategy: Buy Yes + No at ask prices, merge into 1 USDC.
        """
        ask_sum = yes_book.best_ask + no_book.best_ask
        threshold = 1.0 - MIN_PROFIT_THRESHOLD - GAS_BUFFER_USDC

        if ask_sum >= threshold:
            return None

        # Check minimum orderbook depth
        if yes_book.ask_depth_usdc < MIN_ORDERBOOK_DEPTH_USDC:
            return None
        if no_book.ask_depth_usdc < MIN_ORDERBOOK_DEPTH_USDC:
            return None

        # Calculate executable size
        max_size = min(
            yes_book.ask_depth_usdc / yes_book.best_ask,
            no_book.ask_depth_usdc / no_book.best_ask,
            MAX_TRADE_SIZE_USDC,
        )
        max_size = max(max_size, 0)

        if max_size < MIN_TRADE_SIZE_USDC:
            return None

        spread = 1.0 - ask_sum
        profit_pct = spread - GAS_BUFFER_USDC
        estimated_profit = profit_pct * max_size

        logger.info(
            "MERGE ARB: %s | Yes ask=%.4f No ask=%.4f | sum=%.4f | profit≈$%.4f",
            market.question[:50], yes_book.best_ask, no_book.best_ask,
            ask_sum, estimated_profit,
        )

        return ArbOpportunity(
            arb_type="merge",
            market=market,
            yes_price=yes_book.best_ask,
            no_price=no_book.best_ask,
            spread=spread,
            profit_pct=profit_pct,
            max_size_usdc=max_size,
            estimated_profit_usdc=estimated_profit,
        )
