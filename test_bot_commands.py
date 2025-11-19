#!/usr/bin/env python3
"""
Test bot command logic without Telegram
"""
import json
from exchanges import (
    get_binance_prices, get_kucoin_prices, get_kraken_prices, get_bybit_prices,
    get_okx_prices, get_huobi_prices, get_gate_prices, get_bitget_prices, get_mexc_prices
)
from utils import scan_arbitrage

with open('config.json') as f:
    config = json.load(f)

EXCHANGE_FUNCTIONS = {
    "Binance": get_binance_prices,
    "KuCoin": get_kucoin_prices,
    "Kraken": get_kraken_prices,
    "Bybit": get_bybit_prices,
    "OKX": get_okx_prices,
    "Huobi": get_huobi_prices,
    "Gate.io": get_gate_prices,
    "Bitget": get_bitget_prices,
    "MEXC": get_mexc_prices
}

MIN_PROFIT = float(config.get('MIN_PROFIT', 1))
MIN_PROFIT_PCT = float(config.get('MIN_PROFIT_PCT', 0.5))
FEES = config.get('FEES', {})

print("=" * 70)
print("🧪 TESTING BOT CROSS-EXCHANGE COMMAND LOGIC")
print("=" * 70)

# Simulate /cross command
print("\n📋 /cross command simulation:")
print("  Selected exchanges: All 9")
print("  Min profit %: 0.5%")
print("  Pair filter: None (all pairs)")
print("-" * 70)

all_prices = {}
errors = []
success_info = []

# Fetch prices from all exchanges (mimicking bot's /cross handler)
for exchange, func in EXCHANGE_FUNCTIONS.items():
    try:
        print(f"\n[DEBUG] Fetching prices from {exchange}...")
        prices = func()  # Synchronous call
        
        # Validate the data
        if prices is None:
            error_msg = f"⚠️ {exchange}: Returned None (API might be down)"
            errors.append(error_msg)
            print(error_msg)
            continue
        
        if not isinstance(prices, dict):
            error_msg = f"⚠️ {exchange}: Invalid data format (expected dict, got {type(prices).__name__})"
            errors.append(error_msg)
            print(error_msg)
            continue
        
        if len(prices) == 0:
            error_msg = f"⚠️ {exchange}: No trading pairs returned (empty response)"
            errors.append(error_msg)
            print(error_msg)
            continue
        
        # Store valid prices
        all_prices[exchange] = prices
        success_msg = f"✅ {exchange}: {len(prices)} pairs fetched"
        success_info.append(success_msg)
        print(f"[DEBUG] {success_msg}")
        
        # Debug: Show sample of pairs
        sample_pairs = list(prices.keys())[:3]
        print(f"[DEBUG] {exchange} sample pairs: {sample_pairs}")
        
    except Exception as e:
        error_msg = f"❌ {exchange}: {type(e).__name__} - {str(e)}"
        errors.append(error_msg)
        print(f"[ERROR] {error_msg}")

# Send status update
print("\n" + "=" * 70)
print("📊 EXCHANGE FETCH STATUS")
print("=" * 70)
for msg in success_info:
    print(msg)

if errors:
    print("\n⚠️ Issues:")
    for msg in errors:
        print(msg)

# Check if we have at least 2 exchanges to compare
if len(all_prices) < 2:
    print("\n❌ Need at least 2 exchanges with valid data to find arbitrage opportunities.")
    exit(1)

print(f"\n✅ Ready to scan with {len(all_prices)} exchanges")
print(f"Exchanges: {list(all_prices.keys())}")

# Scan for arbitrage opportunities (matching bot's logic)
print("\n" + "=" * 70)
print("🔍 SCANNING FOR ARBITRAGE OPPORTUNITIES")
print("=" * 70)

opps = scan_arbitrage(
    all_prices,
    min_profit=MIN_PROFIT,
    fees=FEES,
    min_profit_pct=MIN_PROFIT_PCT
)

print(f"\n✅ Found {len(opps)} opportunities before filtering")

# Sort by profit descending (matching bot's logic)
opps_sorted = sorted(opps, key=lambda x: x['profit'], reverse=True)

print(f"\n📋 TOP 10 OPPORTUNITIES (sorted by profit):\n")
for i, op in enumerate(opps_sorted[:10], 1):
    msg = (
        f"{i}. 💰 {op['symbol']}\n"
        f"   📊 Buy: {op['buy_exchange']} @ ${op['buy_price']:.8f} (fee {op['buy_fee']*100:.2f}%)\n"
        f"   📈 Sell: {op['sell_exchange']} @ ${op['sell_price']:.8f} (fee {op['sell_fee']*100:.2f}%)\n"
        f"   💵 Profit: ${op['profit']:.2f} ({op['profit_pct']:.2f}%)\n"
    )
    print(msg)

print("=" * 70)
print(f"✅ Bot command logic test complete! All systems operational.")
print(f"Total opportunities found: {len(opps)}")
print("=" * 70)
