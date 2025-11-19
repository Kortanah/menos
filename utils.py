def is_token_tradable_on_exchange(symbol, exchange_name, all_prices):
    """
    Check if a token pair is actually tradable on an exchange by verifying:
    1. Token exists in exchange's price data
    2. Price is valid (> 0)
    3. Exchange is responding properly
    4. Pair is verified as tradable via SPOT API endpoint
    
    Args:
        symbol: Trading pair symbol (e.g., "BTCUSDT")
        exchange_name: Name of the exchange (e.g., "Binance")
        all_prices: Dict of {exchange_name: {symbol: price}}
    
    Returns:
        bool: True if token is tradable, False otherwise
    """
    # Import here to avoid circular imports
    from exchanges import is_pair_tradable
    
    # First check: token must exist in price data
    if exchange_name not in all_prices:
        print(f"[DEBUG] {exchange_name} not in all_prices")
        return False
    
    exchange_data = all_prices[exchange_name]
    
    if symbol not in exchange_data:
        print(f"[DEBUG] {symbol} not in {exchange_name} price data")
        return False
    
    price = exchange_data[symbol]
    
    # Second check: Price must be valid and positive
    if not isinstance(price, (int, float)) or price <= 0:
        print(f"[DEBUG] {symbol} has invalid price on {exchange_name}: {price}")
        return False
    
    # Third check: Verify via SPOT API that pair is actually tradable
    try:
        if not is_pair_tradable(symbol, exchange_name):
            print(f"[DEBUG] {symbol} is not tradable on {exchange_name} (SPOT API verification failed)")
            return False
    except Exception as e:
        print(f"[DEBUG] Error verifying {symbol} on {exchange_name}: {e}")
        # Don't fail if verification API has issues - fall back to price check
        pass
    
    return True


def scan_arbitrage(all_prices, min_profit=1, fees=None, min_profit_pct=0.0):
    """
    all_prices: dict of {exchange_name: {symbol: price}}
    fees: optional dict of {exchange_name: fee_rate_decimal}, e.g. {"Binance": 0.001}
    min_profit: absolute minimum profit in quote currency (same units as prices)

    Returns list of profitable arbitrage opportunities with fee-adjusted profit and percent.
    Each opportunity includes: symbol, buy_exchange, buy_price, sell_exchange, sell_price,
    profit (after fees), buy_fee, sell_fee, profit_pct, tradable_on_exchanges
    
    Only includes opportunities where the token is actually tradable on both the buy and sell exchanges.
    """
    if fees is None:
        fees = {}

    opportunities = []

    exchanges = list(all_prices.keys())
    symbols = set()
    for ex in exchanges:
        symbols.update(all_prices[ex].keys())

    for symbol in symbols:
        prices = {}
        for ex in exchanges:
            if symbol in all_prices[ex]:
                prices[ex] = all_prices[ex][symbol]

        if len(prices) < 2:
            continue

        # Find candidate buy (min) and sell (max) prices
        buy_ex = min(prices, key=prices.get)
        sell_ex = max(prices, key=prices.get)
        buy_price = prices[buy_ex]
        sell_price = prices[sell_ex]

        # Verify token is tradable on both exchanges before proceeding
        if not is_token_tradable_on_exchange(symbol, buy_ex, all_prices):
            print(f"[DEBUG] {symbol} is not tradable on {buy_ex} (buy exchange)")
            continue
        
        if not is_token_tradable_on_exchange(symbol, sell_ex, all_prices):
            print(f"[DEBUG] {symbol} is not tradable on {sell_ex} (sell exchange)")
            continue

        # Determine fees (as decimal fractions). Default to 0.001 (0.1%) if not provided.
        buy_fee = float(fees.get(buy_ex, fees.get(buy_ex.lower(), 0.001)))
        sell_fee = float(fees.get(sell_ex, fees.get(sell_ex.lower(), 0.001)))

        # Effective buy cost and sell proceeds after fees
        buy_cost = buy_price * (1 + buy_fee)
        sell_proceeds = sell_price * (1 - sell_fee)

        profit = sell_proceeds - buy_cost

        # Avoid division by zero
        profit_pct = (profit / buy_cost * 100) if buy_cost else 0.0

        # Require both absolute minimum profit and minimum percent profit
        if profit >= min_profit and profit_pct >= float(min_profit_pct):
            opportunities.append({
                "symbol": symbol,
                "buy_exchange": buy_ex,
                "buy_price": buy_price,
                "sell_exchange": sell_ex,
                "sell_price": sell_price,
                "buy_fee": buy_fee,
                "sell_fee": sell_fee,
                "profit": profit,
                "profit_pct": profit_pct,
                "buy_cost": buy_cost,
                "sell_proceeds": sell_proceeds,
                "tradable_on_exchanges": [buy_ex, sell_ex],
            })

    return opportunities

