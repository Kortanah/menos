import os
import requests
import json
import time

# Load config
with open('config.json') as f:
    config = json.load(f)


# ============================================================================
# SPOT MARKET VERIFICATION FUNCTIONS
# These functions query exchange APIs to verify if pairs are tradable
# ============================================================================

def verify_binance_pair(symbol):
    """Check if a pair is tradable on Binance SPOT market"""
    try:
        resp = requests.get(f'https://api.binance.com/api/v3/exchangeInfo', timeout=10)
        resp.raise_for_status()
        data = resp.json()
        
        for pair in data.get('symbols', []):
            if pair.get('symbol') == symbol and pair.get('status') == 'TRADING':
                return True
        return False
    except Exception as e:
        print(f"[Binance] Error verifying pair {symbol}: {e}")
        return False


def verify_kucoin_pair(symbol):
    """Check if a pair is tradable on KuCoin SPOT market"""
    try:
        # KuCoin uses format SYMBOL-SYMBOL
        formatted_symbol = f"{symbol[:-4]}-USDT" if symbol.endswith('USDT') else symbol
        resp = requests.get(f'https://api.kucoin.com/api/v1/symbols', timeout=10)
        resp.raise_for_status()
        data = resp.json()
        
        for pair in data.get('data', []):
            if pair.get('name') == formatted_symbol and pair.get('enableTrading') == True:
                return True
        return False
    except Exception as e:
        print(f"[KuCoin] Error verifying pair {symbol}: {e}")
        return False


def verify_kraken_pair(symbol):
    """Check if a pair is tradable on Kraken SPOT market"""
    try:
        # Kraken uses different naming conventions
        resp = requests.get('https://api.kraken.com/0/public/AssetPairs', timeout=10)
        resp.raise_for_status()
        data = resp.json()
        
        for pair_name, pair_info in data.get('result', {}).items():
            clean_symbol = pair_name.replace('X', '').replace('Z', '').replace('/', '').upper()
            if clean_symbol == symbol:
                return True
        return False
    except Exception as e:
        print(f"[Kraken] Error verifying pair {symbol}: {e}")
        return False


def verify_bybit_pair(symbol):
    """Check if a pair is tradable on Bybit SPOT market"""
    try:
        resp = requests.get('https://api.bybit.com/v5/market/instruments-info?category=spot', timeout=10)
        resp.raise_for_status()
        data = resp.json()
        
        if data.get('retCode') == 0:
            for instrument in data.get('result', {}).get('list', []):
                if instrument.get('symbol') == symbol and instrument.get('status') == 'Trading':
                    return True
        return False
    except Exception as e:
        print(f"[Bybit] Error verifying pair {symbol}: {e}")
        return False


def verify_okx_pair(symbol):
    """Check if a pair is tradable on OKX SPOT market"""
    try:
        # OKX format: BTC-USDT
        formatted_symbol = f"{symbol[:-4]}-USDT" if symbol.endswith('USDT') else symbol
        resp = requests.get('https://www.okx.com/api/v5/public/instruments?instType=SPOT', timeout=10)
        resp.raise_for_status()
        data = resp.json()
        
        if data.get('code') == '0':
            for instrument in data.get('data', []):
                if instrument.get('instId') == formatted_symbol and instrument.get('state') == 'live':
                    return True
        return False
    except Exception as e:
        print(f"[OKX] Error verifying pair {symbol}: {e}")
        return False


def verify_huobi_pair(symbol):
    """Check if a pair is tradable on Huobi SPOT market"""
    try:
        resp = requests.get('https://api.huobi.pro/v1/common/symbols', timeout=10)
        resp.raise_for_status()
        data = resp.json()
        
        if data.get('status') == 'ok':
            for symbol_info in data.get('data', []):
                if symbol_info.get('symbol').upper() == symbol and symbol_info.get('state') == 'online':
                    return True
        return False
    except Exception as e:
        print(f"[Huobi] Error verifying pair {symbol}: {e}")
        return False


