import logging

from web3 import Web3

from config.settings import (
    CHAIN_ID,
    CTF_ADDRESS,
    CTF_EXCHANGE_ADDRESS,
    FUNDER_ADDRESS,
    NEG_RISK_EXCHANGE_ADDRESS,
    POLYGON_RPC_URL,
    PRIVATE_KEY,
    USDC_ADDRESS,
)

logger = logging.getLogger(__name__)

# Minimal ABIs for the operations we need
CTF_ABI = [
    {
        "inputs": [
            {"name": "collateralToken", "type": "address"},
            {"name": "parentCollectionId", "type": "bytes32"},
            {"name": "conditionId", "type": "bytes32"},
            {"name": "partition", "type": "uint256[]"},
            {"name": "amount", "type": "uint256"},
        ],
        "name": "splitPosition",
        "outputs": [],
        "stateMutability": "nonpayable",
        "type": "function",
    },
    {
        "inputs": [
            {"name": "collateralToken", "type": "address"},
            {"name": "parentCollectionId", "type": "bytes32"},
            {"name": "conditionId", "type": "bytes32"},
            {"name": "partition", "type": "uint256[]"},
            {"name": "amount", "type": "uint256"},
        ],
        "name": "mergePositions",
        "outputs": [],
        "stateMutability": "nonpayable",
        "type": "function",
    },
    {
        "inputs": [
            {"name": "account", "type": "address"},
            {"name": "id", "type": "uint256"},
        ],
        "name": "balanceOf",
        "outputs": [{"name": "", "type": "uint256"}],
        "stateMutability": "view",
        "type": "function",
    },
    {
        "inputs": [
            {"name": "operator", "type": "address"},
            {"name": "approved", "type": "bool"},
        ],
        "name": "setApprovalForAll",
        "outputs": [],
        "stateMutability": "nonpayable",
        "type": "function",
    },
    {
        "inputs": [
            {"name": "account", "type": "address"},
            {"name": "operator", "type": "address"},
        ],
        "name": "isApprovedForAll",
        "outputs": [{"name": "", "type": "bool"}],
        "stateMutability": "view",
        "type": "function",
    },
]

ERC20_ABI = [
    {
        "inputs": [
            {"name": "spender", "type": "address"},
            {"name": "amount", "type": "uint256"},
        ],
        "name": "approve",
        "outputs": [{"name": "", "type": "bool"}],
        "stateMutability": "nonpayable",
        "type": "function",
    },
    {
        "inputs": [
            {"name": "account", "type": "address"},
        ],
        "name": "balanceOf",
        "outputs": [{"name": "", "type": "uint256"}],
        "stateMutability": "view",
        "type": "function",
    },
    {
        "inputs": [
            {"name": "owner", "type": "address"},
            {"name": "spender", "type": "address"},
        ],
        "name": "allowance",
        "outputs": [{"name": "", "type": "uint256"}],
        "stateMutability": "view",
        "type": "function",
    },
]

# USDC.e has 6 decimals
USDC_DECIMALS = 6


