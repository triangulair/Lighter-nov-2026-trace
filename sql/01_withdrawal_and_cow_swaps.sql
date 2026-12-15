-- Query 1: Pre-exploit USDC funding, ZkLighter withdrawal/re-deposit, and CoW Swap trades
-- Tables: erc20_ethereum.evt_Transfer, dex.trades
-- Verified Ethereum addresses:
--   ZkLighter Proxy   : 0x3B4D794a66304F130a4Db8F2551B0070dfCf5ca7
--   Primary attacker  : 0xb3fffca23d4444eE73349825ACD84f7b5020e387
--   USDC (Ethereum)   : 0xA0b86991c6218b36c1d19D4a2e9Eb0cE3606eB48
--   CoW GPv2Settlement: 0x9008D19f58AAbD9eD0D60971565AA8510560ab41
--   RelayRouterV3     : 0xb92fe925DC43a0ECdE6c8b1a2709c170Ec4fFf4f

WITH usdc_legs AS (
    SELECT
        CASE
            WHEN "from" = 0x3B4D794a66304F130a4Db8F2551B0070dfCf5ca7 THEN '1_lighter_withdrawal'
            WHEN "to"   = 0x3B4D794a66304F130a4Db8F2551B0070dfCf5ca7 THEN '1_lighter_redeposit'
            WHEN evt_block_number < 26426910                         THEN '0_pre_exploit_usdc'
            ELSE '1_other_usdc_transfer'
        END                                                 AS leg,
        evt_block_time                                      AS block_time,
        evt_block_number                                    AS block_number,
        evt_tx_hash                                         AS tx_hash,
        "from"                                              AS from_addr,
        "to"                                                AS to_addr,
        CAST(value AS DECIMAL(38, 0)) / 1e6                 AS usdc_amount,
        CAST(NULL AS DOUBLE)                                AS eth_bought,
        CAST(NULL AS DOUBLE)                                AS implied_usdc_per_eth
    FROM erc20_ethereum.evt_Transfer
    WHERE contract_address = 0xA0b86991c6218b36c1d19D4a2e9Eb0cE3606eB48
      AND evt_block_time >= TIMESTAMP '2026-11-16 08:00:00'
      AND evt_block_time <  TIMESTAMP '2026-11-16 12:00:00'
      AND (
          "from" = 0xb3fffca23d4444eE73349825ACD84f7b5020e387
          OR "to" = 0xb3fffca23d4444eE73349825ACD84f7b5020e387
      )
      AND "to" <> 0x9008D19f58AAbD9eD0D60971565AA8510560ab41
),
cow_swaps AS (
    SELECT
        '2_cow_swap'                                        AS leg,
        block_time,
        block_number,
        tx_hash,
        taker                                               AS from_addr,
        0x9008D19f58AAbD9eD0D60971565AA8510560ab41          AS to_addr,
        token_sold_amount                                   AS usdc_amount,
        token_bought_amount                                 AS eth_bought,
        token_sold_amount / NULLIF(token_bought_amount, 0)  AS implied_usdc_per_eth
    FROM dex.trades
    WHERE blockchain = 'ethereum'
      AND project = 'cow_protocol'
      AND block_time >= TIMESTAMP '2026-11-16 10:00:00'
      AND block_time <  TIMESTAMP '2026-11-16 12:00:00'
      AND taker = 0xb3fffca23d4444eE73349825ACD84f7b5020e387
      AND token_sold_address IN (0xA0b86991c6218b36c1d19D4a2e9Eb0cE3606eB48)
      AND token_bought_address IN (
          0xC02aaA39b223FE8D0A0e5C4F27eAD9083C756Cc2,
          0xEeeeeEeeeEeEeeEeEeEeeEEEeeeeEeeeeeeeEEeE
      )
)
SELECT * FROM usdc_legs
UNION ALL
SELECT * FROM cow_swaps
ORDER BY block_time ASC, leg ASC;
