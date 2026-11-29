"""Take a dated snapshot of gas prices and the ETH price, and write data/gas_prices.json.

    python scripts/fetch_gas_prices.py

- l1: eth_gasPrice of Ethereum mainnet, from a public RPC
- l2: eth_gasPrice of Base, an L2, from its public RPC
- eth_usd: the ETH/USD price from CoinGecko's public API

Each entry records its URL, the UTC time it was read and, for the chains, the chain id
and the latest block number. The snapshot used by the experiments is committed; it is
never edited by hand. Run this again only to take a new snapshot, and then rerun every
experiment that uses it.

Limitation: the L2 price covers the L2 execution fee only. A real L2 transaction also
pays an L1 data fee, which this snapshot leaves out.
"""

import argparse
import datetime
import json
import sys
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from web3 import Web3

from agentpay.chain import REPO

L1_RPC = "https://ethereum-rpc.publicnode.com"
L2_RPC = "https://mainnet.base.org"
ETH_USD_URL = "https://api.coingecko.com/api/v3/simple/price?ids=ethereum&vs_currencies=usd"
CHAIN_ID = {"l1": 1, "l2": 8453}  # Ethereum mainnet, Base


def now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")


def chain_gas_price(level: str, url: str) -> dict:
    w3 = Web3(Web3.HTTPProvider(url, request_kwargs={"timeout": 30}))
    chain_id = w3.eth.chain_id
    if chain_id != CHAIN_ID[level]:
        sys.exit(f"{url} is chain {chain_id}, expected {CHAIN_ID[level]}")
    block = w3.eth.block_number
    price = w3.eth.gas_price
    return {
        "source": "eth_gasPrice",
        "url": url,
        "chain_id": chain_id,
        "block_number": block,
        "gas_price_wei": price,
        "gas_price_gwei": price / 1e9,
        "utc": now(),
    }


def eth_usd() -> dict:
    request = urllib.request.Request(ETH_USD_URL, headers={"User-Agent": "gas-price-snapshot"})
    with urllib.request.urlopen(request, timeout=30) as response:
        price = json.load(response)["ethereum"]["usd"]
    return {"source": "CoinGecko simple price", "url": ETH_USD_URL, "price": float(price), "utc": now()}


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--out", default=str(REPO / "data" / "gas_prices.json"))
    args = parser.parse_args()

    snapshot = {
        "l1": chain_gas_price("l1", L1_RPC),
        "l2": chain_gas_price("l2", L2_RPC),
        "eth_usd": eth_usd(),
        "note": "L2 price is the execution gas price only; the L1 data fee of an L2 transaction is not included.",
    }
    with open(args.out, "w") as f:
        json.dump(snapshot, f, indent=2)
        f.write("\n")
    for level in ("l1", "l2"):
        e = snapshot[level]
        print(f"{level}: {e['gas_price_gwei']:.6f} gwei at block {e['block_number']} ({e['url']})")
    print(f"ETH/USD: {snapshot['eth_usd']['price']} ({ETH_USD_URL})")
    print(f"wrote {args.out}")


if __name__ == "__main__":
    main()
