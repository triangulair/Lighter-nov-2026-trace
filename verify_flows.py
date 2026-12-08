#!/usr/bin/env python3
"""Read-only Ethereum RPC verifier for data/flows.csv, calldata, timestamps, and balances."""

import csv, datetime, json, os, re, sys, time, urllib.request
from decimal import Decimal

RPC_URL = os.environ.get("ETH_RPC_URL", "https://ethereum-rpc.publicnode.com")
BASE_DIR = os.path.dirname(__file__)
USDC = "0xa0b86991c6218b36c1d19d4a2e9eb0ce3606eb48"
WETH = "0xc02aaa39b223fe8d0a0e5c4f27ead9083c756cc2"
COW_SETTLEMENT = "0x9008d19f58aabd9ed0d60971565aa8510560ab41"
THOR_MAYA = {"0xd37bbe5744d730a1d98d8dc97c42f0ca46ad7146", "0xe3985e6b61b814f7cdb188766562ba71b446b46d"}
TRANSFER_SIG = "0xddf252ad1be2c89b69c2b068fc378daa952ba7f163c4a11628f55a4df523b3ef"
WITHDRAWAL_SIG = "0x7fcf532c15f0a6db0bd6d0e038bea71d30d808c7d98cb3bf7268a95bf5081b65"
TRADE_SIG = "0xa07a543ab8a018198e99ca0184c93fe9050a79400a0a723441f84de1d972cc17"


def rpc_batch(calls: list[dict], chunk: int = 25) -> dict:
    """Send batched JSON-RPC requests and retry any call where a public node returns null."""
    results, pending = {}, list(calls)
    for attempt in range(4):
        if not pending:
            break
        if attempt:
            time.sleep(0.5 * attempt)
        retry = []
        for i in range(0, len(pending), chunk):
            batch = pending[i : i + chunk]
            req = urllib.request.Request(
                RPC_URL, data=json.dumps(batch).encode(),
                headers={"Content-Type": "application/json", "User-Agent": "verify_flows/2.0"},
            )
            with urllib.request.urlopen(req, timeout=30) as resp:
                by_id = {item["id"]: item for item in json.loads(resp.read())}
            for call in batch:
                item = by_id.get(call["id"], {})
                if "error" in item:
                    raise RuntimeError(f"RPC error {call['id']}: {item['error']}")
                (retry.append(call) if item.get("result") is None else results.__setitem__(call["id"], item["result"]))
        pending = retry
    return results


