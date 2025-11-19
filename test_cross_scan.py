import json
from exchanges import (
    get_binance_prices, get_kucoin_prices, get_kraken_prices, get_bybit_prices,
    get_okx_prices, get_huobi_prices, get_gate_prices, get_bitget_prices, get_mexc_prices
)
from utils import scan_arbitrage, format_opportunity

with open('config.json') as f:
    config = json.load(f)

MIN_PROFIT = float(config.get('MIN_PROFIT', 1))
MIN_PROFIT_PCT = float(config.get('MIN_PROFIT_PCT', 0.5))
FEES = config.get('FEES', {})
EXCHANGES = ["Binance", "KuCoin", "Kraken", "Bybit", "OKX", "Huobi", "Gate.io", "Bitget", "MEXC"]

all_prices = {}
exchange_functions = {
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

for ex in EXCHANGES:
    func = exchange_functions.get(ex)
    if func:
        try:
            all_prices[ex] = func()
        except Exception as e:
            print(f"Error fetching prices for {ex}: {e}")
    else:
        print(f"No price function for {ex}")

try:
    opps = scan_arbitrage(
        all_prices,
        min_profit=MIN_PROFIT,
        fees=FEES,
        min_profit_pct=MIN_PROFIT_PCT
    )
except Exception as e:
    print(f"Error during arbitrage scan: {e}")
    opps = []

if opps:
    print(f"Found {len(opps)} arbitrage opportunities:")
    print("-----------------------")
    for op in opps:
        print(format_opportunity(op))
        print()
else:
    print("No arbitrage opportunities found.")
