import time
import os
import json
import importlib
import asyncio

# All imports at the top
from exchanges import (
    get_binance_prices, get_kucoin_prices, get_kraken_prices, get_bybit_prices,
    get_okx_prices, get_huobi_prices, get_gate_prices, get_bitget_prices, get_mexc_prices
)
from utils import (
    scan_arbitrage, format_opportunity, scan_triangular_arbitrage, format_triangular_opportunity,
    verify_token_coingecko, compare_prices
)

# Load config
with open('config.json') as f:
    config = json.load(f)

TELEGRAM_TOKEN = config.get('TELEGRAM_TOKEN')
CHAT_ID = config.get('CHAT_ID')

# Try to import telegram Bot; if unavailable, use a simple stub that prints messages.
Bot = None
try:
    Bot = importlib.import_module('telegram').Bot
except Exception:
    class Bot:
        def __init__(self, token=None):
            self.token = token

        def send_message(self, chat_id=None, text=None):
            print(f"[telegram stub] chat_id={chat_id} message=\n{text}\n")

bot = Bot(token=TELEGRAM_TOKEN)

SCAN_INTERVAL = int(os.environ.get('SCAN_INTERVAL', 15))
MIN_PROFIT = float(os.environ.get('MIN_PROFIT', 1))
MIN_PROFIT_PCT = float(os.environ.get('MIN_PROFIT_PCT', config.get('MIN_PROFIT_PCT', 0.1)))
SINGLE_RUN = os.environ.get('SINGLE_RUN', '0') in ('1', 'true', 'True')

# Bot State - Now per-user dictionary
# Structure: {user_id: {settings}}
user_states = {}

# Exchange function mapping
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

def get_user_state(user_id):
    """Get or initialize user state"""
    if user_id not in user_states:
        user_states[user_id] = {
            "scanning": False,
            "min_profit_pct": MIN_PROFIT_PCT,
            "pairs": None,  # None means all pairs
            "exchanges": ["Binance", "KuCoin", "Kraken", "Bybit", "OKX", "Huobi", "Gate.io", "Bitget", "MEXC"],
            "triangular_exchange": "Binance",  # Default exchange for triangular arbitrage
            "country": "Ghana",  # Default country
            "min_volume_usd": 10000,  # Minimum 24h volume in USD to include
        }
    return user_states[user_id]


def main_loop(single_run=False):
    """Main scanning loop for continuous operation"""
    while True:
        try:
            all_prices = {}
            for exchange, func in EXCHANGE_FUNCTIONS.items():
                try:
                    all_prices[exchange] = func()
                except Exception as e:
                    print(f"Error fetching {exchange} prices: {e}")

            fees = config.get('FEES', {})
            opps = scan_arbitrage(all_prices, min_profit=MIN_PROFIT, fees=fees, min_profit_pct=MIN_PROFIT_PCT)
            
            for op in opps:
                msg = format_opportunity(op)
                try:
                    bot.send_message(chat_id=CHAT_ID, text=msg)
                except Exception as e:
                    print(f"Failed to send message: {e}")
                    print(msg)

            if not opps:
                print("No opportunities found. Scanning...")

        except Exception as e:
            print(f"Error in main loop: {e}")

        if single_run:
            break

        time.sleep(SCAN_INTERVAL)


# --- Telegram Bot Command Handlers ---

async def start(update, context):
    """Welcome message and menu"""
    user_id = update.effective_user.id
    get_user_state(user_id)  # Initialize user state
    
    menu = (
        "Welcome to the Arbitrage Bot! 🤖\n\n"
        "Commands:\n"
        "/cross - Start cross-exchange arbitrage scan\n"
        "/triangular - Start triangular arbitrage scan\n"
        "/verify - Check if a token is real (CoinGecko verification)\n"
        "/setthreshold - Set minimum profit %\n"
        "/setpairs - Select trading pairs\n"
        "/setexchanges - Set which exchanges to compare (for cross-exchange)\n"
        "/settriangularexchange - Set exchange for triangular arbitrage\n"
        "/setcountry - Set your country (default: Ghana)\n"
        "/setvolume - Set minimum 24h volume in USD (default: $10,000)\n"
        "/stop - Stop all scanning\n"
        "/status - Show settings + running scans\n"
        "/help - How to use the bot"
    )
    await context.bot.send_message(chat_id=update.effective_chat.id, text=menu)