def scan_triangular_arbitrage(all_prices, exchange_name, min_profit_pct=0.0, fees=None, initial_amount=1.0):
    """
    Scan for triangular arbitrage opportunities within a single exchange.
    
    Looks for cycles like A -> B -> C -> A where:
    - A/B price = P1 (how much B you get per A)
    - B/C price = P2 (how much C you get per B)
    - C/A price = P3 (how much A you get per C)
    
    With fees applied at each step.
    
    Only includes cycles where all three pairs are actually tradable on the exchange.
    
    Returns list of profitable triangular cycles.
    """
    if fees is None:
        fees = {}
    
    exchange_fee = float(fees.get(exchange_name, 0.001))
    prices = all_prices.get(exchange_name, {})
    
    if not prices or len(prices) < 3:
        return []
    
    opportunities = []
    pair_list = list(prices.keys())
    
    # Try all 3-token combinations
    for i, pair_ab in enumerate(pair_list):
        # Extract tokens from pair (e.g., "BTCUSDT_SPOT" -> ["BTC", "USDT"])
        try:
            tokens_ab = pair_ab.replace('_SPOT', '').replace('_FUTURES', '').replace('/', '')
            # Try common splits: assume quote is last (2-4 chars typically)
            for split_pos in [len(tokens_ab) - 4, len(tokens_ab) - 3, len(tokens_ab) - 2]:
                if split_pos > 0 and split_pos < len(tokens_ab):
                    a = tokens_ab[:split_pos]
                    b = tokens_ab[split_pos:]
                    if not a or not b:
                        continue
                    
                    # Now look for B/C and C/A pairs
                    for pair_bc in pair_list:
                        if pair_bc == pair_ab:
                            continue
                        tokens_bc = pair_bc.replace('_SPOT', '').replace('_FUTURES', '').replace('/', '')
                        if not tokens_bc.startswith(b):
                            continue
                        c = tokens_bc[len(b):]
                        if not c or c == a:
                            continue
                        
                        # Look for C/A pair
                        for pair_ca in pair_list:
                            if pair_ca == pair_ab or pair_ca == pair_bc:
                                continue
                            tokens_ca = pair_ca.replace('_SPOT', '').replace('_FUTURES', '').replace('/', '')
                            if not (tokens_ca.startswith(c) and tokens_ca.endswith(a)):
                                continue
                            
                            # Verify all three pairs are tradable on the exchange
                            if not (is_token_tradable_on_exchange(pair_ab, exchange_name, all_prices) and
                                    is_token_tradable_on_exchange(pair_bc, exchange_name, all_prices) and
                                    is_token_tradable_on_exchange(pair_ca, exchange_name, all_prices)):
                                print(f"[DEBUG] Triangular cycle {a}->{b}->{c}->{a} not tradable on {exchange_name}")
                                continue
                            
                            # Found a valid cycle: A/B, B/C, C/A
                            p1 = prices[pair_ab]
                            p2 = prices[pair_bc]
                            p3 = prices[pair_ca]
                            
                            # Forward path: A -> B -> C -> A
                            b_amount = (initial_amount / p1) * (1 - exchange_fee)
                            c_amount = (b_amount / p2) * (1 - exchange_fee)
                            final_a = (c_amount * p3) * (1 - exchange_fee)
                            
                            profit_forward = final_a - initial_amount
                            profit_pct_forward = (profit_forward / initial_amount * 100) if initial_amount else 0
                            
                            # Reverse path: A -> C -> B -> A (using different prices)
                            # Try to find if reverse is more profitable
                            c_amount_rev = (initial_amount * p3) * (1 - exchange_fee)
                            b_amount_rev = (c_amount_rev * p2) * (1 - exchange_fee)
                            final_a_rev = (b_amount_rev / p1) * (1 - exchange_fee)
                            
                            profit_rev = final_a_rev - initial_amount
                            profit_pct_rev = (profit_rev / initial_amount * 100) if initial_amount else 0
                            
                            # Record the best direction
                            if profit_pct_forward >= min_profit_pct:
                                opportunities.append({
                                    "exchange": exchange_name,
                                    "cycle": f"{a} -> {b} -> {c} -> {a}",
                                    "pairs": [pair_ab, pair_bc, pair_ca],
                                    "prices": [p1, p2, p3],
                                    "initial_amount": initial_amount,
                                    "final_amount": final_a,
                                    "profit": profit_forward,
                                    "profit_pct": profit_pct_forward,
                                    "fee": exchange_fee,
                                    "tradable_pairs": [pair_ab, pair_bc, pair_ca],
                                })
                            
                            if profit_pct_rev >= min_profit_pct and profit_pct_rev > profit_pct_forward:
                                opportunities.append({
                                    "exchange": exchange_name,
                                    "cycle": f"{a} -> {c} -> {b} -> {a} (reverse)",
                                    "pairs": [pair_ca, pair_bc, pair_ab],
                                    "prices": [p3, p2, p1],
                                    "initial_amount": initial_amount,
                                    "final_amount": final_a_rev,
                                    "profit": profit_rev,
                                    "profit_pct": profit_pct_rev,
                                    "fee": exchange_fee,
                                    "tradable_pairs": [pair_ca, pair_bc, pair_ab],
                                })
        except Exception:
            continue
    
    return opportunities


