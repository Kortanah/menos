import os
import requests
import json
import time
from functools import lru_cache

# Load config
with open('config.json') as f:
    config = json.load(f)


# ============================================================================
# SPOT MARKET TRADING STATUS FILTERS
# These functions verify pairs are actually tradable before including them
# ============================================================================

@lru_cache(maxsize=1)
def get_binance_exchange_info():
    """Fetch Binance exchangeInfo and return tradable pairs"""
    try:
        resp = requests.get('https://api.binance.com/api/v3/exchangeInfo', timeout=15)
        resp.raise_for_status()
        data = resp.json()
        tradable = {}
        for symbol_info in data.get('symbols', []):
            if symbol_info.get('status') == 'TRADING':
                tradable[symbol_info['symbol']] = True
        print(f"[Binance ExchangeInfo] ✅ Cached {len(tradable)} tradable pairs")
        return tradable
    except Exception as e:
        print(f"[Binance ExchangeInfo] ❌ Error: {e}")
        return {}


@lru_cache(maxsize=1)
def get_kucoin_symbols():
    """Fetch KuCoin symbols and return tradable pairs"""
    try:
        resp = requests.get('https://api.kucoin.com/api/v2/symbols', timeout=15)
        resp.raise_for_status()
        data = resp.json()
        tradable = {}
        for symbol_info in data.get('data', []):
            if symbol_info.get('enableTrading') == True:
                # Convert KuCoin format (BTC-USDT) to standard format (BTCUSDT)
                pair = symbol_info['name'].replace('-', '')
                tradable[pair] = True
        print(f"[KuCoin Symbols] ✅ Cached {len(tradable)} tradable pairs")
        return tradable
    except Exception as e:
        print(f"[KuCoin Symbols] ❌ Error: {e}")
        return {}


@lru_cache(maxsize=1)
def get_mexc_exchange_info():
    """Fetch MEXC exchangeInfo and return tradable pairs"""
    try:
        resp = requests.get('https://api.mexc.com/api/v3/exchangeInfo', timeout=15)
        resp.raise_for_status()
        data = resp.json()
        tradable = {}
        for symbol_info in data.get('symbols', []):
            if symbol_info.get('isSpotTradingAllowed') == True:
                tradable[symbol_info['symbol']] = True
        print(f"[MEXC ExchangeInfo] ✅ Cached {len(tradable)} tradable pairs")
        return tradable
    except Exception as e:
        print(f"[MEXC ExchangeInfo] ❌ Error: {e}")
        return {}


@lru_cache(maxsize=1)
def get_bitget_symbols():
    """Fetch Bitget symbols and return tradable pairs"""
    try:
        resp = requests.get('https://api.bitget.com/api/v2/spot/public/symbols', timeout=15)
        resp.raise_for_status()
        data = resp.json()
        tradable = {}
        if data.get('code') == '00000':
            for symbol_info in data.get('data', []):
                if symbol_info.get('status') == 'online':
                    tradable[symbol_info['symbol']] = True
        print(f"[Bitget Symbols] ✅ Cached {len(tradable)} tradable pairs")
        return tradable
    except Exception as e:
        print(f"[Bitget Symbols] ❌ Error: {e}")
        return {}


@lru_cache(maxsize=1)
def get_okx_instruments():
    """Fetch OKX instruments and return tradable pairs"""
    try:
        resp = requests.get('https://www.okx.com/api/v5/public/instruments?instType=SPOT', timeout=15)
        resp.raise_for_status()
        data = resp.json()
        tradable = {}
        if data.get('code') == '0':
            for instrument in data.get('data', []):
                if instrument.get('state') == 'live':
                    # Convert OKX format (BTC-USDT) to standard format (BTCUSDT)
                    pair = instrument['instId'].replace('-', '')
                    tradable[pair] = True
        print(f"[OKX Instruments] ✅ Cached {len(tradable)} tradable pairs")
        return tradable
    except Exception as e:
        print(f"[OKX Instruments] ❌ Error: {e}")
        return {}


@lru_cache(maxsize=1)
def get_bybit_instruments():
    """Fetch Bybit instruments and return tradable pairs"""
    try:
        resp = requests.get('https://api.bybit.com/v5/market/instruments-info?category=spot', timeout=15)
        resp.raise_for_status()
        data = resp.json()
        tradable = {}
        if data.get('retCode') == 0:
            for instrument in data.get('result', {}).get('list', []):
                if instrument.get('status') == 'Trading':
                    tradable[instrument['symbol']] = True
        print(f"[Bybit Instruments] ✅ Cached {len(tradable)} tradable pairs")
        return tradable
    except Exception as e:
        print(f"[Bybit Instruments] ❌ Error: {e}")
        return {}


@lru_cache(maxsize=1)
def get_gateio_currency_pairs():
    """Fetch Gate.io currency pairs and return tradable pairs"""
    try:
        resp = requests.get('https://api.gate.io/api/v4/spot/currency_pairs', timeout=15)
        resp.raise_for_status()
        data = resp.json()
        tradable = {}
        for pair_info in data:
            if pair_info.get('trade_status') == 'tradable':
                # Convert Gate.io format (BTC_USDT) to standard format (BTCUSDT)
                pair = pair_info['id'].replace('_', '')
                tradable[pair] = True
        print(f"[Gate.io Currency Pairs] ✅ Cached {len(tradable)} tradable pairs")
        return tradable
    except Exception as e:
        print(f"[Gate.io Currency Pairs] ❌ Error: {e}")
        return {}


def is_pair_tradable_on_exchange(pair, exchange_name):
    """
    Check if a pair is tradable on a specific exchange using SPOT API
    
    Args:
        pair: Trading pair (e.g., "BTCUSDT")
        exchange_name: Name of exchange (e.g., "Binance")
    
    Returns:
        bool: True if pair is tradable, False otherwise
    """
    try:
        if exchange_name == "Binance":
            tradable = get_binance_exchange_info()
            return pair in tradable
        
        elif exchange_name == "KuCoin":
            tradable = get_kucoin_symbols()
            return pair in tradable
        
        elif exchange_name == "MEXC":
            tradable = get_mexc_exchange_info()
            return pair in tradable
        
        elif exchange_name == "Bitget":
            tradable = get_bitget_symbols()
            return pair in tradable
        
        elif exchange_name == "OKX":
            tradable = get_okx_instruments()
            return pair in tradable
        
        elif exchange_name == "Bybit":
            tradable = get_bybit_instruments()
            return pair in tradable
        
        elif exchange_name == "Gate.io":
            tradable = get_gateio_currency_pairs()
            return pair in tradable
        
        # For other exchanges, return True (assume tradable)
        return True
    
    except Exception as e:
        print(f"[DEBUG] Error checking tradability for {pair} on {exchange_name}: {e}")
        return True  # Default to True if API fails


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