async def help_cmd(update, context):
    """Help information"""
    help_text = (
        "📖 How to use the bot:\n\n"
        "1. Use /cross to scan for arbitrage opportunities across different exchanges\n"
        "2. Use /triangular to scan for triangular arbitrage on a selected exchange\n"
        "3. Use /verify to check if a token is legitimate:\n"
        "   • /verify BTC\n"
        "   • /verify BETH\n"
        "4. Configure settings:\n"
        "   • /setthreshold - Set minimum profit percentage\n"
        "   • /setpairs - Filter by specific trading pairs\n"
        "   • /setexchanges - Choose which exchanges to monitor (for cross-exchange)\n"
        "   • /settriangularexchange - Choose exchange for triangular arbitrage\n"
        "5. Use /status to view current configuration\n"
        "6. Use /stop to halt scanning\n\n"
        "⚠️ Note: Each user has their own independent settings!\n"
        "✅ Always verify tokens before trading!\n"
        "The bot will notify you when profitable opportunities are found!"
    )
    await context.bot.send_message(chat_id=update.effective_chat.id, text=help_text)


async def cross(update, context):
    """Cross-exchange arbitrage scan"""
    user_id = update.effective_user.id
    user_state = get_user_state(user_id)
    user_state["scanning"] = True
    
    await context.bot.send_message(
        chat_id=update.effective_chat.id, 
        text="🔍 Scanning for cross-exchange arbitrage opportunities..."
    )
    
    try:
        exchanges_to_use = user_state["exchanges"]
        all_prices = {}
        errors = []
        success_info = []
        min_volume = user_state.get("min_volume_usd", 10000)
        
        # Fetch prices from selected exchanges
        for exchange in exchanges_to_use:
            func = EXCHANGE_FUNCTIONS.get(exchange)
            if func:
                try:
                    print(f"[DEBUG] Fetching prices from {exchange}...")
                    # Pass min_volume parameter if the function accepts it
                    try:
                        prices = func(min_volume_usd=min_volume)  # Call with volume filter
                    except TypeError:
                        # Fallback for exchanges that don't support volume filtering
                        prices = func()
                    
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
                    import traceback
                    traceback.print_exc()
            else:
                error_msg = f"⚠️ No price function for {exchange}"
                errors.append(error_msg)
                print(error_msg)
        
        # Send status update
        status_msg_lines = ["📊 Exchange Fetch Status:", "━━━━━━━━━━━━━━━━━━━━━"]
        status_msg_lines.extend(success_info)
        if errors:
            status_msg_lines.append("\n⚠️ Issues:")
            status_msg_lines.extend(errors)
        
        await context.bot.send_message(
            chat_id=update.effective_chat.id, 
            text="\n".join(status_msg_lines)
        )
        
        # Check if we have at least 2 exchanges to compare
        if len(all_prices) < 2:
            await context.bot.send_message(
                chat_id=update.effective_chat.id, 
                text="❌ Need at least 2 exchanges with valid data to find arbitrage opportunities."
            )
            return
        
        print(f"[DEBUG] Running arbitrage scan with {len(all_prices)} exchanges")
        print(f"[DEBUG] Exchanges: {list(all_prices.keys())}")
        
        # Scan for arbitrage opportunities
        fees = config.get('FEES', {})
        opps = scan_arbitrage(
            all_prices,
            min_profit=MIN_PROFIT,
            fees=fees,
            min_profit_pct=user_state["min_profit_pct"]
        )
        
        print(f"[DEBUG] Found {len(opps)} opportunities before filtering")
        
        # Filter by selected pairs if specified
        if user_state["pairs"]:
            opps = [op for op in opps if op["symbol"] in user_state["pairs"]]
            print(f"[DEBUG] After pair filtering: {len(opps)} opportunities")
        
        if opps:
            # Sort by profit descending
            opps_sorted = sorted(opps, key=lambda x: x['profit'], reverse=True)
            await context.bot.send_message(
                chat_id=update.effective_chat.id, 
                text=f"✅ Found {len(opps_sorted)} arbitrage opportunities:"
            )
            
            for op in opps_sorted:
                msg = (
                    f"💰 {op['symbol']}\n"
                    f"📊 Buy: {op['buy_exchange']} @ ${op['buy_price']:.8f} (fee {op['buy_fee']*100:.2f}%)\n"
                    f"📈 Sell: {op['sell_exchange']} @ ${op['sell_price']:.8f} (fee {op['sell_fee']*100:.2f}%)\n"
                    f"💵 Profit: ${op['profit']:.2f} ({op['profit_pct']:.2f}%)"
                )
                await context.bot.send_message(chat_id=update.effective_chat.id, text=msg)
        else:
            await context.bot.send_message(
                chat_id=update.effective_chat.id, 
                text="❌ No arbitrage opportunities found matching your criteria."
            )
            
    except Exception as e:
        error_msg = f"❌ Error during scan: {type(e).__name__} - {str(e)}"
        await context.bot.send_message(chat_id=update.effective_chat.id, text=error_msg)
        print(f"[ERROR] {error_msg}")
        import traceback
        traceback.print_exc()


