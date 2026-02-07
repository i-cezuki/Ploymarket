import csv
import logging
import os
import time
from dataclasses import dataclass


@dataclass
class TradeRecord:
    timestamp: float
    arb_type: str
    market_question: str
    condition_id: str
    yes_price: float
    no_price: float
    size_usdc: float
    profit_usdc: float
    tx_hash: str
    status: str  # "success", "partial", "failed"


class PnLTracker:
    def __init__(self, csv_path: str = "trades.csv"):
        self.csv_path = csv_path
        self.trades: list[TradeRecord] = []
        self._ensure_csv()

    def _ensure_csv(self):
        if not os.path.exists(self.csv_path):
            with open(self.csv_path, "w", newline="") as f:
                writer = csv.writer(f)
                writer.writerow([
                    "timestamp", "arb_type", "market", "condition_id",
                    "yes_price", "no_price", "size_usdc", "profit_usdc",
                    "tx_hash", "status",
                ])

    def record_trade(self, trade: TradeRecord):
        self.trades.append(trade)
        with open(self.csv_path, "a", newline="") as f:
            writer = csv.writer(f)
            writer.writerow([
                trade.timestamp, trade.arb_type, trade.market_question[:80],
                trade.condition_id, trade.yes_price, trade.no_price,
                trade.size_usdc, trade.profit_usdc, trade.tx_hash, trade.status,
            ])

    def get_summary(self) -> dict:
        if not self.trades:
            return {
                "total_trades": 0,
                "successful": 0,
                "failed": 0,
                "total_profit_usdc": 0.0,
                "total_volume_usdc": 0.0,
            }

        successful = [t for t in self.trades if t.status == "success"]
        return {
            "total_trades": len(self.trades),
            "successful": len(successful),
            "failed": len(self.trades) - len(successful),
            "total_profit_usdc": sum(t.profit_usdc for t in successful),
            "total_volume_usdc": sum(t.size_usdc for t in self.trades),
        }

    def print_summary(self):
        s = self.get_summary()
        logger = logging.getLogger(__name__)
        logger.info(
            "P&L Summary: trades=%d (ok=%d fail=%d) | profit=$%.4f | volume=$%.2f",
            s["total_trades"], s["successful"], s["failed"],
            s["total_profit_usdc"], s["total_volume_usdc"],
        )


def setup_logging(level: int = logging.INFO):
    logging.basicConfig(
        level=level,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )
