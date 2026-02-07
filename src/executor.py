import logging
import time

from config.settings import MIN_TRADE_SIZE_USDC
from src.arb_detector import ArbOpportunity
from src.clob_client import PolymarketClobClient
from src.ctf_client import CTFClient
from src.logger import PnLTracker, TradeRecord

logger = logging.getLogger(__name__)


class ArbExecutor:
    def __init__(self, clob: PolymarketClobClient, ctf: CTFClient, tracker: PnLTracker):
        self.clob = clob
        self.ctf = ctf
        self.tracker = tracker

    def execute(self, opp: ArbOpportunity, dry_run: bool = False) -> bool:
        if opp.arb_type == "split":
            return self._execute_split(opp, dry_run)
        elif opp.arb_type == "merge":
            return self._execute_merge(opp, dry_run)
        else:
            logger.error("Unknown arb type: %s", opp.arb_type)
            return False

    def _execute_split(self, opp: ArbOpportunity, dry_run: bool) -> bool:
        """
        Split Arb:
        1. Check USDC balance
        2. Split USDC -> Yes + No via CTF
        3. Sell Yes tokens at bid
        4. Sell No tokens at bid
        """
        market = opp.market
        size = opp.max_size_usdc

        logger.info(
            "Executing SPLIT ARB: %s | size=$%.2f | est_profit=$%.4f",
            market.question[:50], size, opp.estimated_profit_usdc,
        )

        if dry_run:
            logger.info("[DRY RUN] Would split $%.2f and sell Yes@%.4f No@%.4f",
                        size, opp.yes_price, opp.no_price)
            self.tracker.record_trade(TradeRecord(
                timestamp=time.time(), arb_type="split",
                market_question=market.question, condition_id=market.condition_id,
                yes_price=opp.yes_price, no_price=opp.no_price,
                size_usdc=size, profit_usdc=opp.estimated_profit_usdc,
                tx_hash="dry_run", status="dry_run",
            ))
            return True

        # 1. Check USDC balance
        balance = self.ctf.get_usdc_balance()
        if balance < size:
            logger.warning("Insufficient USDC: have $%.2f, need $%.2f", balance, size)
            if balance >= MIN_TRADE_SIZE_USDC:
                size = balance
                logger.info("Adjusted trade size to $%.2f", size)
            else:
                return False

        # 2. Split position
        tx = self.ctf.split_position(market.condition_id, size)
        if not tx:
            logger.error("Split transaction failed")
            self._record_failed(opp, size, "split_failed")
            return False

        # 3. Sell Yes tokens at bid
        yes_result = self.clob.place_fok_order(
            market.token_yes, opp.yes_price, size, "SELL"
        )

        # 4. Sell No tokens at bid
        no_result = self.clob.place_fok_order(
            market.token_no, opp.no_price, size, "SELL"
        )

        # Evaluate results
        if yes_result and no_result:
            actual_profit = (opp.yes_price + opp.no_price - 1.0) * size
            self.tracker.record_trade(TradeRecord(
                timestamp=time.time(), arb_type="split",
                market_question=market.question, condition_id=market.condition_id,
                yes_price=opp.yes_price, no_price=opp.no_price,
                size_usdc=size, profit_usdc=actual_profit,
                tx_hash=tx, status="success",
            ))
            logger.info("Split arb completed: profit=$%.4f", actual_profit)
            return True
        else:
            # Partial fill - try to dump remaining tokens at market
            logger.warning("Partial fill on split arb, attempting cleanup")
            if not yes_result:
                self.clob.place_fok_order(
                    market.token_yes, opp.yes_price * 0.99, size, "SELL"
                )
            if not no_result:
                self.clob.place_fok_order(
                    market.token_no, opp.no_price * 0.99, size, "SELL"
                )
            self._record_failed(opp, size, "partial_fill")
            return False

    def _execute_merge(self, opp: ArbOpportunity, dry_run: bool) -> bool:
        """
        Merge Arb:
        1. Buy Yes tokens at ask (FOK)
        2. Buy No tokens at ask (FOK)
        3. If both filled, merge -> USDC
        4. If partial, cancel unfilled and dump filled at market
        """
        market = opp.market
        size = opp.max_size_usdc

        logger.info(
            "Executing MERGE ARB: %s | size=$%.2f | est_profit=$%.4f",
            market.question[:50], size, opp.estimated_profit_usdc,
        )

        if dry_run:
            logger.info("[DRY RUN] Would buy Yes@%.4f No@%.4f and merge $%.2f",
                        opp.yes_price, opp.no_price, size)
            self.tracker.record_trade(TradeRecord(
                timestamp=time.time(), arb_type="merge",
                market_question=market.question, condition_id=market.condition_id,
                yes_price=opp.yes_price, no_price=opp.no_price,
                size_usdc=size, profit_usdc=opp.estimated_profit_usdc,
                tx_hash="dry_run", status="dry_run",
            ))
            return True

        # 1. Check USDC balance for buying
        total_cost = (opp.yes_price + opp.no_price) * size
        balance = self.ctf.get_usdc_balance()
        if balance < total_cost:
            logger.warning("Insufficient USDC: have $%.2f, need $%.2f", balance, total_cost)
            adjusted_size = balance / (opp.yes_price + opp.no_price)
            if adjusted_size >= MIN_TRADE_SIZE_USDC:
                size = adjusted_size
                logger.info("Adjusted trade size to $%.2f", size)
            else:
                return False

        # 2. Buy Yes tokens (FOK)
        yes_result = self.clob.place_fok_order(
            market.token_yes, opp.yes_price, size, "BUY"
        )

        if not yes_result:
            logger.warning("Failed to buy Yes tokens, aborting merge arb")
            self._record_failed(opp, size, "yes_buy_failed")
            return False

        # 3. Buy No tokens (FOK)
        no_result = self.clob.place_fok_order(
            market.token_no, opp.no_price, size, "BUY"
        )

        if not no_result:
            # Partial fill - dump Yes tokens
            logger.warning("Failed to buy No tokens, dumping Yes tokens")
            self.clob.place_fok_order(
                market.token_yes, opp.yes_price * 0.99, size, "SELL"
            )
            self._record_failed(opp, size, "no_buy_failed")
            return False

        # 4. Merge positions
        tx = self.ctf.merge_positions(market.condition_id, size)
        if not tx:
            logger.error("Merge transaction failed - tokens are stuck!")
            self._record_failed(opp, size, "merge_failed")
            return False

        actual_profit = (1.0 - opp.yes_price - opp.no_price) * size
        self.tracker.record_trade(TradeRecord(
            timestamp=time.time(), arb_type="merge",
            market_question=market.question, condition_id=market.condition_id,
            yes_price=opp.yes_price, no_price=opp.no_price,
            size_usdc=size, profit_usdc=actual_profit,
            tx_hash=tx, status="success",
        ))
        logger.info("Merge arb completed: profit=$%.4f", actual_profit)
        return True

    def _record_failed(self, opp: ArbOpportunity, size: float, reason: str):
        self.tracker.record_trade(TradeRecord(
            timestamp=time.time(), arb_type=opp.arb_type,
            market_question=opp.market.question,
            condition_id=opp.market.condition_id,
            yes_price=opp.yes_price, no_price=opp.no_price,
            size_usdc=size, profit_usdc=0.0,
            tx_hash="", status=reason,
        ))
