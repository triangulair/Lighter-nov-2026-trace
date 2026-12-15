-- Query 2: ETH batch splitting (~160 ETH), bridge/privacy exits, and router refunds
-- Tables: ethereum.transactions, ethereum.traces
-- Scope: 19 attacker EOAs (excludes third-party gas dispenser 0xAe06... with 13,296 txs)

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
outbound_txs AS (
    SELECT
        tx.block_time,
        tx.block_number,
        tx.hash                                             AS tx_hash,
        tx."from"                                           AS from_addr,
        cw.wallet_role                                      AS from_role,
        tx."to"                                             AS to_addr,
        CAST(tx.value AS DECIMAL(38, 0)) / 1e18             AS eth_amount,
        varbinary_substring(tx.data, 1, 4)                  AS method_selector,
        CASE
            WHEN tx."to" = 0x1231DEB6f5749EF6cE6943a275A1D3E7486F4EaE
             AND varbinary_substring(tx.data, 1, 4) = 0xee9e98e0      THEN 'LI.FI Diamond (LayerSwap -> Arbitrum)'
            WHEN tx."to" = 0x1231DEB6f5749EF6cE6943a275A1D3E7486F4EaE THEN 'LI.FI Diamond (other selector)'
            WHEN tx."to" = 0xD37BbE5744D730a1d98d8DC97c42F0Ca46aD7146 THEN 'THORChain_Router (depositWithExpiry)'
            WHEN tx."to" = 0xe3985E6b61b814F7Cdb188766562ba71b446B46d THEN 'MAYAChain_Router (depositWithExpiry)'
            WHEN tx."to" = 0xd90e2f925DA726b50C4Ed8D0Fb90Ad053324F31b THEN 'TornadoRouter (deposit)'
            WHEN tx."to" IN (
                0x46F3FB8c14006268d153B18000495C8eE858E94b,
                0x51649Cf810ea9F1F61165044b7149070C67f79c8,
                0xf577a1669EafCA8C4de5226d7e28C1A41F7d4D57,
                0x7D715394d03c70675bc9309ca2D877479E6AE156,
                0x6b190A34Ca599a28402Dd64374679Ced13810a3E
            )                                                         THEN 'THORChain Asgard Vault (direct)'
            WHEN dst.addr IS NOT NULL                                 THEN 'Internal Cluster Split / Return'
            ELSE 'External Unclassified Counterparty'
        END                                                 AS destination_category
    FROM ethereum.transactions tx
    INNER JOIN cluster_wallets cw  ON tx."from" = cw.addr
    LEFT  JOIN cluster_wallets dst ON tx."to"   = dst.addr
    WHERE tx.success = true
      AND tx.block_time >= TIMESTAMP '2026-11-16 10:00:00'
      AND tx.block_number <= 26584399
      AND tx.value > CAST(0 AS UINT256)
),
router_refunds AS (
    -- Internal THORChain / MAYAChain streaming-swap refunds back to the cluster
    SELECT
        tr.block_time,
        tr.block_number,
        tr.tx_hash,
        tr."from"                                           AS from_addr,
        'crosschain_router'                                 AS from_role,
        tr."to"                                             AS to_addr,
        CAST(tr.value AS DECIMAL(38, 0)) / 1e18             AS eth_amount,
        CAST(NULL AS VARBINARY)                             AS method_selector,
        CASE
            WHEN tr."from" = 0xD37BbE5744D730a1d98d8DC97c42F0Ca46aD7146 THEN 'THORChain_Router (internal refund)'
            ELSE 'MAYAChain_Router (internal refund)'
        END                                                 AS destination_category
    FROM ethereum.traces tr
    INNER JOIN cluster_wallets cw ON tr."to" = cw.addr
    WHERE tr.tx_success = true
      AND tr.success = true
      AND (tr.call_type NOT IN ('delegatecall', 'callcode', 'staticcall') OR tr.call_type IS NULL)
      AND tr.block_time >= TIMESTAMP '2026-11-16 10:00:00'
      AND tr.block_number <= 26584399
      AND tr.value > CAST(0 AS UINT256)
      AND tr."from" IN (
          0xD37BbE5744D730a1d98d8DC97c42F0Ca46aD7146,
          0xe3985E6b61b814F7Cdb188766562ba71b446B46d
      )
)
SELECT * FROM outbound_txs
UNION ALL
SELECT * FROM router_refunds
ORDER BY block_time ASC, block_number ASC;
