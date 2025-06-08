from bot.core import TradingBot
from bot.data_handler import DataHandler
# from bot.strategies.simple_strategy import SimpleStrategy # Commented out
from bot.strategies.heikin_ashi_strategy import HeikinAshiTrendStrategy # New Strategy
from bot.order_manager import OrderManager # Use the new OrderManager
import config # Use the new config.py

# PlaceholderOrderManager class definition removed as it's replaced by the actual OrderManager.

# PlaceholderConfig class has been removed and its functionality is now in config.py

if __name__ == '__main__':
    print("Initializing trading bot components...")

    # 1. Initialize Configuration
    # config_obj = PlaceholderConfig() # Old placeholder
    # Now we use the imported config module directly.
    # The TradingBot's __init__ expects an object with attributes,
    # which the config module provides.
    config_obj = config

    # 2. Initialize Data Handler
    data_handler = DataHandler()

    # 3. Initialize Strategy
    # simple_strategy = SimpleStrategy() # Old
    strategy = HeikinAshiTrendStrategy() # New
    print(f"Using strategy: {type(strategy).__name__}")

    # 4. Initialize Order Manager
    # order_manager = PlaceholderOrderManager() # Old placeholder
    order_manager = OrderManager(initial_capital=config.INITIAL_CAPITAL)


    print("\nAll components initialized.\n")

    # 5. Create TradingBot instance
    # The TradingBot's __init__ expects: config, data_handler, strategy, order_manager
    bot = TradingBot(
        config=config, # Pass the imported config module
        data_handler=data_handler,
        strategy=strategy, # Use the new strategy instance
        order_manager=order_manager,
        data_mode="heikin_ashi"  # Specify Heikin Ashi data mode
    )

    print("\n--- Starting Live/Simulated Trading Bot ---")
    try:
        # bot.start()  # This will run the live/simulated bot
        print("Live/Simulated bot run is commented out to focus on backtesting.")
    except Exception as e:
        print(f"An error occurred during bot operation: {e}")
    finally:
        print("\nLive/Simulated bot run finished or was skipped.")

    # --- Running Backtest ---
    print("\n--- Running Backtest ---")
    # Ensure necessary imports for Backtester are here or at the top
    from bot.backtester import Backtester
    from bot.strategies.heikin_ashi_strategy import HeikinAshiTrendStrategy # Already imported for live bot

    # Ensure SIMULATED_SYMBOLS[0] in config is appropriate for the historical data
    # e.g., if historical_data.csv is for BTC/USD, config.SIMULATED_SYMBOLS[0] should reflect that
    # For now, we assume config.SIMULATED_SYMBOLS[0] is the target symbol for backtest.

    # Check if historical data file exists before attempting to run backtester
    import os
    historical_data_file = 'data/historical_data.csv' # Path relative to trading_bot directory

    if os.path.exists(historical_data_file):
        backtester = Backtester(
            strategy_class=HeikinAshiTrendStrategy, # Or any other strategy class
            config=config, # Pass the main config object
            initial_capital=config.INITIAL_CAPITAL,
            historical_data_path=historical_data_file,
            strategy_data_mode='heikin_ashi' # Or 'standard' depending on strategy needs
        )
        backtester.run()
    else:
        print(f"Historical data file not found at {historical_data_file}. Skipping backtest.")

    print("\n--- All Operations Finished ---")