def load_csv(rel_path: str) -> list[dict]:
    """Load a UTF-8 CSV file relative to the repository root."""
    with open(os.path.join(BASE_DIR, rel_path), newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def check_logs(row: dict, logs: list[dict]) -> tuple[bool, Decimal]:
    """Verify USDC Transfer (+ CoW Trade output on swaps) or WETH9 Withdrawal logs."""
    frm, to = row["from_addr"].lower(), row["to_addr"].lower()
    if row["asset"] == "USDC":
        exp = int(Decimal(row["amount"]) * Decimal(10**6))
        transfer_ok = any(
            lg["address"].lower() == USDC and len(lg.get("topics", [])) >= 3
            and lg["topics"][0].lower() == TRANSFER_SIG
            and "0x" + lg["topics"][1][-40:].lower() == frm
            and "0x" + lg["topics"][2][-40:].lower() == to
            and int(lg["data"], 16) == exp for lg in logs
        )
        if not transfer_ok or row["hop"] != "2_cow_swap":
            return transfer_ok, Decimal(0)
        for lg in logs:
            if lg["address"].lower() == COW_SETTLEMENT and lg["topics"][0].lower() == TRADE_SIG and "0x" + lg["topics"][1][-40:].lower() == frm:
                d = bytes.fromhex(lg["data"][2:])
                if int.from_bytes(d[64:96], "big") == exp:
                    return True, Decimal(int.from_bytes(d[96:128], "big")) / Decimal(10**18)
        return False, Decimal(0)
    exp = int(Decimal(row["amount"]) * Decimal(10**18))
    return any(
        lg["address"].lower() == WETH and len(lg.get("topics", [])) >= 2
        and lg["topics"][0].lower() == WITHDRAWAL_SIG
        and "0x" + lg["topics"][1][-40:].lower() == frm and int(lg["data"], 16) == exp for lg in logs
    ), Decimal(0)


def check_calldata(row: dict, inp: str) -> bool:
    """Verify LI.FI Arbitrum selector/chainId or THORChain/MAYAChain memo destination."""
    if row["hop"] == "4_exit_lifi":
        return inp.startswith("0xee9e98e0") and "0000a4b1" in inp.lower()
    if row["to_addr"].lower() in THOR_MAYA:
        m = re.search(r"->\s+\S+\s+([A-Za-z0-9]+)\)", row["protocol_or_role"])
        return bool(m) and m.group(1).encode() in bytes.fromhex(inp[2:])
    return True


def verify_transactions(rows: list[dict]) -> int:
    """Re-verify receipt status, block timestamp, value, ERC-20/Trade logs, and calldata."""
    calls = [{"jsonrpc": "2.0", "id": f"rec:{i}", "method": "eth_getTransactionReceipt", "params": [r["tx_hash"]]} for i, r in enumerate(rows)]
    calls += [{"jsonrpc": "2.0", "id": f"tx:{i}", "method": "eth_getTransactionByHash", "params": [r["tx_hash"]]} for i, r in enumerate(rows) if r["asset"] == "ETH"]
    res = rpc_batch(calls)
    blk_hexes = sorted({res[f"rec:{i}"]["blockNumber"] for i in range(len(rows)) if res.get(f"rec:{i}")})
    blks = rpc_batch([{"jsonrpc": "2.0", "id": b, "method": "eth_getBlockByNumber", "params": [b, False]} for b in blk_hexes])
    ok = fail = 0
    cow_eth = Decimal(0)
    for i, r in enumerate(rows):
        rec = res.get(f"rec:{i}")
        if not rec or rec.get("status") != "0x1":
            print(f"[FAIL] {r['tx_hash']} status={rec.get('status') if rec else None}")
            fail += 1
            continue
        ts_blk = datetime.datetime.fromtimestamp(int(blks[rec["blockNumber"]]["timestamp"], 16), datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        ts_ok = (ts_blk == r["timestamp_utc"])
        if r["asset"] == "ETH":
            tx = res.get(f"tx:{i}") or {}
            exp_wei = int(Decimal(r["amount"]) * Decimal(10**18))
            matched = ts_ok and tx.get("from", "").lower() == r["from_addr"].lower() and (tx.get("to") or "").lower() == r["to_addr"].lower() and int(tx.get("value", "0x0"), 16) == exp_wei and check_calldata(r, tx.get("input", "0x"))
        else:
            log_ok, bought = check_logs(r, rec.get("logs", []))
            cow_eth += bought
            matched = ts_ok and log_ok
        ok += int(matched)
        fail += int(not matched)
        if not matched:
            print(f"[FAIL] blk={int(rec['blockNumber'],16)} ts={ts_blk} {r['hop']} {r['tx_hash']}")
    print(f"Verified transactions: {ok}/{len(rows)} OK ({fail} failed) | CoW ETH/WETH (Trade logs): {cow_eth:.6f} ETH")
    return fail


def check_cluster_balances() -> None:
    """Query pinned-block ETH, WETH, and USDC balances for attacker EOAs from addresses.csv."""
    addrs = [r["address"] for r in load_csv("data/addresses.csv") if r["chain"] == "ethereum" and r["role"].startswith("attacker_")]
    blk_hex = rpc_batch([{"jsonrpc": "2.0", "id": "bn", "method": "eth_blockNumber", "params": []}])["bn"]
    calls = []
    for i, a in enumerate(addrs):
        pad = "0x70a08231" + "0" * 24 + a[2:].lower()
        calls.append({"jsonrpc": "2.0", "id": f"e:{i}", "method": "eth_getBalance", "params": [a, blk_hex]})
        calls.append({"jsonrpc": "2.0", "id": f"u:{i}", "method": "eth_call", "params": [{"to": USDC, "data": pad}, blk_hex]})
        calls.append({"jsonrpc": "2.0", "id": f"w:{i}", "method": "eth_call", "params": [{"to": WETH, "data": pad}, blk_hex]})
    res = rpc_batch(calls)
    print(f"\nAttacker cluster balances ({len(addrs)} EOAs) at Ethereum block #{int(blk_hex, 16)}:")
    te = tu = tw = Decimal(0)
    for i, a in enumerate(addrs):
        e, u, w = Decimal(int(res[f"e:{i}"], 16)) / Decimal(10**18), Decimal(int(res[f"u:{i}"], 16)) / Decimal(10**6), Decimal(int(res[f"w:{i}"], 16)) / Decimal(10**18)
        te, tu, tw = te + e, tu + u, tw + w
        state = "BALANCE_>=0.1_ETH" if (e + w >= Decimal("0.1") or u >= Decimal("100")) else ("DUST_GAS" if e + w + u > 0 else "EMPTY")
        print(f"  {a} | {e:10.6f} ETH | {w:8.4f} WETH | {u:8.2f} USDC | {state}")
    print(f"Attacker cluster total: {te:.6f} ETH | {tw:.6f} WETH | {tu:.2f} USDC")


if __name__ == "__main__":
    flows = [r for r in load_csv("data/flows.csv") if r["chain"].lower() == "ethereum"]
    fails = verify_transactions(flows)
    check_cluster_balances()
    sys.exit(1 if fails else 0)