async def triangular(update, context):
    """Triangular arbitrage scan on selected exchanges with fee-aware calculation"""
    user_id = update.effective_user.id
    user_state = get_user_state(user_id)
    
    await context.bot.send_message(
        chat_id=update.effective_chat.id, 
        text="🔺 Scanning for triangular arbitrage opportunities on all exchanges..."
    )
    
    try:
        exchanges_to_scan = user_state["exchanges"]
        fees = config.get('FEES', {})
        all_opps = []
        
        for exchange in exchanges_to_scan:
            price_func = EXCHANGE_FUNCTIONS.get(exchange)
            if not price_func:
                print(f"[DEBUG] No price function for {exchange}")
                continue
            
            try:
                print(f"[DEBUG] Scanning {exchange} for triangular opportunities...")
                prices = price_func()  # Call synchronous function
                
                if not prices:
                    print(f"[DEBUG] No prices from {exchange}")
                    continue
                
                # Scan for triangular arbitrage
                exchange_opps = scan_triangular_arbitrage(
                    {exchange: prices},
                    exchange,
                    min_profit_pct=user_state["min_profit_pct"],
                    fees=fees,
                    initial_amount=1.0
                )
                
                if exchange_opps:
                    all_opps.extend([(exchange, opp) for opp in exchange_opps])
                    print(f"[DEBUG] Found {len(exchange_opps)} opportunities on {exchange}")
                    
            except Exception as e:
                error_msg = f"❌ Error scanning {exchange}: {type(e).__name__} - {str(e)}"
                await context.bot.send_message(chat_id=update.effective_chat.id, text=error_msg)
                print(f"[ERROR] {error_msg}")
                continue
        
        if all_opps:
            # Sort by profit descending
            all_opps_sorted = sorted(all_opps, key=lambda x: x[1]['profit_pct'], reverse=True)
            
            await context.bot.send_message(
                chat_id=update.effective_chat.id,
                text=f"✅ Found {len(all_opps_sorted)} triangular opportunities:"
            )
            
            for exchange, opp in all_opps_sorted:
                msg = format_triangular_opportunity(opp)
                await context.bot.send_message(chat_id=update.effective_chat.id, text=msg)
        else:
            await context.bot.send_message(
                chat_id=update.effective_chat.id,
                text="❌ No triangular arbitrage opportunities found matching your criteria."
            )
            
    except Exception as e:
        error_msg = f"❌ Error during triangular scan: {type(e).__name__} - {str(e)}"
        await context.bot.send_message(chat_id=update.effective_chat.id, text=error_msg)
        print(f"[ERROR] {error_msg}")
        import traceback
        traceback.print_exc()
            
    except Exception as e:
        error_msg = f"❌ Error: {type(e).__name__} - {str(e)}"
        await context.bot.send_message(
            chat_id=update.effective_chat.id, 
            text=error_msg
        )
        print(f"[ERROR] {error_msg}")
        import traceback
        traceback.print_exc()


