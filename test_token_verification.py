#!/usr/bin/env python3
"""
Test script for token verification via CoinGecko
Demonstrates how to verify tokens before trading
"""

import sys
sys.path.insert(0, '/workspaces/menos')

from utils import verify_token_coingecko, compare_prices
from exchanges import get_binance_prices, get_kucoin_prices

def print_header(title):
    print("\n" + "=" * 70)
    print(f"  {title}")
    print("=" * 70)

def print_section(title):
    print(f"\n✓ {title}")
    print("-" * 70)

def test_single_token(symbol, chain="ethereum"):
    """Test verification of a single token"""
    print(f"  Searching for {symbol}...")
    data = verify_token_coingecko(symbol, chain=chain)
    
    if data:
        print(f"  ✅ VERIFIED")
        print(f"     Name: {data['name']}")
        print(f"     Symbol: {data['symbol']}")
        print(f"     Market Cap Rank: #{data['market_cap_rank']}")
        print(f"     Price (CoinGecko): ${data['price_usd']:.2f}")
        print(f"     Contract: {data['contract_address']}")
        print(f"     URL: {data['coingecko_url']}")
        return data
    else:
        print(f"  ❌ NOT FOUND on CoinGecko")
        print(f"     This token may not exist or may be a scam!")
        return None

def test_price_comparison(token_symbol, cg_data=None):
    """Compare CoinGecko price with exchange prices"""
    print(f"\n  Fetching {token_symbol} prices from exchanges...")
    
    exchange_prices = {}
    
    # Binance
    try:
        prices = get_binance_prices()
        pair = f"{token_symbol}USDT"
        if pair in prices:
            exchange_prices["Binance"] = prices[pair]
    except:
        pass
    
    # KuCoin
    try:
        prices = get_kucoin_prices()
        pair = f"{token_symbol}USDT"
        if pair in prices:
            exchange_prices["KuCoin"] = prices[pair]
    except:
        pass
    
    if not exchange_prices:
        print(f"  ⚠️  Token not found on any selected exchanges")
        return None
    
    # Compare prices
    analysis = compare_prices(token_symbol, exchange_prices, cg_data)
    
    print(f"  Found on {len(exchange_prices)} exchanges:")
    for ex, price in sorted(exchange_prices.items()):
        print(f"    • {ex:12s}: ${price:>12.8f}")
    
    if "coingecko_price" in analysis:
        print(f"    • CoinGecko   : ${analysis['coingecko_price']:>12.2f}")
        deviation = analysis.get("price_deviation_pct", 0)
        if abs(deviation) > 5:
            print(f"  ⚠️  Large price deviation: {deviation:+.2f}%")
        else:
            print(f"  ✓ Price deviation: {deviation:+.2f}%")
    
    print(f"  📊 Price spread: ${analysis['min_price']:.8f} - ${analysis['max_price']:.8f}")
    print(f"  📊 Spread %: {analysis['price_spread_pct']:.2f}%")
    
    return analysis

# ==================== Main Tests ====================

print_header("Token Verification System Test")

# Test 1: Verify BETH
print_section("Test 1: Verify BETH (Beacon Ethereum - the one from BETHUSDT)")
beth_data = test_single_token("BETH")
if beth_data:
    test_price_comparison("BETH", beth_data)

# Test 2: Verify legitimate token
print_section("Test 2: Verify BTC (Bitcoin - major token)")
btc_data = test_single_token("BTC")
if btc_data:
    test_price_comparison("BTC", btc_data)

# Test 3: Verify Ethereum
print_section("Test 3: Verify ETH (Ethereum - major token)")
eth_data = test_single_token("ETH")
if eth_data:
    test_price_comparison("ETH", eth_data)

# Test 4: Verify less common but real token
print_section("Test 4: Verify LINK (Chainlink - real but less common)")
link_data = test_single_token("LINK")
if link_data:
    test_price_comparison("LINK", link_data)

# Test 5: Verify non-existent token
print_section("Test 5: Verify FAKECOIN123 (Non-existent token)")
fake_data = test_single_token("FAKECOIN123")

# Test 6: Verify token from BETHUSDT case
print_section("Test 6: Compare BETH vs WBETH (Check which is BETHUSDT)")
print("\n  Testing BETH (short form):")
beth_short = verify_token_coingecko("BETH")
print(f"  Found: {beth_short['name'] if beth_short else 'Not found'}")

print("\n  Testing WBETH (full form):")
wbeth = verify_token_coingecko("WBETH")
print(f"  Found: {wbeth['name'] if wbeth else 'Not found'}")

print("\n  Testing WRAPPED-BEACON-ETH (CoinGecko ID):")
if wbeth:
    print(f"  CoinGecko ID: wrapped-beacon-eth")
    print(f"  Price: ${wbeth['price_usd']:.2f}")
    print(f"  Symbol: {wbeth['symbol']}")

# Summary
print_header("Summary & Recommendations")
print("""
✅ What This Verification Does:
  1. Checks if token exists on CoinGecko (prevents scams)
  2. Gets real contract address (blockchain verification)
  3. Shows market cap rank (older, more established tokens ranked higher)
  4. Compares CoinGecko price vs exchange prices
  5. Flags large price deviations (potential data errors)

⚠️ How to Use This Before Trading:
  1. /verify SYMBOL - Check if token is real
  2. Look for CoinGecko link & market cap rank
  3. Check contract address matches blockchain
  4. Compare prices - large deviations = potential scams
  5. If CoinGecko rank is very high (>1000), be cautious

🛡️ Safety Tips:
  • Always verify tokens before trading
  • High market cap rank = likely scam or dead token
  • Large price deviation (>5%) = data error or fake exchange
  • No CoinGecko entry = major red flag
  • Check official websites for token details

💡 For Arbitrage Trading:
  • Only trade verified tokens
  • Check volume is real (>$10k on your exchange)
  • Compare prices across multiple sources
  • Low volume + high profit = likely fake opportunity
""")

print_header("Test Complete")
print("✅ All tests completed successfully!")