def verify_gate_pair(symbol):
    """Check if a pair is tradable on Gate.io SPOT market"""
    try:
        # Gate.io format: BTC_USDT
        formatted_symbol = f"{symbol[:-4]}_{symbol[-4:]}" if symbol.endswith('USDT') else symbol
        resp = requests.get('https://api.gateio.ws/api/v4/spot/currency_pairs', timeout=10)
        resp.raise_for_status()
        pairs = resp.json()
        
        for pair in pairs:
            if pair.get('id') == formatted_symbol and pair.get('trade_status') == 'tradable':
                return True
        return False
    except Exception as e:
        print(f"[Gate.io] Error verifying pair {symbol}: {e}")
        return False


def verify_bitget_pair(symbol):
    """Check if a pair is tradable on Bitget SPOT market"""
    try:
        resp = requests.get('https://api.bitget.com/api/spot/v1/public/products', timeout=10)
        resp.raise_for_status()
        data = resp.json()
        
        if data.get('code') == '00000':
            for product in data.get('data', []):
                clean_symbol = product.get('symbol', '').replace('_SPBL', '').upper()
                if clean_symbol == symbol and product.get('status') == 'online':
                    return True
        return False
    except Exception as e:
        print(f"[Bitget] Error verifying pair {symbol}: {e}")
        return False


def verify_mexc_pair(symbol):
    """Check if a pair is tradable on MEXC SPOT market"""
    try:
        resp = requests.get('https://api.mexc.com/api/v3/exchangeInfo', timeout=10)
        resp.raise_for_status()
        data = resp.json()
        
        for pair in data.get('symbols', []):
            if pair.get('symbol') == symbol and pair.get('status') == 'TRADING':
                return True
        return False
    except Exception as e:
        print(f"[MEXC] Error verifying pair {symbol}: {e}")
        return False


# Mapping of exchange names to verification functions
SPOT_VERIFICATION = {
    "Binance": verify_binance_pair,
    "KuCoin": verify_kucoin_pair,
    "Kraken": verify_kraken_pair,
    "Bybit": verify_bybit_pair,
    "OKX": verify_okx_pair,
    "Huobi": verify_huobi_pair,
    "Gate.io": verify_gate_pair,
    "Bitget": verify_bitget_pair,
    "MEXC": verify_mexc_pair,
}


def is_pair_tradable(symbol, exchange_name):
    """
    Verify if a trading pair is tradable on an exchange using SPOT API
    
    Args:
        symbol: Trading pair symbol (e.g., "BTCUSDT")
        exchange_name: Name of the exchange (e.g., "Binance")
    
    Returns:
        bool: True if pair is tradable, False otherwise
    """
    verify_func = SPOT_VERIFICATION.get(exchange_name)
    if not verify_func:
        print(f"[WARNING] No verification function for {exchange_name}")
        return False
    
    return verify_func(symbol)


def get_binance_prices(min_volume_usd=10000):
    """Return symbol->price map for Binance SPOT (normalized to BTCUSDT format).
    
    Args:
        min_volume_usd: Minimum 24h volume in USD to include (filters low-volume tokens)
    """
    try:
        result = {}
        # Get price data
        resp = requests.get('https://api.binance.com/api/v3/ticker/price', timeout=10)
        resp.raise_for_status()
        tickers = resp.json()
        
        # Get volume data (24h volume)
        resp_volume = requests.get('https://api.binance.com/api/v3/ticker/24hr', timeout=15)
        resp_volume.raise_for_status()
        volume_data = {t['symbol']: float(t.get('quoteVolume', 0)) for t in resp_volume.json()}
        
        for t in tickers:
            symbol = t.get('symbol', '')
            # Only USDT pairs
            if symbol.endswith('USDT'):
                try:
                    price = float(t['price'])
                    volume = volume_data.get(symbol, 0)
                    
                    # Filter: price > 0 and volume > min_volume_usd
                    if price > 0 and volume >= min_volume_usd:
                        result[symbol] = price
                except (TypeError, ValueError):
                    continue
        
        print(f"[Binance] ✅ Loaded {len(result)} SPOT pairs (filtered by ${min_volume_usd:,}+ volume)")
        return result
        
    except Exception as e:
        print(f"❌ Error fetching Binance prices: {e}")
        return {}


