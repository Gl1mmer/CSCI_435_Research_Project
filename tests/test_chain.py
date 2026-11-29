"""The chain client against a real Anvil: one task per settlement path.

Each test gets a fresh chain with the token and all three escrows deployed and the
requester, worker and challenger funded. Every test checks the task's final state and
that the escrow holds nothing afterwards.
"""

import shutil

import pytest
from web3 import Web3

from agentpay.chain import ARTIFACTS, Chain, free_port, local_anvil

pytestmark = [
    pytest.mark.skipif(shutil.which("anvil") is None, reason="anvil is not on PATH (install Foundry 1.9.0)"),
    pytest.mark.skipif(not ARTIFACTS.exists(), reason="run forge build in contracts/ first"),
]

PAYMENT = 1_000_000
PAID, REFUNDED = 5, 6
RESULT = Web3.keccak(text="result")


@pytest.fixture
def setup():
    with local_anvil(free_port()) as url:
        chain = Chain(url)
        acct = chain.account
        token, _ = chain.deploy("MockUSD")
        escrows = {
            "A": chain.deploy("RequesterApproveEscrow", token.address, 5, 5, 5)[0],
            "C": chain.deploy("VerifierAttestedEscrow", token.address, 5, 5, 5, acct["verifier"], 10_000)[0],
            "B": chain.deploy("OptimisticStakeEscrow", token.address, 5, 5, 5, 5, acct["arbiter"], 1_000)[0],
        }
        for role in ("requester", "worker", "challenger"):
            chain.send(token.functions.mint(acct[role], 10 * PAYMENT), role)
            for escrow in escrows.values():
                chain.send(token.functions.approve(escrow.address, 10 * PAYMENT), role)
        yield chain, token, escrows


def run_steps(chain, steps):
    """Send (role, call) pairs; an int instead of a pair mines that many blocks."""
    for step in steps:
        if isinstance(step, int):
            chain.mine(step)
            continue
        role, call = step
        gas, block, status = chain.send(call, role)
        assert status == 1
        assert gas > 21_000 and block > 0


def check_settled(chain, token, escrow, state):
    assert chain.task(escrow, 1)[1] == state
    assert token.functions.balanceOf(escrow.address).call() == 0


def start(chain, escrow):
    """createTask, acceptTask, submitResult for task 1."""
    f = escrow.functions
    return [
        ("requester", f.createTask(chain.account["worker"], PAYMENT)),
        ("worker", f.acceptTask(1)),
        ("worker", f.submitResult(1, RESULT)),
    ]


def test_a_approve(setup):
    chain, token, escrows = setup
    escrow = escrows["A"]
    run_steps(chain, start(chain, escrow) + [("requester", escrow.functions.approve(1))])
    check_settled(chain, token, escrow, PAID)


def test_a_reject(setup):
    chain, token, escrows = setup
    escrow = escrows["A"]
    run_steps(chain, start(chain, escrow) + [("requester", escrow.functions.reject(1))])
    check_settled(chain, token, escrow, REFUNDED)


def test_c_attest_pass(setup):
    chain, token, escrows = setup
    escrow = escrows["C"]
    run_steps(chain, start(chain, escrow) + [("verifier", escrow.functions.attest(1, True))])
    check_settled(chain, token, escrow, PAID)
    assert token.functions.balanceOf(chain.account["verifier"]).call() == 10_000  # the fee


def test_b_finalize_after_window(setup):
    chain, token, escrows = setup
    escrow = escrows["B"]
    run_steps(chain, start(chain, escrow) + [6, ("worker", escrow.functions.finalize(1))])
    check_settled(chain, token, escrow, PAID)


def test_b_challenge_upheld(setup):
    chain, token, escrows = setup
    escrow = escrows["B"]
    f = escrow.functions
    run_steps(chain, start(chain, escrow) + [("challenger", f.challenge(1)), ("arbiter", f.resolve(1, False))])
    check_settled(chain, token, escrow, REFUNDED)


def test_reclaim_after_timeout(setup):
    """The worker accepts and never submits; the requester reclaims once the window passed."""
    chain, token, escrows = setup
    escrow = escrows["A"]
    f = escrow.functions
    run_steps(chain, [("requester", f.createTask(chain.account["worker"], PAYMENT)), ("worker", f.acceptTask(1))])
    # Too early: reclaim reverts while the submit window is open, and the revert is
    # mined and reported, not raised.
    _, _, status = chain.send(f.reclaim(1), "requester")
    assert status == 0
    deadline = chain.task(escrow, 1)[5]
    chain.mine(deadline - chain.block())  # the next transaction lands in block deadline + 1
    run_steps(chain, [("requester", f.reclaim(1))])
    check_settled(chain, token, escrow, REFUNDED)


def test_mine_moves_the_clock(setup):
    chain, _, _ = setup
    before = chain.block()
    chain.mine(7)
    assert chain.block() == before + 7