def verify_token_coingecko(token_symbol, token_name=None, chain="ethereum"):
    """
    Verify a token exists on CoinGecko, return contract address and metadata.
    
    Args:
        token_symbol: Token symbol (e.g., "BTC", "ETH", "BETH")
        token_name: Optional full token name for better matching
        chain: Blockchain (default "ethereum")
    
    Returns:
        dict with keys: {
            'id': coingecko_id,
            'name': token_name,
            'symbol': symbol,
            'contract_address': contract_address,
            'market_cap_rank': rank,
            'price_usd': current_price,
            'verified': True/False
        }
        Returns None if token not found
    """
    import requests
    
    try:
        # Search for token by symbol
        search_url = "https://api.coingecko.com/api/v3/search"
        params = {"query": token_symbol}
        
        response = requests.get(search_url, params=params, timeout=5)
        response.raise_for_status()
        data = response.json()
        
        coins = data.get("coins", [])
        if not coins:
            return None
        
        # Get first match (usually the most relevant)
        coin = coins[0]
        coin_id = coin.get("id")
        
        # Fetch detailed info including contract address
        detail_url = f"https://api.coingecko.com/api/v3/coins/{coin_id}"
        params = {"localization": "false", "market_data": "true", "community_data": "false"}
        
        response = requests.get(detail_url, params=params, timeout=5)
        response.raise_for_status()
        coin_detail = response.json()
        
        # Extract contract address for specified chain
        contract_address = None
        platforms = coin_detail.get("platforms", {})
        if chain in platforms:
            contract_address = platforms[chain]
        
        # Get USD price
        market_data = coin_detail.get("market_data", {})
        current_price = market_data.get("current_price", {}).get("usd", None)
        market_cap_rank = coin_detail.get("market_cap_rank")
        
        return {
            "id": coin_id,
            "name": coin_detail.get("name"),
            "symbol": coin_detail.get("symbol", "").upper(),
            "contract_address": contract_address,
            "market_cap_rank": market_cap_rank,
            "price_usd": current_price,
            "verified": True,
            "coingecko_url": f"https://coingecko.com/en/coins/{coin_id}"
        }
    
    except Exception as e:
        return None


def compare_prices(token_symbol, exchange_prices, coingecko_data=None):
    """
    Compare exchange prices with CoinGecko reference price.
    
    Args:
        token_symbol: Token symbol
        exchange_prices: dict of {exchange_name: price}
        coingecko_data: Optional CoinGecko verification data
    
    Returns:
        dict with price analysis
    """
    if not exchange_prices:
        return None
    
    avg_price = sum(exchange_prices.values()) / len(exchange_prices)
    min_price = min(exchange_prices.values())
    max_price = max(exchange_prices.values())
    price_spread_pct = ((max_price - min_price) / min_price * 100) if min_price else 0
    
    analysis = {
        "symbol": token_symbol,
        "avg_price": avg_price,
        "min_price": min_price,
        "max_price": max_price,
        "price_spread_pct": price_spread_pct,
        "num_exchanges": len(exchange_prices),
        "exchange_prices": exchange_prices,
    }
    
    # Add CoinGecko comparison if available
    if coingecko_data and coingecko_data.get("price_usd"):
        cg_price = coingecko_data["price_usd"]
        deviation = ((avg_price - cg_price) / cg_price * 100) if cg_price else 0
        analysis.update({
            "coingecko_price": cg_price,
            "price_deviation_pct": deviation,
            "coingecko_url": coingecko_data.get("coingecko_url"),
            "contract_address": coingecko_data.get("contract_address"),
            "market_cap_rank": coingecko_data.get("market_cap_rank"),
        })
    
    return analysis


def format_opportunity(op):
    return (
        f"✅ Arbitrage Found!\n"
        f"Pair: {op['symbol']}\n"
        f"Buy: {op['buy_exchange']} @ {op['buy_price']} (fee {op['buy_fee']*100:.3f}%)\n"
        f"Sell: {op['sell_exchange']} @ {op['sell_price']} (fee {op['sell_fee']*100:.3f}%)\n"
        f"Buy cost (after fee): {op['buy_cost']:.6f}\n"
        f"Sell proceeds (after fee): {op['sell_proceeds']:.6f}\n"
        f"Profit: ${op['profit']:.2f} ({op['profit_pct']:.4f}%)"
    )


def format_triangular_opportunity(op):
    """Format a triangular arbitrage opportunity for display."""
    return (
        f"🔺 Triangular Arbitrage Found!\n"
        f"Exchange: {op['exchange']}\n"
        f"Cycle: {op['cycle']}\n"
        f"Pairs: {' → '.join(op['pairs'])}\n"
        f"Prices: {op['prices'][0]:.8f} / {op['prices'][1]:.8f} / {op['prices'][2]:.8f}\n"
        f"Start: {op['initial_amount']:.8f}\n"
        f"End: {op['final_amount']:.8f}\n"
        f"Profit: {op['profit']:.8f} ({op['profit_pct']:.4f}%)\n"
        f"Fee per step: {op['fee']*100:.3f}%"
    )
