import logging
import time
from dataclasses import dataclass

import requests

from config.settings import GAMMA_API_URL

logger = logging.getLogger(__name__)


@dataclass
class MarketInfo:
    condition_id: str
    question: str
    token_yes: str
    token_no: str
    volume: float
    active: bool


class MarketScanner:
    def __init__(self):
        self.markets: list[MarketInfo] = []
        self._last_refresh = 0.0

    def refresh_markets(self, force: bool = False, refresh_interval: float = 300) -> list[MarketInfo]:
        now = time.time()
        if not force and (now - self._last_refresh) < refresh_interval:
            return self.markets

        logger.info("Refreshing market list from Gamma API...")
        self.markets = self._fetch_markets()
        self._last_refresh = now
        logger.info("Found %d active binary markets", len(self.markets))
        return self.markets

    def _fetch_markets(self) -> list[MarketInfo]:
        markets = []
        offset = 0
        limit = 100

        while True:
            try:
                resp = requests.get(
                    f"{GAMMA_API_URL}/markets",
                    params={
                        "limit": limit,
                        "offset": offset,
                        "active": "true",
                        "closed": "false",
                    },
                    timeout=30,
                )
                resp.raise_for_status()
                data = resp.json()
            except Exception as e:
                logger.error("Failed to fetch markets (offset=%d): %s", offset, e)
                break

            if not data:
                break

            for m in data:
                parsed = self._parse_market(m)
                if parsed:
                    markets.append(parsed)

            if len(data) < limit:
                break
            offset += limit

        return markets

    def _parse_market(self, raw: dict) -> MarketInfo | None:
        try:
            condition_id = raw.get("conditionId", "")
            question = raw.get("question", "")
            tokens = raw.get("clobTokenIds")

            if not condition_id or not tokens:
                return None

            # Expect exactly 2 tokens for binary markets
            if isinstance(tokens, str):
                # Sometimes returned as JSON string
                import json
                tokens = json.loads(tokens)

            if not isinstance(tokens, list) or len(tokens) != 2:
                return None

            volume_str = raw.get("volume", "0")
            volume = float(volume_str) if volume_str else 0.0

            active = raw.get("active", False)
            closed = raw.get("closed", True)

            if not active or closed:
                return None

            return MarketInfo(
                condition_id=condition_id,
                question=question,
                token_yes=tokens[0],
                token_no=tokens[1],
                volume=volume,
                active=True,
            )
        except Exception as e:
            logger.debug("Skipping unparseable market: %s", e)
            return None
