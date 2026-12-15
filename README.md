# Lighter Perps Incident (November 16, 2026): On-Chain Reconciliation

Reproducible on-chain trace of the `10,393,056.789298 USDC` outflow from Lighter's Ethereum settlement contract (`ZkLighter Proxy`) on November 16, 2026 at `10:11:47 UTC`. Every Ethereum transaction in `data/flows.csv` (receipt status `0x1`, block timestamp, USDC/WETH/ETH transfers, CoW Swap `Trade` events, and cross-chain destination calldata) along with pinned-block ETH, WETH, and USDC balances for the attacker cluster can be re-verified in read-only mode against a public RPC with zero external dependencies.

## Scope and Evidence Boundary

| Area | Verification Level | Verified Facts |
|---|---|---|
| Pre-exploit funding and L1 withdrawal | Proven on Ethereum RPC | Prior to the withdrawal, `0xb3fffca23d4444eE73349825ACD84f7b5020e387` received `10,525.840384 USDC` (`08:45:47Z`) and routed `10,200 USDC` into `ZkLighter Proxy` via `RelayApprovalProxyV3` (`0xCcC88a9d1B4ED6b0EABA998850414b24f1c315bE`) and `RelayRouterV3` (`0xb92fe925DC43a0ECdE6c8b1a2709c170Ec4fFf4f`) at `09:35:11Z`, leaving `325.840384 USDC`. At `10:11:47Z` (block `26426910`), `10,393,056.789298 USDC` exited `0x3B4D794a66304F130a4Db8F2551B0070dfCf5ca7` (`0x5b6f27ded0e9a66ef6fa107083e28db9914e46d7635cc5112d760b9cb2f958c9`). |
| USDC to ETH conversion | Proven on Ethereum RPC | Six CoW Protocol settlements (`GPv2Settlement`, `10:13:23Z` to `10:46:23Z`) converted `10,383,182.629682 USDC` into `5,764.470028229757177227 ETH` (weighted average `1,801.24 USDC/ETH`, including `1,109.432165 WETH` unwrapped via `WETH9`), followed by a `10,200 USDC` deposit back into `ZkLighter Proxy` at `10:21:35Z`. The USDC ledger reconciles exactly (`10,403,582.629682` in vs. `10,403,582.629682` out, zero residual). |
| Guardian Mode and Security Council | Proven on Ethereum RPC | `emergencyPauseSystem` (`tier=1`, 24h) fired at `11:52:47Z` (`0x5af1811ed8bd0f01a05430e8c0d189d06e0606b4b6a3a7fc6ee5efe4ea93008c`), followed by `pauseSystem` (`tier=0`, 8h) at `13:34:59Z` (`0x8992ce1f71e36e9a9ea75eaad3e2c58345619e025d506cb5335101a4f622925a`). At `17:50:59Z`, the Security Council `SafeProxy` (`0x97A90Ec950B6BCd9B190b566525B2Bb92A2C03a2`) finalized upgrade `versionId=81` and lifted both pauses (`0x68d0fc6274acbbacdac97074e05dd7cde056dcfb798a96fe93768d38b738b290`). |
| LI.FI to Arbitrum to Hyperliquid | Proven on Ethereum RPC, Arbitrum RPC, and Hyperliquid API | Twelve `160 ETH` lots (`1,920 ETH` total) bridged via `LiFiDiamond` (`startBridgeTokensViaLayerSwap`) to Arbitrum (`42161`), with `0.001 ETH` gas supplied per wallet by third-party gas dispenser `0xAe06669dfd3e932476F00ea49fCE82E5E63f83Bf` (`13,296` txs, excluded from attacker balances). On Arbitrum, all 12 wallets transferred `3,463,084.19 USDC` to `Hyperliquid Bridge2` (`0x2Df1c51E09aECF9cacB7bc98cB1742757f163dF7`) and bought `6,705.09 XMR1` (`@260`, `XMR1/USDC`). As of `2026-12-08`, **`6,700.3964 XMR1` and `1,839.22 USDC`** remain untouched across those 12 spot accounts (`0` sales, `0` withdrawals). |
| THORChain, MAYAChain, and Tornado Cash | Proven on Ethereum RPC + downstream chain activity | `10 ETH` entered `TornadoRouter` (`0xd90e2f925DA726b50C4Ed8D0Fb90Ad053324F31b`). `299 ETH` gross went to `MAYAChain_Router` (`180.598944 ETH` refunded internally, leaving `118.401056 ETH` net into `bc1qvh9zxaxtvn6yu3h9c79v59ga4wrrstq8y38r79`, where `3.74820780 BTC` were received and spent). `4,134.188221 ETH` gross moved into `THORChain_Router` (`3,139.287 ETH`, 18 `BSC.BNB` memos, 1 `BTC.BTC`, 1 `SOL.SOL`) and six direct transfers to Asgard vaults (`994.901221 ETH`). Thirteen internal router refunds (`658.903767 ETH`, including `0.612265 ETH` to wallet `#15`) are logged in `data/internal_refunds.csv`. |
| Ethereum cluster balances | Proven on Ethereum RPC (block `#26584399`) | `60.124047 ETH`, `0.000000 WETH`, and `0.00 USDC` across the 19 attacker EOAs, led by `50.009969 ETH` on `0x859ab9aaD3Cc471dBD4b01793D1D5Df4dD7a5a55` (following a `50 ETH` round-trip through external counterparty `0x1132cd0821E1A27b9B84DBef585b8F2C05CCf62e` and third-party hot wallet `0x50Bf934781F63028C5C8ef49C4aFFe19a86D99b6` with `106,412` txs) and `9.996752 ETH` on `0x79fbfcB5fdf6E08fF93B199b4a72b930E9f65555`. |
| L2 root cause and ~5M USDC recovery | `[UNVERIFIED ON-CHAIN]` | According to Lighter's post-mortem, unofficial signing code reused cryptographic nonces, exposing API keys used to drain funds through a zero-fee public pool. Roughly `5M USDC` out of `~15.5M USDC` reported were frozen and returned on L2 during Guardian Mode; no second L1 withdrawal settled to `0xb3fffca23d4444eE73349825ACD84f7b5020e387`. |

