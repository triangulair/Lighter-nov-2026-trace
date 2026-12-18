# Lighter Perps Incident (November 16, 2026): On-Chain Reconciliation

*Reference cutoff: Ethereum block `#26584399` (`2026-12-08 UTC`) · THORChain / MAYAChain Midgard outbound links verified `2026-12-18 UTC` · Author: `tokenoverflow` (`jeremy@tokenoverflow.xyz`)*

## Executive Forensic Summary

On November 16, 2026 at `10:11:47 UTC`, `10,393,056.789298 USDC` exited Lighter's Ethereum settlement contract (`ZkLighter Proxy`, `0x3B4D794a66304F130a4Db8F2551B0070dfCf5ca7`) to EOA `0xb3fffca23d4444eE73349825ACD84f7b5020e387`. Within 35 minutes, `10,383,182.629682 USDC` were converted to **`5,764.470028 ETH`** across six CoW Protocol batch settlements, then dispersed across 18 secondary EOAs and routed off Ethereum L1 via LI.FI (`LayerSwap`), THORChain, MAYAChain, and OFAC-sanctioned Tornado Cash.

- **Cluster inclusion rule (19 EOAs)**: deterministic one-hop funding from `0xb3fff...e387` (`160 ETH`, `120 ETH`, `50.01 ETH`, or `10 ETH` splits) plus same-actor operational behavior (coordinated `LayerSwap` bridging, return sweeps to `0xb3fff...e387`, or direct Asgard/Tornado routing). Shared third-party infrastructure (`0xAe06669...` gas dispenser with `13,296` txs; `0x50Bf93...` hot wallet with `106,412` txs) is explicitly excluded.
- **Seizable / dormant exposure at cutoff**: **`6,700.3964 XMR1` + `1,839.22 USDC`** (~`3.46M USDC` cost basis, `0` sales, `0` withdrawals) remain parked across 12 Hyperliquid spot accounts, and **`60.124047 ETH`** remain on Ethereum L1 (`50.009969 ETH` on wallet `#17` and `9.996752 ETH` on `#18`).
- **OFAC sanctions exposure**: **`10.000000 ETH`** deposited from wallet `#15` (`0x1CDe1A...`) into **Tornado.Cash: Router** (`0xd90e2f925DA726b50C4Ed8D0Fb90Ad053324F31b`, OFAC SDN-designated mixer).
- **Primary subpoena / VASP attribution pivots**: (1) origin of the `10,525.840384 USDC` pre-exploit funding from `0xFD03AbCAdaF3F930fA4E37Eb2f6ea3A44a41b7F0`; (2) VASP attribution behind third-party hot wallet `0x50Bf934781F63028C5C8ef49C4aFFe19a86D99b6` (`106,412` txs) that refunded `50 ETH` to wallet `#17` via `0x1132cd0821E1A27b9B84DBef585b8F2C05CCf62e` after 8h09; (3) `LayerSwap` / LI.FI order metadata for the 12 Arbitrum bridge lots (`1,920 ETH`); and (4) Hyperliquid spot account logs for the 12 `XMR1` buyer addresses.

```mermaid
flowchart LR
    L["ZkLighter Proxy<br/>10,393,056.79 USDC"] --> P["0xb3fff...e387<br/>+325.84 USDC commingled"]
    P -->|"6 CoW Swaps (1,801.24 avg)"| E["5,764.47 ETH<br/>(+0.014 ETH gas dispenser)"]
    E -->|"12x 160 ETH via LI.FI"| HL["Arbitrum -> Hyperliquid<br/>3,463,084 USDC -> 6,700.40 XMR1 HELD"]
    E -->|"3,655.88 ETH net (Midgard linked)"| TC["THORChain (20 Router + 6 Asgard)<br/>8,144.76 BNB · 9,952.19 SOL · 13.86 BTC · 249.5k TRX"]
    E -->|"118.40 ETH net (Midgard linked)"| MC["MAYAChain<br/>3.31 BTC -> bc1qvh9z..."]
    E -->|"10.00 ETH"| TORN["Tornado.Cash: Router<br/>(OFAC SDN sanctioned)"]
    E -->|"60.12 ETH"| HELD["19 Attacker EOAs<br/>(50.01 + 10.00 ETH held on L1)"]
```

