#!/usr/bin/env python3
"""Read-only Ethereum RPC verifier for data/flows.csv, calldata, timestamps, and balances."""

import argparse
import csv
import datetime
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
from decimal import Decimal

RPC_URL = os.environ.get("ETH_RPC_URL", "https://ethereum-rpc.publicnode.com")
BASE_DIR = os.path.dirname(__file__)
USDC = "0xa0b86991c6218b36c1d19d4a2e9eb0ce3606eb48"
WETH = "0xc02aaa39b223fe8d0a0e5c4f27ead9083c756cc2"
ETH_SENTINEL = "0xeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeee"
COW_BUY_ETH = {WETH, ETH_SENTINEL}
COW_SETTLEMENT = "0x9008d19f58aabd9ed0d60971565aa8510560ab41"
REF_BLOCK = 26584399
REF_TOTALS = (Decimal("60.124047"), Decimal("0.000000"), Decimal("0.00"))
THOR_MAYA = {"0xd37bbe5744d730a1d98d8dc97c42f0ca46ad7146", "0xe3985e6b61b814f7cdb188766562ba71b446b46d"}
THOR_ASSET_ALIASES = {"BSC.BNB": {"BSC.BNB", "s"}, "BTC.BTC": {"BTC.BTC", "b"}, "SOL.SOL": {"SOL.SOL", "o"}}
LIFI_LAYERSWAP_SIG = "0xee9e98e0"
DEPOSIT_WITH_EXPIRY_SIG = "0x44bc937b"
ARBITRUM_CHAIN_ID = 42161
RETRYABLE_HTTP = {408, 429, 500, 502, 503, 504}
RETRYABLE_RPC_CODES = {-32005, -32016, -32029, 429}
TRANSFER_SIG = "0xddf252ad1be2c89b69c2b068fc378daa952ba7f163c4a11628f55a4df523b3ef"
WITHDRAWAL_SIG = "0x7fcf532c15f0a6db0bd6d0e038bea71d30d808c7d98cb3bf7268a95bf5081b65"
TRADE_SIG = "0xa07a543ab8a018198e99ca0184c93fe9050a79400a0a723441f84de1d972cc17"


def _is_retryable_rpc_error(err: object) -> bool:
    if not isinstance(err, dict):
        return False
    msg = str(err.get("message", "")).lower()
    return err.get("code") in RETRYABLE_RPC_CODES or "limit" in msg or "busy" in msg


def rpc_batch(calls: list[dict], chunk: int = 25) -> dict:
    """Send batched JSON-RPC requests and retry transient HTTP/rate-limit or null responses."""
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
                headers={"Content-Type": "application/json", "User-Agent": "verify_flows/2.1"},
            )
            try:
                with urllib.request.urlopen(req, timeout=30) as resp:
                    by_id = {item["id"]: item for item in json.loads(resp.read())}
            except urllib.error.HTTPError as exc:
                if exc.code in RETRYABLE_HTTP and attempt < 3:
                    retry.extend(batch)
                    continue
                raise
            except (urllib.error.URLError, TimeoutError):
                if attempt < 3:
                    retry.extend(batch)
                    continue
                raise
            for call in batch:
                item = by_id.get(call["id"], {})
                if "error" in item:
                    if _is_retryable_rpc_error(item["error"]) and attempt < 3:
                        retry.append(call)
                        continue
                    raise RuntimeError(f"RPC error {call['id']}: {item['error']}")
                if item.get("result") is None:
                    retry.append(call)
                else:
                    results[call["id"]] = item["result"]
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
            if lg["address"].lower() == COW_SETTLEMENT and len(lg.get("topics", [])) >= 2 and lg["topics"][0].lower() == TRADE_SIG and "0x" + lg["topics"][1][-40:].lower() == frm:
                d = bytes.fromhex(lg["data"][2:])
                if len(d) < 128:
                    continue
                sell_tok = "0x" + d[12:32].hex()
                buy_tok = "0x" + d[44:64].hex()
                if sell_tok == USDC and buy_tok in COW_BUY_ETH and int.from_bytes(d[64:96], "big") == exp:
                    return True, Decimal(int.from_bytes(d[96:128], "big")) / Decimal(10**18)
        return False, Decimal(0)
    if row["asset"] == "WETH":
        exp = int(Decimal(row["amount"]) * Decimal(10**18))
        return any(
            lg["address"].lower() == WETH and len(lg.get("topics", [])) >= 2
            and lg["topics"][0].lower() == WITHDRAWAL_SIG
            and "0x" + lg["topics"][1][-40:].lower() == frm and int(lg["data"], 16) == exp for lg in logs
        ), Decimal(0)
    return False, Decimal(0)


