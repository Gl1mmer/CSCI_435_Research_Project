"""One task through A, C and B (not challenged, then challenged) on a fresh Anvil.

Prints the gas of every transaction and the final state of each task. It repeats
contracts/script/gas_one_task.sh from Python, with the same deploy order, funding and
approvals, so its numbers can be compared with the README's table.

    python scripts/demo_one_task.py
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from web3 import Web3

from agentpay.chain import Chain, free_port, local_anvil

PAYMENT = 1_000_000  # 1 mUSD
FUNDS = 10_000_000  # 10 mUSD per funded account, approved to each escrow, as in the shell script
STATE = {5: "Paid", 6: "Refunded"}


def main():
    with local_anvil(free_port()) as url:
        chain = Chain(url)
        acct = chain.account
        token, _ = chain.deploy("MockUSD")
        escrow_a, _ = chain.deploy("RequesterApproveEscrow", token.address, 5, 5, 5)
        escrow_c, _ = chain.deploy("VerifierAttestedEscrow", token.address, 5, 5, 5, acct["verifier"], 10_000)
        escrow_b, _ = chain.deploy(
            "OptimisticStakeEscrow", token.address, 5, 5, 5, 5, acct["arbiter"], 1_000
        )

        for role in ("requester", "worker", "challenger"):
            chain.send(token.functions.mint(acct[role], FUNDS), role)
            for escrow in (escrow_a, escrow_c, escrow_b):
                chain.send(token.functions.approve(escrow.address, FUNDS), role)

        result = Web3.keccak(text="result")
        f_a, f_c, f_b = escrow_a.functions, escrow_c.functions, escrow_b.functions
        worker = acct["worker"]

        def task(title, escrow, task_id, steps):
            print(title)
            total = 0
            for label, role, call, mine_before in steps:
                if mine_before:
                    chain.mine(mine_before)
                gas, _, status = chain.send(call, role)
                assert status == 1, f"{label} reverted"
                total += gas
                print(f"  {label:<14} {role:<11} {gas:>8}")
            state = chain.task(escrow, task_id)[1]
            print(f"  {'total for the task':<26} {total:>8}   final state {STATE.get(state, state)}\n")

        task("A requester-approve: approved", escrow_a, 1, [
            ("createTask", "requester", f_a.createTask(worker, PAYMENT), 0),
            ("acceptTask", "worker", f_a.acceptTask(1), 0),
            ("submitResult", "worker", f_a.submitResult(1, result), 0),
            ("approve", "requester", f_a.approve(1), 0),
        ])
        task("C verifier-attested: passed", escrow_c, 1, [
            ("createTask", "requester", f_c.createTask(worker, PAYMENT), 0),
            ("acceptTask", "worker", f_c.acceptTask(1), 0),
            ("submitResult", "worker", f_c.submitResult(1, result), 0),
            ("attest", "verifier", f_c.attest(1, True), 0),
        ])
        task("B optimistic stake: not challenged", escrow_b, 1, [
            ("createTask", "requester", f_b.createTask(worker, PAYMENT), 0),
            ("acceptTask", "worker", f_b.acceptTask(1), 0),
            ("submitResult", "worker", f_b.submitResult(1, result), 0),
            ("finalize", "worker", f_b.finalize(1), 6),  # mine 6 blocks: the 5-block window passes
        ])
        task("B optimistic stake: challenged, challenge upheld", escrow_b, 2, [
            ("createTask", "requester", f_b.createTask(worker, PAYMENT), 0),
            ("acceptTask", "worker", f_b.acceptTask(2), 0),
            ("submitResult", "worker", f_b.submitResult(2, result), 0),
            ("challenge", "challenger", f_b.challenge(2), 0),
            ("resolve", "arbiter", f_b.resolve(2, False), 0),
        ])

        for escrow in (escrow_a, escrow_c, escrow_b):
            assert token.functions.balanceOf(escrow.address).call() == 0, "an escrow still holds tokens"
        print("all escrows are empty")


if __name__ == "__main__":
    main()
