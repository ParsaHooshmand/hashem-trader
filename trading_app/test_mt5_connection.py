# trading_app/test_mt5_connection.py
# This script attempts to connect to a running MetaTrader 5 terminal,
# retrieve some data, and then disconnect.
#
# Prerequisites:
# 1. MetaTrader 5 Terminal must be installed and running on the same machine (or accessible via network if supported).
# 2. The account must be logged in within the MT5 terminal.
# 3. The 'MetaTrader5' Python library must be installed in the Python environment.
#    (Note: Installation failed in the current environment, so this script is for reference
#     and use in an environment where the library is available and MT5 terminal is running.)
# 4. In MT5 Terminal: Tools > Options > Expert Advisors > Allow Algorithmic Trading and Allow DLL imports.

try:
    import MetaTrader5 as mt5
    print("MetaTrader5 library imported successfully (this might be deceptive if previous install failed).")
except ImportError:
    print("Failed to import MetaTrader5 library. Please ensure it is installed correctly.")
    print("You can try: pip install MetaTrader5")
    mt5 = None # Set to None so later checks fail gracefully

import time
import datetime # For formatting MT5 timestamps

def run_mt5_test():
    if not mt5:
        print("MetaTrader5 library is not available. Cannot run test.")
        return

    print("Attempting to initialize MetaTrader 5 terminal connection...")
    # Initialize connection to the MetaTrader 5 terminal
    if not mt5.initialize():
        print(f"mt5.initialize() failed, error code: {mt5.last_error()}")
        print("Ensure the MetaTrader 5 terminal is running and 'Allow Algorithmic Trading' is enabled.")
        return

    print("MetaTrader 5 terminal initialized successfully.")

    try:
        # Display Terminal and Connection Info
        terminal_info = mt5.terminal_info()
        if terminal_info:
            print("\n--- Terminal Info ---")
            print(f"Terminal Name: {terminal_info.name}")
            print(f"Company: {terminal_info.company}")
            print(f"Path: {terminal_info.path}")
            print(f"Build: {terminal_info.build}")
            # print(f"Connected: {terminal_info.connected}") # Usually True if initialize worked
            # print(f" торговля разрешена: {terminal_info.trade_allowed}") # Trade allowed
            # print(f" торговля с советниками разрешена: {terminal_info.tradeapi_enabled}") # Algo trading allowed
        else:
            print("Failed to get terminal_info:", mt5.last_error())

        version = mt5.version()
        if version:
            print(f"\nMetaTrader 5 Version: {version[0]}.{version[1]} (Build {version[2]})")
        else:
            print("Failed to get version info:", mt5.last_error())

        # Fetch Account Information
        print("\n--- Account Info ---")
        account_info = mt5.account_info()
        if account_info:
            print(f"Login: {account_info.login}")
            print(f"Server: {account_info.server}")
            print(f"Balance: {account_info.balance} {account_info.currency}")
            print(f"Equity: {account_info.equity} {account_info.currency}")
            print(f"Profit: {account_info.profit} {account_info.currency}")
            print(f"Leverage: {account_info.leverage}")
            print(f"Company: {account_info.company}")
        else:
            print(f"Failed to get account_info: {mt5.last_error()}")

        # Fetch Tick Data for Symbols
        print("\n--- Tick Data ---")
        symbols_to_test = ["EURUSD", "GBPUSD", "USDJPY", "BTCUSD"] # Adjust based on your broker

        for symbol in symbols_to_test:
            print(f"\nFetching tick for {symbol}...")
            # Ensure symbol is available
            selected = mt5.symbol_select(symbol, True)
            if not selected:
                print(f"Could not select {symbol} (it might not be in MarketWatch or is unavailable). Trying to get tick anyway...")

            # Attempt to get symbol info (availability)
            symbol_info = mt5.symbol_info(symbol)
            if not symbol_info:
                print(f"Symbol {symbol} not found or not available from broker.")
                continue # Skip to next symbol

            tick = mt5.symbol_info_tick(symbol)
            if tick:
                # MT5 time is usually Unix timestamp (seconds)
                dt_time = datetime.datetime.fromtimestamp(tick.time).strftime('%Y-%m-%d %H:%M:%S')
                print(f"  Symbol: {tick.symbol if hasattr(tick, 'symbol') else symbol}") # Some versions might not have .symbol in tick
                print(f"  Time: {dt_time} (Broker Time)")
                print(f"  Bid: {tick.bid}")
                print(f"  Ask: {tick.ask}")
                print(f"  Last: {tick.last if hasattr(tick, 'last') else 'N/A'}")
                print(f"  Volume: {tick.volume if hasattr(tick, 'volume') else 'N/A'}")
            else:
                print(f"  Failed to get tick for {symbol}: {mt5.last_error()}")
                print(f"  Ensure '{symbol}' is enabled in your MetaTrader MarketWatch.")

        # Fetch a few historical bars for a symbol
        print("\n--- Historical Rates (EURUSD M1, last 5 bars) ---")
        rates_symbol = "EURUSD"
        try:
            rates = mt5.copy_rates_from_pos(rates_symbol, mt5.TIMEFRAME_M1, 0, 5)
            if rates is not None and len(rates) > 0:
                for i, rate in enumerate(rates):
                    # MT5 rate['time'] is a Unix timestamp
                    rate_time = datetime.datetime.fromtimestamp(rate['time']).strftime('%Y-%m-%d %H:%M:%S')
                    print(f"  Bar {i}: Time={rate_time}, O={rate['open']}, H={rate['high']}, L={rate['low']}, C={rate['close']}, Vol={rate['tick_volume']}")
            elif rates is None:
                 print(f"Failed to fetch rates for {rates_symbol}: {mt5.last_error()}")
            else: # rates is empty list
                print(f"No historical rates returned for {rates_symbol} (is chart data available in terminal?).")
        except Exception as e:
            print(f"Error during copy_rates_from_pos for {rates_symbol}: {e}")


    except Exception as e:
        print(f"An error occurred during MT5 operations: {e}")
    finally:
        # Shutdown connection to the MetaTrader 5 terminal
        print("\nShutting down MetaTrader 5 connection...")
        mt5.shutdown()
        print("MetaTrader 5 connection closed.")

if __name__ == "__main__":
    print("Running MetaTrader 5 Connection Test Script...")
    print("IMPORTANT: This script requires a running MetaTrader 5 terminal instance.")
    print("The 'MetaTrader5' Python library installation failed in the current environment.")
    print("This script is provided for reference and use in a suitable environment.\n")

    # We can still call run_mt5_test() to see the initial error messages
    # or how it behaves if the import was faked/mocked.
    run_mt5_test()
