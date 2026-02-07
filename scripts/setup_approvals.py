"""
One-time setup script: approve USDC and CTF tokens for the exchange contracts.
Run this before starting the bot for the first time.

Usage:
    python -m scripts.setup_approvals
"""

import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import logging

from config.settings import CTF_ADDRESS, CTF_EXCHANGE_ADDRESS, NEG_RISK_EXCHANGE_ADDRESS
from src.ctf_client import CTFClient

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger(__name__)


def main():
    client = CTFClient()

    balance = client.get_usdc_balance()
    logger.info("Current USDC.e balance: %.2f", balance)

    if balance == 0:
        logger.warning("No USDC.e balance found. Please fund your wallet first.")
        return

    # 1. Approve USDC for CTF contract (needed for splitPosition)
    allowance = client.check_usdc_allowance(CTF_ADDRESS)
    if allowance < 1_000_000:
        logger.info("Approving USDC for CTF contract...")
        tx = client.approve_usdc_for_ctf()
        if tx:
            logger.info("USDC approval for CTF: OK (tx=%s)", tx)
        else:
            logger.error("USDC approval for CTF: FAILED")
            return
    else:
        logger.info("USDC already approved for CTF contract")

    # 2. Approve CTF tokens for Exchange (needed for selling on CLOB)
    if not client.check_ctf_approval(CTF_EXCHANGE_ADDRESS):
        logger.info("Approving CTF tokens for Exchange...")
        tx = client.approve_ctf_for_exchange()
        if tx:
            logger.info("CTF approval for Exchange: OK (tx=%s)", tx)
        else:
            logger.error("CTF approval for Exchange: FAILED")
            return
    else:
        logger.info("CTF tokens already approved for Exchange")

    # 3. Approve CTF tokens for Neg Risk Exchange (optional, for multi-outcome markets)
    if not client.check_ctf_approval(NEG_RISK_EXCHANGE_ADDRESS):
        logger.info("Approving CTF tokens for Neg Risk Exchange...")
        tx = client.approve_ctf_for_neg_risk_exchange()
        if tx:
            logger.info("CTF approval for Neg Risk Exchange: OK (tx=%s)", tx)
        else:
            logger.error("CTF approval for Neg Risk Exchange: FAILED")
            return
    else:
        logger.info("CTF tokens already approved for Neg Risk Exchange")

    logger.info("All approvals complete! You can now run the bot.")


if __name__ == "__main__":
    main()