## Sources and Uses Reconciliation

### USDC Ledger (`0xb3fff...e387`, exact reconciliation)

| Side | Component | Amount (USDC) |
|---|---|---:|
| **Inflow** | Pre-exploit funding from `0xFD03Ab...` (`08:45:47Z`) | `10,525.840384` |
| **Inflow** | `ZkLighter Proxy` withdrawal (`10:11:47Z`, block `26426910`) | `10,393,056.789298` |
| **Total In** | | **`10,403,582.629682`** |
| **Outflow** | Pre-exploit deposit via `RelayRouterV3` (`09:35:11Z`) | `10,200.000000` |
| **Outflow** | Six CoW Protocol settlements (`10:13:23Z` to `10:46:23Z`) | `10,383,182.629682` |
| **Outflow** | Deposit back into `ZkLighter Proxy` (`10:21:35Z`) | `10,200.000000` |
| **Total Out** | **Residual: `0.000000 USDC`** | **`10,403,582.629682`** |

### ETH Ledger (19-EOA Cluster, net of Midgard-verified internal refunds)

| Side | Component | Amount (ETH) | Linked Downstream Outbound |
|---|---|---:|---|
| **Inflow** | Six CoW Protocol swaps (`1,801.24 USDC/ETH` avg.) | `5,764.470028` | Includes `1,109.432165 WETH` unwrapped via `WETH9` |
| **Inflow** | Third-party gas dispenser (`0xAe06...`, `14 x 0.001`) | `0.014000` | Shared service (`13,296` txs), excluded from cluster |
| **Total In** | | **`5,764.484028`** | |
| **Exit** | LI.FI (`LayerSwap`) to Arbitrum (`12 x 160 ETH`) | `1,920.000000` | `3,463,084.19 USDC` -> `6,700.3964 XMR1` + `1,839.22 USDC` held |
| **Exit** | THORChain Router (`3,139.287000` gross - `121.945349` refunds) | `3,017.341651` | `8,144.7600 BNB` (18 BSC), `3,588.8282 SOL` (1 SOL), `4.5137 BTC` (1 BTC) |
| **Exit** | THORChain Asgard direct (`994.901221` gross - `356.359474` refunds) | `638.541746` | `6,363.3621 SOL` (2 SOL), `9.3490 BTC` (3 BTC), `249,522.79 TRX` (1 TRON) |
| **Exit** | MAYAChain Router (`299.000000` gross - `180.598944` refund) | `118.401056` | `3.30595037 BTC` to `bc1qvh9z...` (+`0.44225743 BTC` from Asgard = `3.74820780 BTC`) |
| **Exit** | `Tornado.Cash: Router` (OFAC SDN sanctioned) | `10.000000` | Deterministic linkage broken via zk-SNARKs |
| **Held** | 19 attacker EOAs (block `#26584399`, `2026-12-08`) | `60.124047` | `50.009969 ETH` (`#17`), `9.996752 ETH` (`#18`), dust on 17 EOAs |
| **Total Out + Held** | **Residual: `0.075527 ETH` (`0.0013%`, L1 gas + dust)** | **`5,764.408501`** | `0.000000 WETH` and `0.00 USDC` across cluster |

## Scope and Evidence Boundary

