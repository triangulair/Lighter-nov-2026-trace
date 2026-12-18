-- Query 3: Live ETH and USDC balance monitor for the 19 attacker EOAs
-- Tables: ethereum.traces, ethereum.transactions, erc20_ethereum.evt_Transfer
-- Uses exact integer DECIMAL(38, 0) arithmetic and tx_success = true on internal traces
-- WETH omitted here because 100% of WETH was unwrapped to native ETH (0.000000 WETH verified by verify_flows.py)

WITH cluster_wallets (addr, wallet_role) AS (
    VALUES
        (0xb3fffca23d4444eE73349825ACD84f7b5020e387, 'primary_attacker'),
        (0x63d09D9bD23C3Ed507771DB8Bdd65bF557fe968C, 'lifi_batch_01'),
        (0x5C239E7607975be5Cf44EC71d2cF1c66d878F746, 'lifi_batch_02'),
        (0x8b3A5786d4503fAEFfa78e30C31A57bFDA93B121, 'lifi_batch_03'),
        (0xD8427872A4E9DDf00eE07f02C644447aa6b99926, 'lifi_batch_04'),
        (0xd1fd67c883466947E1f7Dbf06f284Cb2785b8c77, 'lifi_batch_05'),
        (0x26F3CC7D0C4Fa5566f33CDbF8569b96f11CFc74e, 'lifi_batch_06'),
        (0xb57c2A0A4B20D7Ec73395dC23fe182E9E6830aB1, 'lifi_batch_07'),
        (0xeD762776FAa72631083f02B0dC91593426634c14, 'lifi_batch_08'),
        (0x5f75b9A476d0012FFBb0aF69bf43dDd03bEB8bCd, 'lifi_batch_09'),
        (0x2e10f4D519e3414FDF7a9BAabDC396219276ddB4, 'lifi_batch_10'),
        (0xb90F1Af1fBe8c87e867bE6966348309bf9fAD8Cd, 'lifi_batch_11'),
        (0x64F909336976236D88cd2684c1Ea3D59B57bb6dB, 'lifi_batch_12'),
        (0x3cf028769e0990c8F4c0618dCe206a06CFb102Fe, 'returned_160_13'),
        (0xf069C0ABA66CE3Ae3614E8653A8E154dDC20d6b1, 'returned_160_14'),
        (0x1CDe1Ae1114C01Ce42c099c927D65e92BB0218A1, 'split_120_15'),
        (0x4a9c80e8e80F8ea5920f3E8b74F10651C5aCBC22, 'passthrough_160_16'),
        (0x859ab9aaD3Cc471dBD4b01793D1D5Df4dD7a5a55, 'balance_held_50_17'),
        (0x79fbfcB5fdf6E08fF93B199b4a72b930E9f65555, 'balance_held_10_18')
),
eth_in AS (
    SELECT "to" AS addr, SUM(CAST(value AS DECIMAL(38, 0))) AS wei_in
    FROM ethereum.traces
    WHERE "to" IN (SELECT addr FROM cluster_wallets)
      AND tx_success = true
      AND success = true
      AND (call_type NOT IN ('delegatecall', 'callcode', 'staticcall') OR call_type IS NULL)
    GROUP BY 1
),
eth_out AS (
    SELECT "from" AS addr, SUM(CAST(value AS DECIMAL(38, 0))) AS wei_out
    FROM ethereum.traces
    WHERE "from" IN (SELECT addr FROM cluster_wallets)
      AND tx_success = true
      AND success = true
      AND (call_type NOT IN ('delegatecall', 'callcode', 'staticcall') OR call_type IS NULL)
    GROUP BY 1
),
eth_gas AS (
    SELECT "from" AS addr,
           SUM(CAST(gas_used AS DECIMAL(38, 0)) * CAST(effective_gas_price AS DECIMAL(38, 0))) AS wei_gas,
           MAX(block_time) AS last_tx_time
    FROM ethereum.transactions
    WHERE "from" IN (SELECT addr FROM cluster_wallets)
    GROUP BY 1
),
usdc_bal AS (
    SELECT addr, SUM(delta) AS raw_usdc
    FROM (
        SELECT "to" AS addr, CAST(value AS DECIMAL(38, 0)) AS delta
        FROM erc20_ethereum.evt_Transfer
        WHERE contract_address = 0xA0b86991c6218b36c1d19D4a2e9Eb0cE3606eB48
          AND "to" IN (SELECT addr FROM cluster_wallets)
        UNION ALL
        SELECT "from" AS addr, -CAST(value AS DECIMAL(38, 0)) AS delta
        FROM erc20_ethereum.evt_Transfer
        WHERE contract_address = 0xA0b86991c6218b36c1d19D4a2e9Eb0cE3606eB48
          AND "from" IN (SELECT addr FROM cluster_wallets)
    ) t
    GROUP BY 1
),
calc AS (
    SELECT
        cw.addr,
        cw.wallet_role,
        COALESCE(i.wei_in, DECIMAL '0') - COALESCE(o.wei_out, DECIMAL '0') - COALESCE(g.wei_gas, DECIMAL '0') AS net_wei,
        COALESCE(u.raw_usdc, DECIMAL '0') AS net_usdc,
        g.last_tx_time
    FROM cluster_wallets cw
    LEFT JOIN eth_in   i ON cw.addr = i.addr
    LEFT JOIN eth_out  o ON cw.addr = o.addr
    LEFT JOIN eth_gas  g ON cw.addr = g.addr
    LEFT JOIN usdc_bal u ON cw.addr = u.addr
)
SELECT
    addr                                             AS address,
    wallet_role,
    ROUND(CAST(net_wei AS DOUBLE) / 1e18, 6)         AS eth_balance,
    ROUND(CAST(net_usdc AS DOUBLE) / 1e6, 2)         AS usdc_balance,
    CASE
        WHEN net_wei >= DECIMAL '100000000000000000'
          OR net_usdc >= DECIMAL '100000000'         THEN 'ACTIVE_>=0.1ETH_OR_100USDC'
        WHEN net_wei > DECIMAL '0'
          OR net_usdc > DECIMAL '0'                  THEN 'DUST_GAS'
        ELSE 'EMPTY'
    END                                              AS status,
    last_tx_time
FROM calc
ORDER BY net_wei DESC;