def check_calldata(row: dict, inp: str) -> bool:
    """Decode ABI fields for LI.FI BridgeData (receiver/chainId) or THORChain/MAYAChain depositWithExpiry memo."""
    if len(inp) < 10 or not inp.startswith("0x"):
        return row["hop"] != "4_exit_lifi" and row["to_addr"].lower() not in THOR_MAYA
    body = bytes.fromhex(inp[10:])
    if row["hop"] == "4_exit_lifi":
        if not inp.startswith(LIFI_LAYERSWAP_SIG) or len(body) < 32:
            return False
        off = int.from_bytes(body[0:32], "big")
        if off + 256 > len(body):
            return False
        receiver = "0x" + body[off + 160 : off + 192][-20:].hex()
        dst_chain = int.from_bytes(body[off + 224 : off + 256], "big")
        return receiver == row["from_addr"].lower() and dst_chain == ARBITRUM_CHAIN_ID
    if row["to_addr"].lower() in THOR_MAYA:
        if not inp.startswith(DEPOSIT_WITH_EXPIRY_SIG) or len(body) < 160:
            return False
        memo_off = int.from_bytes(body[96:128], "big")
        if memo_off + 32 > len(body):
            return False
        memo_len = int.from_bytes(body[memo_off : memo_off + 32], "big")
        if memo_off + 32 + memo_len > len(body):
            return False
        memo = body[memo_off + 32 : memo_off + 32 + memo_len].decode("utf-8", errors="replace")
        m = re.search(r"->\s+(\S+)\s+([A-Za-z0-9]+)\)", row["protocol_or_role"])
        parts = memo.split(":")
        allowed_assets = THOR_ASSET_ALIASES.get(m.group(1), {m.group(1)}) if m else set()
        return bool(m) and len(parts) >= 3 and parts[1] in allowed_assets and parts[2] == m.group(2)
    return True