def find_triangular_opportunities(prices, min_profit_pct):
    """Find triangular arbitrage opportunities"""
    opps = []
    pairs = list(prices.keys())
    
    # Build a graph of available conversions
    conversions = {}
    for pair in pairs:
        if len(pair) >= 6:  # Minimum length for a valid pair
            # Try to extract base and quote currencies
            # This is simplified - you'd need better pair parsing
            for split_point in range(3, len(pair)-2):
                base = pair[:split_point]
                quote = pair[split_point:]
                if base not in conversions:
                    conversions[base] = {}
                conversions[base][quote] = prices[pair]
    
    # Look for triangular paths
    for base in conversions:
        for mid in conversions.get(base, {}):
            for final in conversions.get(mid, {}):
                if final in conversions and base in conversions[final]:
                    try:
                        # Calculate profit for base -> mid -> final -> base
                        rate1 = conversions[base][mid]
                        rate2 = conversions[mid][final]
                        rate3 = conversions[final][base]
                        
                        final_amount = rate1 * rate2 * rate3
                        profit_pct = (final_amount - 1) * 100
                        
                        if profit_pct >= min_profit_pct:
                            opps.append({
                                'path': f"{base}→{mid}→{final}→{base}",
                                'profit_pct': profit_pct
                            })
                    except Exception:
                        continue
    
    return sorted(opps, key=lambda x: x['profit_pct'], reverse=True)


async def setthreshold(update, context):
    """Prompt for minimum profit threshold"""
    user_id = update.effective_user.id
    get_user_state(user_id)  # Ensure user state exists
    
    await context.bot.send_message(
        chat_id=update.effective_chat.id, 
        text="📊 Send the minimum profit percent (e.g., 0.5 for 0.5%)"
    )
    context.user_data["awaiting_threshold"] = True


async def setpairs(update, context):
    """Prompt for trading pairs"""
    user_id = update.effective_user.id
    get_user_state(user_id)  # Ensure user state exists
    
    await context.bot.send_message(
        chat_id=update.effective_chat.id, 
        text="💱 Send trading pairs (comma separated, e.g., BTCUSDT,ETHUSDT)\nSend 'ALL' to scan all pairs"
    )
    context.user_data["awaiting_pairs"] = True


async def setexchanges(update, context):
    """Prompt for exchanges"""
    user_id = update.effective_user.id
    get_user_state(user_id)  # Ensure user state exists
    
    available = ", ".join(EXCHANGE_FUNCTIONS.keys())
    await context.bot.send_message(
        chat_id=update.effective_chat.id, 
        text=f"🏦 Available exchanges:\n{available}\n\nSend comma-separated list (e.g., Binance,KuCoin)"
    )
    context.user_data["awaiting_exchanges"] = True


async def settriangularexchange(update, context):
    """Prompt for triangular arbitrage exchange selection"""
    user_id = update.effective_user.id
    user_state = get_user_state(user_id)
    
    available = ", ".join(EXCHANGE_FUNCTIONS.keys())
    current = user_state["triangular_exchange"]
    
    await context.bot.send_message(
        chat_id=update.effective_chat.id, 
        text=(
            f"🔺 Select exchange for triangular arbitrage:\n"
            f"Available: {available}\n\n"
            f"Current: {current}\n\n"
            f"Send exchange name (e.g., Binance)"
        )
    )
    context.user_data["awaiting_triangular_exchange"] = True


async def setcountry(update, context):
    """Prompt for country setting"""
    user_id = update.effective_user.id
    user_state = get_user_state(user_id)
    current = user_state.get("country", "Ghana")
    
    await context.bot.send_message(
        chat_id=update.effective_chat.id,
        text=(
            f"🌍 Current country: {current}\n"
            f"Filters tokens based on regional availability\n\n"
            f"Send your country name (e.g., Ghana, Nigeria, USA)"
        )
    )
    context.user_data["awaiting_country"] = True