class CTFClient:
    def __init__(self):
        self.w3 = Web3(Web3.HTTPProvider(POLYGON_RPC_URL))
        if not self.w3.is_connected():
            raise ConnectionError(f"Cannot connect to Polygon RPC: {POLYGON_RPC_URL}")

        self.account = self.w3.eth.account.from_key(PRIVATE_KEY)
        self.address = self.account.address

        self.ctf = self.w3.eth.contract(
            address=Web3.to_checksum_address(CTF_ADDRESS),
            abi=CTF_ABI,
        )
        self.usdc = self.w3.eth.contract(
            address=Web3.to_checksum_address(USDC_ADDRESS),
            abi=ERC20_ABI,
        )

        logger.info("CTF client initialized, wallet=%s", self.address)

    def _send_tx(self, tx_func, description: str) -> str | None:
        try:
            nonce = self.w3.eth.get_transaction_count(self.address)
            tx = tx_func.build_transaction({
                "from": self.address,
                "nonce": nonce,
                "chainId": CHAIN_ID,
                "gas": 500_000,
                "maxFeePerGas": self.w3.eth.gas_price * 2,
                "maxPriorityFeePerGas": self.w3.to_wei(30, "gwei"),
            })
            signed = self.account.sign_transaction(tx)
            tx_hash = self.w3.eth.send_raw_transaction(signed.raw_transaction)
            receipt = self.w3.eth.wait_for_transaction_receipt(tx_hash, timeout=120)
            if receipt.status == 1:
                logger.info("%s succeeded: tx=%s", description, tx_hash.hex())
                return tx_hash.hex()
            else:
                logger.error("%s reverted: tx=%s", description, tx_hash.hex())
                return None
        except Exception as e:
            logger.error("%s failed: %s", description, e)
            return None

    def get_usdc_balance(self) -> float:
        raw = self.usdc.functions.balanceOf(self.address).call()
        return raw / (10 ** USDC_DECIMALS)

    def get_token_balance(self, token_id: str) -> float:
        token_int = int(token_id)
        raw = self.ctf.functions.balanceOf(self.address, token_int).call()
        return raw / (10 ** USDC_DECIMALS)

    def split_position(self, condition_id: str, amount_usdc: float) -> str | None:
        amount_raw = int(amount_usdc * (10 ** USDC_DECIMALS))
        parent_collection_id = bytes(32)  # 0x0 for root
        partition = [1, 2]  # Binary outcome: Yes=1, No=2

        tx_func = self.ctf.functions.splitPosition(
            Web3.to_checksum_address(USDC_ADDRESS),
            parent_collection_id,
            bytes.fromhex(condition_id.replace("0x", "")),
            partition,
            amount_raw,
        )
        return self._send_tx(tx_func, f"Split {amount_usdc} USDC on {condition_id[:10]}")

    def merge_positions(self, condition_id: str, amount_usdc: float) -> str | None:
        amount_raw = int(amount_usdc * (10 ** USDC_DECIMALS))
        parent_collection_id = bytes(32)
        partition = [1, 2]

        tx_func = self.ctf.functions.mergePositions(
            Web3.to_checksum_address(USDC_ADDRESS),
            parent_collection_id,
            bytes.fromhex(condition_id.replace("0x", "")),
            partition,
            amount_raw,
        )
        return self._send_tx(tx_func, f"Merge {amount_usdc} USDC on {condition_id[:10]}")

    def approve_usdc_for_ctf(self, amount: int = 2**256 - 1) -> str | None:
        tx_func = self.usdc.functions.approve(
            Web3.to_checksum_address(CTF_ADDRESS), amount
        )
        return self._send_tx(tx_func, "Approve USDC for CTF")

    def approve_ctf_for_exchange(self) -> str | None:
        tx_func = self.ctf.functions.setApprovalForAll(
            Web3.to_checksum_address(CTF_EXCHANGE_ADDRESS), True
        )
        return self._send_tx(tx_func, "Approve CTF tokens for Exchange")

    def approve_ctf_for_neg_risk_exchange(self) -> str | None:
        tx_func = self.ctf.functions.setApprovalForAll(
            Web3.to_checksum_address(NEG_RISK_EXCHANGE_ADDRESS), True
        )
        return self._send_tx(tx_func, "Approve CTF tokens for Neg Risk Exchange")

    def check_usdc_allowance(self, spender: str) -> float:
        raw = self.usdc.functions.allowance(
            self.address, Web3.to_checksum_address(spender)
        ).call()
        return raw / (10 ** USDC_DECIMALS)

    def check_ctf_approval(self, operator: str) -> bool:
        return self.ctf.functions.isApprovedForAll(
            self.address, Web3.to_checksum_address(operator)
        ).call()
