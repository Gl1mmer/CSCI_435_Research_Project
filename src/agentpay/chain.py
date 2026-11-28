"""Chain client: start a local Anvil, deploy contracts, send transactions, mine, read.

Only the calls the runner needs. Every transaction is sent from one of Anvil's unlocked
test accounts, so no private key is involved. The account of each role follows the
convention of contracts/script/Deploy.s.sol and gas_one_task.sh:

    account 0 deployer, 1 requester, 2 worker, 3 verifier, 4 arbiter, 5 challenger
"""

import contextlib
import json
import shutil
import socket
import subprocess
import time
from pathlib import Path

from web3 import Web3

REPO = Path(__file__).resolve().parents[2]
ARTIFACTS = REPO / "contracts" / "out"

ROLES = ("deployer", "requester", "worker", "verifier", "arbiter", "challenger")

# Every transaction gets this gas limit. With a limit given, web3 does not call
# eth_estimateGas first, so a call that reverts is still mined (status 0) and its gas
# can be counted, instead of raising before it is sent. 1,000,000 is about twice the
# most expensive task call measured so far; deployments get their own, larger limit.
TX_GAS = 1_000_000
DEPLOY_GAS = 5_000_000


def free_port() -> int:
    """A TCP port that is free right now, chosen by the operating system."""
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


@contextlib.contextmanager
def local_anvil(port: int):
    """Start a fresh Anvil on this port, yield its RPC URL, stop it afterwards.

    A fresh chain per run makes addresses, nonces and gas the same every time a run is
    repeated.
    """
    if shutil.which("anvil") is None:
        raise RuntimeError("anvil is not on PATH; install Foundry 1.9.0 (see README)")
    process = subprocess.Popen(
        ["anvil", "--port", str(port), "--silent"],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    url = f"http://127.0.0.1:{port}"
    try:
        w3 = Web3(Web3.HTTPProvider(url))
        deadline = time.monotonic() + 30
        while not w3.is_connected():
            if process.poll() is not None or time.monotonic() > deadline:
                raise RuntimeError(f"anvil did not start on port {port}")
            time.sleep(0.05)
        yield url
    finally:
        process.terminate()
        process.wait(timeout=10)


def load_artifact(name: str) -> dict:
    """The JSON that `forge build` writes for one contract (abi, bytecode, metadata)."""
    path = ARTIFACTS / f"{name}.sol" / f"{name}.json"
    if not path.exists():
        raise FileNotFoundError(f"{path} is missing: run `forge build` in contracts/ first")
    with open(path) as f:
        return json.load(f)


class Chain:
    """One connection to a node, with the role accounts named."""

    def __init__(self, url: str):
        self.w3 = Web3(Web3.HTTPProvider(url))
        self.account = dict(zip(ROLES, self.w3.eth.accounts))

    def deploy(self, name: str, *args):
        """Deploy a contract from the deployer account. Returns (contract, gas used)."""
        artifact = load_artifact(name)
        abi, bytecode = artifact["abi"], artifact["bytecode"]["object"]
        factory = self.w3.eth.contract(abi=abi, bytecode=bytecode)
        tx = factory.constructor(*args).transact({"from": self.account["deployer"], "gas": DEPLOY_GAS})
        receipt = self.w3.eth.wait_for_transaction_receipt(tx)
        if receipt.status != 1:
            raise RuntimeError(f"deploying {name} reverted")
        return self.w3.eth.contract(address=receipt.contractAddress, abi=abi), receipt.gasUsed

    def send(self, call, role: str):
        """Send one contract call from a role's account.

        Returns (gas used, block number, status); status 1 is success, 0 a revert.
        """
        tx = call.transact({"from": self.account[role], "gas": TX_GAS})
        receipt = self.w3.eth.wait_for_transaction_receipt(tx)
        return receipt.gasUsed, receipt.blockNumber, receipt.status

    def block(self) -> int:
        """Number of the latest block."""
        return self.w3.eth.block_number

    def mine(self, n: int) -> None:
        """Mine n empty blocks (Anvil only)."""
        self.w3.provider.make_request("anvil_mine", [n])

    def task(self, escrow, task_id: int) -> tuple:
        """(requester, state, worker, payment, resultHash, deadline) of one task."""
        return tuple(escrow.functions.tasks(task_id).call())