async def setvolume(update, context):
    """Prompt for minimum volume setting"""
    user_id = update.effective_user.id
    user_state = get_user_state(user_id)
    current = user_state.get("min_volume_usd", 10000)
    
    await context.bot.send_message(
        chat_id=update.effective_chat.id,
        text=(
            f"💰 Current minimum 24h volume: ${current:,.0f}\n"
            f"Filters out low-volume tokens (likely to be delisted)\n\n"
            f"Send volume in USD (e.g., 10000 for $10,000)"
        )
    )
    context.user_data["awaiting_volume"] = True


async def stop(update, context):
    """Stop scanning"""
    user_id = update.effective_user.id
    user_state = get_user_state(user_id)
    user_state["scanning"] = False
    
    await context.bot.send_message(
        chat_id=update.effective_chat.id, 
        text="⏹️ Stopped all scans."
    )


async def status(update, context):
    """Show current configuration"""
    user_id = update.effective_user.id
    user_state = get_user_state(user_id)
    
    status_msg = (
        f"⚙️ Your Configuration (User ID: {user_id}):\n"
        "━━━━━━━━━━━━━━━━━━━━━\n"
        f"🔄 Scanning: {'ON' if user_state['scanning'] else 'OFF'}\n"
        f"💰 Min Profit %: {user_state['min_profit_pct']}\n"
        f"💱 Pairs: {', '.join(user_state['pairs']) if user_state['pairs'] else 'ALL'}\n"
        f"🏦 Cross-Exchange: {', '.join(user_state['exchanges'])}\n"
        f"🔺 Triangular Exchange: {user_state['triangular_exchange']}\n"
        f"🌍 Country: {user_state.get('country', 'Ghana')}\n"
        f"💵 Min 24h Volume: ${user_state.get('min_volume_usd', 10000):,.0f}"
    )
    await context.bot.send_message(chat_id=update.effective_chat.id, text=status_msg)