| Area | Verification Source | Key Verified Facts |
|---|---|---|
| Pre-exploit funding & L1 withdrawal | Ethereum RPC (`verify_flows.py`) | `0xb3fff...e387` received `10,525.840384 USDC` from `0xFD03Ab...`, routed `10,200 USDC` to `ZkLighter Proxy` via `RelayApprovalProxyV3` / `RelayRouterV3`, leaving `325.840384 USDC` commingled. At `10:11:47Z`, `10,393,056.789298 USDC` exited in `0x5b6f27ded0e9a66ef6fa107083e28db9914e46d7635cc5112d760b9cb2f958c9`. |
| USDC to ETH conversion | Ethereum RPC (`verify_flows.py`) | Six `GPv2Settlement` (`0x9008D19f58AAbD9eD0D60971565AA8510560ab41`) batches converted `10,383,182.629682 USDC` into `5,764.470028229757177227 ETH` (`Trade` log `sellToken`/`buyToken` verified). |
| Guardian Mode & Security Council | Ethereum RPC | `emergencyPauseSystem` (`tier=1`, 24h) fired at `11:52:47Z` (`0x5af1811e...`), `pauseSystem` (`tier=0`, 8h) at `13:34:59Z` (`0x8992ce1f...`). At `17:50:59Z`, Security Council `SafeProxy` (`0x97A90Ec9...`) finalized upgrade `versionId=81` and lifted both pauses (`0x68d0fc62...`). |
| LI.FI -> Arbitrum -> Hyperliquid | Ethereum RPC, Arbitrum RPC, Hyperliquid API | Twelve `160 ETH` lots bridged via `LiFiDiamond` (`startBridgeTokensViaLayerSwap`) to Arbitrum (`42161`), then deposited `3,463,084.19 USDC` into `Hyperliquid Bridge2` (`0x2Df1c51E...`) to buy `6,705.09 XMR1` on **Hyperliquid spot market ID `@260`** (`XMR1/USDC`, VWAP `~516.21 USDC/XMR1`). At cutoff, **`6,700.3964 XMR1` and `1,839.22 USDC`** remain untouched (`0` sales, `0` withdrawals; the `4.6936 XMR1` delta equals the exact `0.07%` Hyperliquid spot taker fee). |
| THORChain & MAYAChain exits | Ethereum RPC + THORChain/MAYAChain Midgard API | All 27 cross-chain exits (20 `THORChain_Router`, 6 direct Asgard vaults, 1 `MAYAChain_Router`) are linked to their outbound tx hashes and credited amounts in `data/crosschain_exits.csv`: `8,144.7600 BNB` (18 BSC), `9,952.1902 SOL` (3 Solana), `17.1687 BTC` (4 Bitcoin), and `249,522.7927 TRX` (1 TRON). Notice that Asgard tx `0x44a744...` (`0.44225743 BTC`) and MAYAChain tx `0x0cb252...` (`3.30595037 BTC`) converge on the same Bitcoin address `bc1qvh9zxaxtvn6yu3h9c79v59ga4wrrstq8y38r79` (`3.74820780 BTC` total). |
| Tornado Cash & L1 cluster balances | Ethereum RPC (block `#26584399`) | `10 ETH` sent to OFAC-sanctioned `Tornado.Cash: Router` (`0xd90e2f92...`). `60.124047 ETH` remain across 19 EOAs (`50.009969 ETH` on `#17` after an 8h09 round-trip via `0x1132cd...` and hot wallet `0x50Bf93...`; `9.996752 ETH` on `#18`). |
| L2 root cause & `~5M USDC` recovery | `[UNVERIFIED ON-CHAIN]` | Lighter's post-mortem states that unofficial signing code reused cryptographic nonces, exposing API keys used to drain funds through a zero-fee public pool. Roughly `5M USDC` out of `~15.5M USDC` reported were frozen and returned on L2 during Guardian Mode; no second L1 withdrawal settled to `0xb3fff...e387`. |

## Repository Layout

```text
.
├── data/
│   ├── flows.csv               # 87 verified Ethereum L1 transactions (hops 0 to 4)
│   ├── internal_refunds.csv    # 13 internal THORChain / MAYAChain refunds (658.903767 ETH)
│   ├── addresses.csv           # 45 labeled EIP-55 addresses (single source + Breadcrumbs)
│   ├── poisoning_samples.csv   # 9 address-poisoning samples (spoofed ERC-20 and 0-ETH)
│   └── crosschain_exits.csv    # 12 Arbitrum/Hyperliquid deposits + 27 Midgard-linked outbound exits (BSC, BTC, SOL, TRON)
├── sql/                        # DuneSQL (Trino) queries
│   ├── 01_withdrawal_and_cow_swaps.sql
│   ├── 02_eth_splits_and_bridge_exits.sql
│   └── 03_cluster_live_balances.sql
├── verify_flows.py             # Python 3 stdlib verifier (zero dependencies), read-only RPC
└── LICENSE
```

