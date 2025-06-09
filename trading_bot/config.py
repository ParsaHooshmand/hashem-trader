# trading_bot/config.py

# Simulated trading environment settings
SIMULATED_SYMBOLS = ['BTC/USD_SIM', 'ETH/USD_SIM']  # List of symbols to trade in simulation
INITIAL_CAPITAL = 10000.0  # Starting capital for simulation in quote currency (e.g., USD)

# Logging configuration
LOG_LEVEL = 'INFO'  # Possible values: 'DEBUG', 'INFO', 'WARNING', 'ERROR', 'CRITICAL'
LOG_FORMAT = '%(asctime)s - %(name)s - %(levelname)s - %(message)s' # Format for log messages

# API credentials (placeholder - DO NOT COMMIT REAL KEYS TO VERSION CONTROL)
# These would be used if connecting to a real exchange.
API_KEY = 'YOUR_API_KEY_HERE'
API_SECRET = 'YOUR_API_SECRET_HERE'

# Exchange/Brokerage specific settings (example)
# BASE_URL = 'https://api.pro.coinbase.com' # Example for Coinbase Pro
# SANDBOX_BASE_URL = 'https://api-public.sandbox.pro.coinbase.com' # Example for Coinbase Pro Sandbox

# Strategy specific parameters
# These can be expanded based on the strategies you implement.
# Example for a Moving Average Crossover strategy:
# SHORT_WINDOW = 20 # Short-term moving average window
# LONG_WINDOW = 50  # Long-term moving average window

# Example for RSI strategy:
# RSI_PERIOD = 14
# RSI_OVERBOUGHT = 70
# RSI_OVERSOLD = 30

# Risk Management Settings
MAX_POSITION_SIZE_PERCENT = 0.1 # Maximum 10% of capital per trade
# STOP_LOSS_PERCENT = 0.02 # 2% stop loss -- This was an example, can be removed or kept if used differently
# TAKE_PROFIT_PERCENT = 0.05 # 5% take profit -- This was an example

# Capital Management Settings
RISK_PER_TRADE_PERCENT = 0.01  # Risk 1% of current cash equity per trade
DEFAULT_RISK_REWARD_RATIO = 2.0  # Desired risk-reward ratio (e.g., 2.0 means TP is 2x risk distance from entry)
MIN_STOP_LOSS_PERCENTAGE = 0.005 # Minimum 0.5% stop loss from entry price, as a fallback if candle-based SL is too tight or invalid

# MetaTrader 5 Specific Settings
MT5_TIMEFRAME = "M1"  # Default timeframe for MT5 data fetching (e.g., "M1", "M5", "H1", "D1")
MT5_MAGIC_NUMBER = 234567  # Magic number for orders sent by this bot
MT5_SLIPPAGE = 10      # Acceptable slippage in points for MT5 order execution
# DATA_SOURCE = "simulated" # Or "mt5". TradingBot can use this to set its mode.
                           # This can also be set/overridden by the Flask app's UI config.

# Bot operational settings
NUM_CANDLES_FOR_STRATEGY = 50 # Default number of candles to fetch for strategy analysis
BOT_LOOP_INTERVAL_SECONDS = 60 # How often the bot's main loop runs (for live/MT5 mode)


print("config.py loaded: All configuration variables are set.")