## Repository Layout

```text
.
├── data/
│   ├── flows.csv               # 87 verified Ethereum L1 transactions (hops 0 to 4)
│   ├── internal_refunds.csv    # 13 internal THORChain / MAYAChain refunds (658.903767 ETH)
│   ├── addresses.csv           # 45 labeled EIP-55 addresses (single source + Breadcrumbs)
│   ├── poisoning_samples.csv   # 9 address-poisoning samples (spoofed ERC-20 and 0-ETH)
│   └── crosschain_exits.csv    # 12 verified Arbitrum/Hyperliquid deposits + 21 active downstream addresses
├── sql/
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

By default, the script queries `https://ethereum-rpc.publicnode.com` (override with `ETH_RPC_URL`), re-verifies all 87 immutable Ethereum transaction receipts/logs/calldata (`87 distinct tx hashes`, including CoW Swap `sellToken`/`buyToken` checks), and fetches a single-block live head snapshot of the 19 attacker EOAs (free public RPC nodes prune historical state and reject archive calls with `HTTP 403`).

To reproduce and assert the historical reference snapshot at block `#26584399` (`2026-12-08`) against an archive-capable RPC node:

```bash
ETH_RPC_URL=<archive_rpc_url> python3 verify_flows.py --block 26584399
```

Reference output at block `#26584399`:

```text
Verified transactions: 87/87 OK (87 distinct tx hashes, 0 failed) | CoW ETH/WETH (Trade logs): 5764.470028 ETH
Attacker cluster total: 60.124047 ETH | 0.000000 WETH | 0.00 USDC
```

## Filtering Address Poisoning in Breadcrumbs

The cluster attracted `60` inbound zero-value or dust ETH transactions on `0xb3fffca23d4444eE73349825ACD84f7b5020e387`, `21` on `0x859ab9aaD3Cc471dBD4b01793D1D5Df4dD7a5a55`, and `123` spoofed ERC-20 logs mimicking ETH (`ETH`, Unicode homoglyphs, and `NIZA`). Three cumulative filters keep Breadcrumbs graphs clean:

1. Whitelist only native ETH, canonical USDC (`0xA0b86991c6218b36c1d19D4a2e9Eb0cE3606eB48`), and WETH9 (`0xC02aaA39b223FE8D0A0e5C4F27eAD9083C756Cc2`).
2. Hide inbound native transfers `<= 0.0005 ETH` to drop dust while preserving the `0.001 ETH` gas top-ups from `0xAe06669dfd3e932476F00ea49fCE82E5E63f83Bf`.
3. Require outbound ERC-20 transfers to originate from either the wallet itself or a `CoW GPv2Settlement` (`0x9008D19f58AAbD9eD0D60971565AA8510560ab41`) solver batch.

## Known Blind Spots

- Lighter's internal L2 state (zero-fee public pool mechanics, reused-nonce API signatures, and the exact `~5M USDC` recovered) remains `[UNVERIFIED ON-CHAIN]` from Ethereum L1.
- The six direct transfers to THORChain Asgard vaults (`994.901221 ETH` gross, at least `336.61 ETH` net after refunds) carry no human-readable memo on Ethereum L1; their downstream destinations require THORNode or Midgard correlation.
- For the 21 BSC, Bitcoin, and Solana rows in `data/crosschain_exits.csv`, each destination address is proven inside Ethereum L1 calldata and shows live downstream activity, but outbound THORChain/MAYAChain transaction hashes and credited amounts are not yet linked.
- The `10 ETH` deposit into `TornadoRouter` breaks deterministic on-chain linkage via zk-SNARKs.
- The `ZkLighter` implementation deployed in upgrade `versionId=81` (`0x9b4A5f3cf3bc80494fB02Dd2EB5F20F86b27eC4f`) is unverified on both Blockscout and Sourcify.

## License

MIT ([LICENSE](LICENSE)). AI tooling assisted in structuring the verification script and SQL queries; every address, transaction, calldata memo, and balance was verified directly against public RPC endpoints.