async def verify(update, context):
    """Verify token existence and details via CoinGecko"""
    if not context.args:
        await context.bot.send_message(
            chat_id=update.effective_chat.id,
            text=(
                "❓ Token Verification Tool\n\n"
                "Usage: /verify SYMBOL [CHAIN]\n"
                "Example: /verify BETH\n"
                "Example: /verify USDC ethereum\n\n"
                "Checks CoinGecko for:\n"
                "✓ Token existence and legitimacy\n"
                "✓ Contract address\n"
                "✓ Market cap rank\n"
                "✓ Price comparison across exchanges\n"
            )
        )
        return
    
    token_symbol = context.args[0].upper()
    chain = context.args[1].lower() if len(context.args) > 1 else "ethereum"
    
    await context.bot.send_message(
        chat_id=update.effective_chat.id,
        text=f"🔍 Verifying {token_symbol} on {chain}..."
    )
    
    try:
        # Step 1: Check CoinGecko
        print(f"[DEBUG] Querying CoinGecko for {token_symbol}")
        cg_data = verify_token_coingecko(token_symbol, chain=chain)
        
        if not cg_data:
            await context.bot.send_message(
                chat_id=update.effective_chat.id,
                text=f"❌ Token '{token_symbol}' not found on CoinGecko\n\n"
                     f"This could mean:\n"
                     f"• Token doesn't exist\n"
                     f"• It's a very new/obscure token\n"
                     f"• It may be a scam or delisted\n\n"
                     f"⚠️ Be cautious about trading this token!"
            )
            return
        
        # Step 2: Fetch exchange prices
        print(f"[DEBUG] Fetching {token_symbol} prices from exchanges...")
        exchange_prices = {}
        for exchange, func in EXCHANGE_FUNCTIONS.items():
            try:
                prices = func()
                # Look for token pair in results (TOKENUSDT format)
                pair = f"{token_symbol}USDT"
                if pair in prices:
                    exchange_prices[exchange] = prices[pair]
            except:
                pass
        
        # Step 3: Compare prices
        if exchange_prices:
            price_analysis = compare_prices(token_symbol, exchange_prices, cg_data)
            
            # Format response
            msg_lines = [
                f"✅ Token Verified: {cg_data['name']} ({cg_data['symbol']})\n",
                f"🔗 CoinGecko: {cg_data['coingecko_url']}\n",
            ]
            
            if cg_data['contract_address']:
                msg_lines.append(f"📝 Contract: `{cg_data['contract_address']}`\n")
            
            if cg_data['market_cap_rank']:
                msg_lines.append(f"📊 Market Cap Rank: #{cg_data['market_cap_rank']}\n")
            
            msg_lines.append(f"\n💰 Price Analysis:\n")
            msg_lines.append(f"CoinGecko: ${price_analysis.get('coingecko_price', 'N/A')}\n")
            msg_lines.append(f"Avg Exchange: ${price_analysis['avg_price']:.8f}\n")
            msg_lines.append(f"Range: ${price_analysis['min_price']:.8f} - ${price_analysis['max_price']:.8f}\n")
            msg_lines.append(f"Spread: {price_analysis['price_spread_pct']:.2f}%\n")
            
            if 'price_deviation_pct' in price_analysis:
                deviation = price_analysis['price_deviation_pct']
                if abs(deviation) > 5:
                    msg_lines.append(f"⚠️ Deviation from CoinGecko: {deviation:+.2f}% (Large!)\n")
                else:
                    msg_lines.append(f"✓ Deviation from CoinGecko: {deviation:+.2f}%\n")
            
            msg_lines.append(f"\n🏢 Found on {len(exchange_prices)} exchanges:")
            for ex, price in sorted(exchange_prices.items()):
                msg_lines.append(f"  • {ex}: ${price:.8f}")
            
            msg_lines.append(f"\n✅ Token appears legitimate and is actively traded!")
            
            await context.bot.send_message(
                chat_id=update.effective_chat.id,
                text="\n".join(msg_lines)
            )
        else:
            # Token in CoinGecko but not in exchange prices
            msg_lines = [
                f"⚠️ Token Found on CoinGecko: {cg_data['name']} ({cg_data['symbol']})",
                f"\n🔗 CoinGecko: {cg_data['coingecko_url']}",
            ]
            
            if cg_data['contract_address']:
                msg_lines.append(f"\n📝 Contract: `{cg_data['contract_address']}`")
            
            if cg_data['market_cap_rank']:
                msg_lines.append(f"\n📊 Market Cap Rank: #{cg_data['market_cap_rank']}")
            
            msg_lines.append(f"\n\n⚠️ Not found on selected exchanges as {token_symbol}USDT")
            msg_lines.append(f"This could mean:")
            msg_lines.append(f"• The token uses a different symbol on exchanges")
            msg_lines.append(f"• Exchanges don't list this token")
            msg_lines.append(f"• Regional restrictions may apply")
            
            await context.bot.send_message(
                chat_id=update.effective_chat.id,
                text="\n".join(msg_lines)
            )
    
    except Exception as e:
        await context.bot.send_message(
            chat_id=update.effective_chat.id,
            text=f"❌ Error during verification: {str(e)}"
        )
        import traceback
        traceback.print_exc()


