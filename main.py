"""
Poly-Split Arb (PSA) Bot

Detects and executes structural arbitrage on Polymarket using CTF Split/Merge.

Usage:
    python main.py              # Live trading
    python main.py --dry-run    # Monitor only, no real trades
"""

import argparse
import sys
import time
import logging

from config.settings import MARKET_REFRESH_SECONDS, SCAN_INTERVAL_SECONDS
from src.arb_detector import ArbDetector
from src.clob_client import PolymarketClobClient
from src.ctf_client import CTFClient
from src.executor import ArbExecutor
from src.logger import PnLTracker, setup_logging
from src.market_scanner import MarketScanner

logger = logging.getLogger(__name__)


def main():
    parser = argparse.ArgumentParser(description="Poly-Split Arb Bot")
    parser.add_argument("--dry-run", action="store_true", help="Monitor only, no real trades")
    args = parser.parse_args()

    setup_logging()

    if args.dry_run:
        logger.info("=== PSA Bot starting in DRY RUN mode ===")
    else:
        logger.info("=== PSA Bot starting in LIVE mode ===")

    # Initialize components
    clob = PolymarketClobClient()
    ctf = CTFClient()
    scanner = MarketScanner()
    detector = ArbDetector(clob)
    tracker = PnLTracker()
    executor = ArbExecutor(clob, ctf, tracker)

    # Show initial balance
    balance = ctf.get_usdc_balance()
    logger.info("USDC.e balance: $%.2f", balance)

    if not args.dry_run and balance < 5:
        logger.error("Insufficient USDC.e balance for trading. Minimum is $5.")
        sys.exit(1)

    cycle = 0
    try:
        while True:
            cycle += 1

            try:
                # Refresh market list periodically
                markets = scanner.refresh_markets(refresh_interval=MARKET_REFRESH_SECONDS)

                if not markets:
                    logger.warning("No active markets found, retrying...")
                    time.sleep(SCAN_INTERVAL_SECONDS)
                    continue

                # Scan each market for arb opportunities
                opportunities = []
                for market in markets:
                    opp = detector.scan_market(market)
                    if opp:
                        opportunities.append(opp)

                if opportunities:
                    # Sort by estimated profit (best first)
                    opportunities.sort(key=lambda o: o.estimated_profit_usdc, reverse=True)

                    logger.info(
                        "Cycle %d: found %d opportunities (best: $%.4f)",
                        cycle, len(opportunities), opportunities[0].estimated_profit_usdc,
                    )

                    # Execute the best opportunity
                    best = opportunities[0]
                    executor.execute(best, dry_run=args.dry_run)
                else:
                    if cycle % 20 == 0:  # Log every ~60s at 3s intervals
                        logger.info(
                            "Cycle %d: scanned %d markets, no opportunities",
                            cycle, len(markets),
                        )

                # Print P&L summary periodically
                if cycle % 100 == 0:
                    tracker.print_summary()

            except KeyboardInterrupt:
                raise
            except Exception as e:
                logger.error("Error in main loop: %s", e, exc_info=True)

            time.sleep(SCAN_INTERVAL_SECONDS)

    except KeyboardInterrupt:
        logger.info("Shutdown signal received.")

    tracker.print_summary()
    logger.info("Bot stopped.")


if __name__ == "__main__":
    main()