def get_kucoin_prices():
    """Return symbol->price map for KuCoin SPOT (normalized to BTCUSDT format)."""
    try:
        result = {}
        resp = requests.get('https://api.kucoin.com/api/v1/market/allTickers', timeout=10)
        resp.raise_for_status()
        data = resp.json()
        
        tickers = data.get('data', {}).get('ticker', [])
        for t in tickers:
            symbol = t.get('symbol', '').replace('-', '').upper()
            # Only USDT pairs
            if symbol.endswith('USDT'):
                try:
                    price = float(t.get('last', 0))
                    if price > 0:
                        result[symbol] = price
                except (TypeError, ValueError):
                    continue
        
        print(f"[KuCoin] ✅ Loaded {len(result)} SPOT pairs")
        return result
        
    except Exception as e:
        print(f"❌ Error fetching KuCoin prices: {e}")
        return {}


def get_kraken_prices():
    """Return symbol->price map for Kraken SPOT (normalized to BTCUSDT format)."""
    try:
        result = {}
        resp = requests.get('https://api.kraken.com/0/public/Ticker', timeout=15)
        resp.raise_for_status()
        data = resp.json()
        
        for symbol, ticker_data in data.get('result', {}).items():
            clean_symbol = symbol.replace('X', '').replace('Z', '').replace('/', '').upper()
            # Only USDT pairs
            if clean_symbol.endswith('USDT'):
                try:
                    price = float(ticker_data['c'][0])
                    if price > 0:
                        result[clean_symbol] = price
                except (KeyError, IndexError, TypeError, ValueError):
                    continue
        
        print(f"[Kraken] ✅ Loaded {len(result)} SPOT pairs")
        return result
        
    except Exception as e:
        print(f"❌ Error fetching Kraken prices: {e}")
        return {}


def get_bybit_prices():
    """Return symbol->price map for Bybit SPOT (normalized to BTCUSDT format)."""
    try:
        result = {}
        resp = requests.get('https://api.bybit.com/v5/market/tickers?category=spot', timeout=10)
        resp.raise_for_status()
        data = resp.json()
        
        if data.get('retCode') == 0:
            for ticker in data.get('result', {}).get('list', []):
                symbol = ticker.get('symbol', '').upper()
                # Only USDT pairs
                if symbol.endswith('USDT'):
                    try:
                        price = float(ticker.get('lastPrice', 0))
                        if price > 0:
                            result[symbol] = price
                    except (TypeError, ValueError):
                        continue
        
        print(f"[Bybit] ✅ Loaded {len(result)} SPOT pairs")
        return result
        
    except Exception as e:
        print(f"❌ Error fetching Bybit prices: {e}")
        return {}


def get_okx_prices():
    """Return symbol->price map for OKX SPOT (normalized to BTCUSDT format)."""
    try:
        result = {}
        resp = requests.get('https://www.okx.com/api/v5/market/tickers?instType=SPOT', timeout=10)
        resp.raise_for_status()
        data = resp.json()
        
        if data.get('code') == '0':
            for ticker in data.get('data', []):
                symbol = ticker.get('instId', '').replace('-', '').upper()
                # Only USDT pairs
                if symbol.endswith('USDT'):
                    try:
                        price = float(ticker.get('last', 0))
                        if price > 0:
                            result[symbol] = price
                    except (TypeError, ValueError):
                        continue
        
        print(f"[OKX] ✅ Loaded {len(result)} SPOT pairs")
        return result
        
    except Exception as e:
        print(f"❌ Error fetching OKX prices: {e}")
        return {}


def get_huobi_prices():
    """Return symbol->price map for Huobi SPOT (normalized to BTCUSDT format)."""
    try:
        result = {}
        resp = requests.get('https://api.huobi.pro/market/tickers', timeout=10)
        resp.raise_for_status()
        data = resp.json()
        
        if data.get('status') == 'ok':
            for ticker in data.get('data', []):
                symbol = ticker.get('symbol', '').upper()
                # Only USDT pairs
                if symbol.endswith('USDT'):
                    try:
                        price = float(ticker.get('close', 0))
                        if price > 0:
                            result[symbol] = price
                    except (TypeError, ValueError):
                        continue
        
        print(f"[Huobi] ✅ Loaded {len(result)} SPOT pairs")
        return result
        
    except Exception as e:
        print(f"❌ Error fetching Huobi prices: {e}")
        return {}


