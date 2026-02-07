import os
from dotenv import load_dotenv

load_dotenv()

# --- Wallet / RPC ---
PRIVATE_KEY = os.getenv("PRIVATE_KEY", "")
POLYGON_RPC_URL = os.getenv("POLYGON_RPC_URL", "https://polygon-rpc.com")
FUNDER_ADDRESS = os.getenv("FUNDER_ADDRESS", "")
CHAIN_ID = 137  # Polygon mainnet

# --- CLOB API credentials ---
CLOB_API_KEY = os.getenv("CLOB_API_KEY", "")
CLOB_API_SECRET = os.getenv("CLOB_API_SECRET", "")
CLOB_API_PASSPHRASE = os.getenv("CLOB_API_PASSPHRASE", "")
CLOB_API_URL = "https://clob.polymarket.com"

# --- Contract addresses (Polygon) ---
CTF_ADDRESS = "0x4D97DCd97eC945f40cF65F87097ACe5EA0476045"
USDC_ADDRESS = "0x2791Bca1f2de4661ED88A30C99A7a9449Aa84174"  # USDC.e
CTF_EXCHANGE_ADDRESS = "0x4bFb41d5B3570DeFd03C39a9A4D8dE6Bd8B8982E"
NEG_RISK_EXCHANGE_ADDRESS = "0xC5d563A36AE78145C45a50134d48A1215220f80a"

# --- Arbitrage thresholds ---
MIN_PROFIT_THRESHOLD = 0.005  # 0.5% minimum profit rate
MAX_TRADE_SIZE_USDC = 50      # Max per-trade size in USDC
MIN_TRADE_SIZE_USDC = 5       # Min per-trade size in USDC
GAS_BUFFER_USDC = 0.05        # Gas cost buffer in USDC

# --- Monitoring ---
SCAN_INTERVAL_SECONDS = 3     # Orderbook scan interval
MARKET_REFRESH_SECONDS = 300  # Market list refresh interval (5 min)
MIN_ORDERBOOK_DEPTH_USDC = 20 # Minimum orderbook depth

# --- Gamma API ---
GAMMA_API_URL = "https://gamma-api.polymarket.com"