def verify_transactions(rows: list[dict]) -> int:
    """Re-verify receipt status, block timestamp, value, ERC-20/Trade logs, and calldata."""
    if not rows:
        print("[FAIL] Empty transaction set")
        return 1
    calls = [{"jsonrpc": "2.0", "id": f"rec:{i}", "method": "eth_getTransactionReceipt", "params": [r["tx_hash"]]} for i, r in enumerate(rows)]
    calls += [{"jsonrpc": "2.0", "id": f"tx:{i}", "method": "eth_getTransactionByHash", "params": [r["tx_hash"]]} for i, r in enumerate(rows) if r["asset"] == "ETH"]
    res = rpc_batch(calls)
    blk_hexes = sorted({res[f"rec:{i}"]["blockNumber"] for i in range(len(rows)) if res.get(f"rec:{i}")})
    blks = rpc_batch([{"jsonrpc": "2.0", "id": b, "method": "eth_getBlockByNumber", "params": [b, False]} for b in blk_hexes])
    ok = fail = 0
    cow_eth = Decimal(0)
    distinct_txs = len({r["tx_hash"].lower() for r in rows})
    for i, r in enumerate(rows):
        rec = res.get(f"rec:{i}")
        if not rec or rec.get("status") != "0x1":
            print(f"[FAIL] {r['tx_hash']} status={rec.get('status') if rec else None}")
            fail += 1
            continue
        blk = blks.get(rec["blockNumber"])
        if not blk or "timestamp" not in blk:
            print(f"[FAIL] {r['tx_hash']} missing block header {rec['blockNumber']}")
            fail += 1
            continue
        ts_blk = datetime.datetime.fromtimestamp(int(blk["timestamp"], 16), datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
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
    print(f"Verified transactions: {ok}/{len(rows)} OK ({distinct_txs} distinct tx hashes, {fail} failed) | CoW ETH/WETH (Trade logs): {cow_eth:.6f} ETH")
    return fail


def check_cluster_balances(target_block: int | None = None) -> int:
    """Query pinned-block ETH, WETH, and USDC balances for attacker EOAs from addresses.csv."""
    addrs = [r["address"] for r in load_csv("data/addresses.csv") if r["chain"] == "ethereum" and r["role"].startswith("attacker_")]
    if not addrs:
        print("[FAIL] Empty attacker cluster")
        return 1
    if target_block is not None:
        blk_hex = hex(target_block)
    else:
        blk_hex = rpc_batch([{"jsonrpc": "2.0", "id": "bn", "method": "eth_blockNumber", "params": []}]).get("bn")
        if not blk_hex:
            print("[FAIL] Unable to fetch latest block number from RPC")
            return 1
    calls = []
    for i, a in enumerate(addrs):
        pad = "0x70a08231" + "0" * 24 + a[2:].lower()
        calls.append({"jsonrpc": "2.0", "id": f"e:{i}", "method": "eth_getBalance", "params": [a, blk_hex]})
        calls.append({"jsonrpc": "2.0", "id": f"u:{i}", "method": "eth_call", "params": [{"to": USDC, "data": pad}, blk_hex]})
        calls.append({"jsonrpc": "2.0", "id": f"w:{i}", "method": "eth_call", "params": [{"to": WETH, "data": pad}, blk_hex]})
    try:
        res = rpc_batch(calls)
    except (urllib.error.HTTPError, RuntimeError) as exc:
        if target_block is not None:
            print(f"[FAIL] RPC endpoint rejected historical archive query at block #{target_block} ({exc}). Set ETH_RPC_URL to an archive node, or omit --block for a live head snapshot.")
            return 1
        raise
    mode_note = "historical archive snapshot" if target_block is not None else "live head snapshot; pass --block 26584399 with an archive ETH_RPC_URL for the historical reference"
    print(f"\nAttacker cluster balances ({len(addrs)} EOAs) at Ethereum block #{int(blk_hex, 16)} ({mode_note}):")
    te = tu = tw = Decimal(0)
    fails = 0
    for i, a in enumerate(addrs):
        raw_e, raw_u, raw_w = res.get(f"e:{i}"), res.get(f"u:{i}"), res.get(f"w:{i}")
        if raw_e is None or raw_u is None or raw_w is None:
            print(f"  [FAIL] {a} | missing RPC balance response after retries")
            fails += 1
            continue
        e, u, w = Decimal(int(raw_e, 16)) / Decimal(10**18), Decimal(int(raw_u, 16)) / Decimal(10**6), Decimal(int(raw_w, 16)) / Decimal(10**18)
        te, tu, tw = te + e, tu + u, tw + w
        state = "ACTIVE_>=0.1ETH_OR_100USDC" if (e + w >= Decimal("0.1") or u >= Decimal("100")) else ("DUST_GAS" if e + w + u > 0 else "EMPTY")
        print(f"  {a} | {e:10.6f} ETH | {w:8.4f} WETH | {u:8.2f} USDC | {state}")
    if fails > 0:
        print(f"Attacker cluster partial subtotal ({len(addrs) - fails}/{len(addrs)} EOAs): {te:.6f} ETH | {tw:.6f} WETH | {tu:.2f} USDC")
    else:
        print(f"Attacker cluster total: {te:.6f} ETH | {tw:.6f} WETH | {tu:.2f} USDC")
        if target_block == REF_BLOCK:
            got = (te.quantize(Decimal("0.000001")), tw.quantize(Decimal("0.000001")), tu.quantize(Decimal("0.01")))
            if got != REF_TOTALS:
                print(f"[FAIL] Historical block #{REF_BLOCK} total mismatch: got {got}, expected {REF_TOTALS}")
                fails += 1
    return fails


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Verify Lighter Ethereum L1 flows and 19-EOA cluster balances.")
    ap.add_argument("--block", type=int, default=None, help="Historical block number for archive-node balance verification (e.g. 26584399)")
    args = ap.parse_args()
    flows = [r for r in load_csv("data/flows.csv") if r["chain"].lower() == "ethereum"]
    fails = verify_transactions(flows) + check_cluster_balances(target_block=args.block)
    sys.exit(1 if fails else 0)