def get_gate_prices():
    """Return symbol->price map for Gate.io SPOT (normalized to BTCUSDT format)."""
    try:
        result = {}
        resp = requests.get('https://api.gateio.ws/api/v4/spot/tickers', timeout=10)
        resp.raise_for_status()
        tickers = resp.json()
        
        for ticker in tickers:
            symbol = ticker.get('currency_pair', '').replace('_', '').upper()
            # Only USDT pairs
            if symbol.endswith('USDT'):
                try:
                    price = float(ticker.get('last', 0))
                    if price > 0:
                        result[symbol] = price
                except (TypeError, ValueError):
                    continue
        
        print(f"[Gate.io] ✅ Loaded {len(result)} SPOT pairs")
        return result
        
    except Exception as e:
        print(f"❌ Error fetching Gate.io prices: {e}")
        return {}


def get_bitget_prices():
    """Return symbol->price map for Bitget SPOT (normalized to BTCUSDT format)."""
    try:
        result = {}
        resp = requests.get('https://api.bitget.com/api/spot/v1/market/tickers', timeout=10)
        resp.raise_for_status()
        data = resp.json()
        
        if data.get('code') == '00000':
            for ticker in data.get('data', []):
                symbol = ticker.get('symbol', '').replace('_SPBL', '').upper()
                # Only USDT pairs
                if symbol.endswith('USDT'):
                    try:
                        price = float(ticker.get('close', 0))
                        if price > 0:
                            result[symbol] = price
                    except (TypeError, ValueError):
                        continue
        
        print(f"[Bitget] ✅ Loaded {len(result)} SPOT pairs")
        return result
        
    except Exception as e:
        print(f"❌ Error fetching Bitget prices: {e}")
        return {}


def get_mexc_prices():
    """Return symbol->price map for MEXC SPOT (normalized to BTCUSDT format)."""
    try:
        result = {}
        resp = requests.get('https://api.mexc.com/api/v3/ticker/price', timeout=10)
        resp.raise_for_status()
        tickers = resp.json()
        
        for ticker in tickers:
            symbol = ticker.get('symbol', '').upper()
            # Only USDT pairs
            if symbol.endswith('USDT'):
                try:
                    price = float(ticker.get('price', 0))
                    if price > 0:
                        result[symbol] = price
                except (TypeError, ValueError):
                    continue
        
        print(f"[MEXC] ✅ Loaded {len(result)} SPOT pairs")
        return result
        
    except Exception as e:
        print(f"❌ Error fetching MEXC prices: {e}")
        return {}


def test_all_exchanges():
    """Test all exchange functions and print results"""
    exchanges = [
        ('Binance', get_binance_prices),
        ('KuCoin', get_kucoin_prices),
        ('Kraken', get_kraken_prices),
        ('Bybit', get_bybit_prices),
        ('OKX', get_okx_prices),
        ('Huobi', get_huobi_prices),
        ('Gate.io', get_gate_prices),
        ('Bitget', get_bitget_prices),
        ('MEXC', get_mexc_prices)
    ]
    
    print("=" * 70)
    print("🚀 TESTING ALL EXCHANGES (USDT SPOT Pairs Only)")
    print("=" * 70)
    
    for name, func in exchanges:
        try:
            print(f"\n📊 Testing {name}...")
            prices = func()
            
            if prices:
                print(f"✅ {name}: {len(prices)} USDT pairs")
                samples = list(prices.keys())[:5]
                if samples:
                    print(f"   Sample pairs: {', '.join(samples)}")
            else:
                print(f"❌ {name}: No data returned")
                
        except Exception as e:
            print(f"❌ {name}: Error - {e}")
        
        time.sleep(0.2)
    
    print("\n" + "=" * 70)
    print("✅ Testing complete!")


if __name__ == '__main__':
    test_all_exchanges()