## Reproducible Verification

Run the read-only verifier with Python 3 (zero third-party packages required):

```bash
python3 verify_flows.py
```

By default, the script queries `https://ethereum-rpc.publicnode.com` (override with `ETH_RPC_URL`), re-verifies all 87 immutable Ethereum L1 transactions (`87 distinct tx hashes`, including CoW Swap `sellToken`/`buyToken` logs and LI.FI / THORChain / MAYAChain calldata asset codes and destinations), and fetches a **live head snapshot** of the 19 attacker EOAs.

- **Historical block `#26584399` (`2026-12-08`)**: free public RPCs prune historical state; pass an **archive-capable RPC** to reproduce and assert the exact cutoff balances:

```bash
ETH_RPC_URL=<archive_rpc_url> python3 verify_flows.py --block 26584399
```

- **Internal router refunds (`data/internal_refunds.csv`, `658.903767 ETH`)**: internal EVM calls require trace-level RPC (`debug_traceTransaction` / `trace_block`), disabled on free public nodes; those 13 internal refunds are verified via **DuneSQL** (`sql/02_eth_splits_and_bridge_exits.sql`) and cross-checked against Midgard refund actions.

Reference output at block `#26584399`:

```text
Verified transactions: 87/87 OK (87 distinct tx hashes, 0 failed) | CoW ETH/WETH (Trade logs): 5764.470028 ETH
Attacker cluster total: 60.124047 ETH | 0.000000 WETH | 0.00 USDC
```

## Filtering Address Poisoning (SQL/CSV Preprocessing + Breadcrumbs)

The cluster attracted `60` inbound zero-value or dust ETH transfers on `0xb3fff...e387`, `21` on `0x859ab...a55`, and `123` spoofed ERC-20 logs mimicking ETH (`ETH`, Unicode homoglyphs, and `NIZA`). Three cumulative rules keep graphs clean:

1. **Breadcrumbs asset whitelist**: keep only native ETH, canonical USDC (`0xA0b86991c6218b36c1d19D4a2e9Eb0cE3606eB48`), and WETH9 (`0xC02aaA39b223FE8D0A0e5C4F27eAD9083C756Cc2`).
2. **Breadcrumbs dust filter**: hide inbound native transfers `<= 0.0005 ETH` to drop zero-value lookalikes while preserving the `0.001 ETH` gas top-ups from `0xAe06669...`.
3. **SQL/CSV initiator check (`tx.from` vs `Transfer.from`)**: require outbound ERC-20 transfers to be initiated (`tx.from`) by the wallet itself or a `CoW GPv2Settlement` (`0x9008D19f...`) solver batch, filtering out spoofed zero-value `transferFrom` poisoning calls where `Transfer.from` impersonates the victim.

## Remaining Blind Spots

- Lighter's internal L2 state (zero-fee public pool mechanics, reused-nonce API signatures, and the exact `~5M USDC` recovered) remains `[UNVERIFIED ON-CHAIN]` from Ethereum L1.
- The `10 ETH` deposit into OFAC-sanctioned `Tornado.Cash: Router` breaks deterministic on-chain linkage via zk-SNARKs.
- Downstream hops beyond the first credited addresses on BSC (`8,144.76 BNB`), Solana (`9,952.19 SOL`), Bitcoin (`17.17 BTC`), and TRON (`249,522.79 TRX`) are out of scope of this L1/bridge reconciliation snapshot.
- The `ZkLighter` implementation deployed in upgrade `versionId=81` (`0x9b4A5f3cf3bc80494fB02Dd2EB5F20F86b27eC4f`) is unverified on both Blockscout and Sourcify.

## License

MIT ([LICENSE](LICENSE)).