async def handle_message(update, context):
    """Handle text messages for interactive commands"""
    user_id = update.effective_user.id
    user_state = get_user_state(user_id)
    text = update.message.text.strip()
    
    # Handle threshold setting
    if context.user_data.get("awaiting_threshold"):
        try:
            val = float(text)
            if val < 0:
                raise ValueError("Profit percentage must be positive")
            user_state["min_profit_pct"] = val
            await context.bot.send_message(
                chat_id=update.effective_chat.id, 
                text=f"✅ Minimum profit percent set to {val}%"
            )
        except ValueError as e:
            await context.bot.send_message(
                chat_id=update.effective_chat.id, 
                text=f"❌ Invalid value: {e}\nPlease send a positive number like 0.5"
            )
        context.user_data["awaiting_threshold"] = False
        return
    
    # Handle pairs setting
    if context.user_data.get("awaiting_pairs"):
        if text.upper() == 'ALL':
            user_state["pairs"] = None
            await context.bot.send_message(
                chat_id=update.effective_chat.id, 
                text="✅ Now scanning ALL trading pairs"
            )
        else:
            pairs = [p.strip().upper() for p in text.split(",") if p.strip()]
            user_state["pairs"] = pairs
            await context.bot.send_message(
                chat_id=update.effective_chat.id, 
                text=f"✅ Pairs set to: {', '.join(pairs)}"
            )
        context.user_data["awaiting_pairs"] = False
        return
    
    # Handle exchanges setting
    if context.user_data.get("awaiting_exchanges"):
        exchanges = [e.strip() for e in text.split(",") if e.strip()]
        # Validate exchanges
        valid_exchanges = [e for e in exchanges if e in EXCHANGE_FUNCTIONS]
        if valid_exchanges:
            user_state["exchanges"] = valid_exchanges
            await context.bot.send_message(
                chat_id=update.effective_chat.id, 
                text=f"✅ Cross-exchange list set to: {', '.join(valid_exchanges)}"
            )
        else:
            await context.bot.send_message(
                chat_id=update.effective_chat.id, 
                text="❌ No valid exchanges found. Please check spelling."
            )
        context.user_data["awaiting_exchanges"] = False
        return
    
    # Handle triangular exchange setting
    if context.user_data.get("awaiting_triangular_exchange"):
        exchange = text.strip()
        if exchange in EXCHANGE_FUNCTIONS:
            user_state["triangular_exchange"] = exchange
            await context.bot.send_message(
                chat_id=update.effective_chat.id, 
                text=f"✅ Triangular arbitrage exchange set to: {exchange}"
            )
        else:
            available = ", ".join(EXCHANGE_FUNCTIONS.keys())
            await context.bot.send_message(
                chat_id=update.effective_chat.id, 
                text=f"❌ Invalid exchange. Available: {available}"
            )
        context.user_data["awaiting_triangular_exchange"] = False
        return
    
    # Handle country setting
    if context.user_data.get("awaiting_country"):
        country = text.strip().title()  # Capitalize first letter
        user_state["country"] = country
        await context.bot.send_message(
            chat_id=update.effective_chat.id,
            text=f"✅ Country set to: {country}"
        )
        context.user_data["awaiting_country"] = False
        return
    
    # Handle minimum volume setting
    if context.user_data.get("awaiting_volume"):
        try:
            volume = float(text.strip())
            if volume < 0:
                raise ValueError("Volume must be positive")
            user_state["min_volume_usd"] = volume
            await context.bot.send_message(
                chat_id=update.effective_chat.id,
                text=f"✅ Minimum 24h volume set to: ${volume:,.0f}\n"
                     f"⚠️ Tokens below this volume will be filtered out"
            )
        except ValueError as e:
            await context.bot.send_message(
                chat_id=update.effective_chat.id,
                text=f"❌ Invalid value: {e}\nPlease send a positive number like 10000"
            )
        context.user_data["awaiting_volume"] = False
        return


def run_telegram_bot():
    """Setup and run the Telegram bot"""
    try:
        from telegram.ext import Application, CommandHandler, MessageHandler, filters
    except ImportError:
        print("python-telegram-bot is not installed. Telegram bot features are disabled.")
        print("Install with: pip install python-telegram-bot")
        return

    app = Application.builder().token(TELEGRAM_TOKEN).build()

    # Add command handlers
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("cross", cross))
    app.add_handler(CommandHandler("triangular", triangular))
    app.add_handler(CommandHandler("verify", verify))
    app.add_handler(CommandHandler("setthreshold", setthreshold))
    app.add_handler(CommandHandler("setpairs", setpairs))
    app.add_handler(CommandHandler("setexchanges", setexchanges))
    app.add_handler(CommandHandler("settriangularexchange", settriangularexchange))
    app.add_handler(CommandHandler("setcountry", setcountry))
    app.add_handler(CommandHandler("setvolume", setvolume))
    app.add_handler(CommandHandler("stop", stop))
    app.add_handler(CommandHandler("status", status))
    app.add_handler(CommandHandler("help", help_cmd))
    
    # Add message handler for interactive inputs
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))

    print("🤖 Telegram bot is running...")
    print(f"📱 Bot token configured: {TELEGRAM_TOKEN[:10]}...")
    app.run_polling()


# --- Main Entrypoint ---
if __name__ == '__main__':
    if SINGLE_RUN:
        print("Running single scan iteration...")
        main_loop(single_run=True)
    else:
        print("Starting Telegram bot...")
        run_telegram_bot()