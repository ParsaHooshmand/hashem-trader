import datetime as dt # Renamed to avoid conflict with datetime class
from datetime import datetime, timezone # Keep this for specific fromtimestamp usage
import sys # For checking if MetaTrader5 is available

# Attempt to import MetaTrader5. If it fails, mt5 will be None.
try:
    import MetaTrader5 as mt5
    # If successful, mt5 module is now available globally in this script
    print("MetaTrader5 library imported successfully (actual functionality depends on runtime environment).")
except ImportError:
    print("WARNING: MetaTrader5 library not found. MT5 data fetching will not be available.")
    print("         Simulated data will be used if MT5 mode is requested.")
    mt5 = None # Define mt5 as None if import fails

class DataHandler:
    def __init__(self):
        print("DataHandler initialized.")
        self.mt5_connected = False

        # Define MT5 timeframe constants.
        # These are actual values from MetaTrader5.py.
        # Used if mt5 module itself is not available at runtime but code needs to be structured.
        self.MT5_TIMEFRAME_M1 = 1
        self.MT5_TIMEFRAME_M2 = 2
        self.MT5_TIMEFRAME_M3 = 3
        self.MT5_TIMEFRAME_M4 = 4
        self.MT5_TIMEFRAME_M5 = 5
        self.MT5_TIMEFRAME_M6 = 6
        self.MT5_TIMEFRAME_M10 = 10
        self.MT5_TIMEFRAME_M12 = 12
        self.MT5_TIMEFRAME_M15 = 15
        self.MT5_TIMEFRAME_M20 = 20
        self.MT5_TIMEFRAME_M30 = 30
        self.MT5_TIMEFRAME_H1 = 16385
        self.MT5_TIMEFRAME_H2 = 16386
        self.MT5_TIMEFRAME_H3 = 16387
        self.MT5_TIMEFRAME_H4 = 16388
        self.MT5_TIMEFRAME_H6 = 16390
        self.MT5_TIMEFRAME_H8 = 16392
        self.MT5_TIMEFRAME_H12 = 16396
        self.MT5_TIMEFRAME_D1 = 16408
        self.MT5_TIMEFRAME_W1 = 32769
        self.MT5_TIMEFRAME_MN1 = 49153

        self.mt5_timeframes = {
            "M1": self.MT5_TIMEFRAME_M1, "M2": self.MT5_TIMEFRAME_M2, "M3": self.MT5_TIMEFRAME_M3,
            "M4": self.MT5_TIMEFRAME_M4, "M5": self.MT5_TIMEFRAME_M5, "M6": self.MT5_TIMEFRAME_M6,
            "M10": self.MT5_TIMEFRAME_M10, "M12": self.MT5_TIMEFRAME_M12, "M15": self.MT5_TIMEFRAME_M15,
            "M20": self.MT5_TIMEFRAME_M20, "M30": self.MT5_TIMEFRAME_M30,
            "H1": self.MT5_TIMEFRAME_H1, "H2": self.MT5_TIMEFRAME_H2, "H3": self.MT5_TIMEFRAME_H3,
            "H4": self.MT5_TIMEFRAME_H4, "H6": self.MT5_TIMEFRAME_H6, "H8": self.MT5_TIMEFRAME_H8,
            "H12": self.MT5_TIMEFRAME_H12,
            "D1": self.MT5_TIMEFRAME_D1, "W1": self.MT5_TIMEFRAME_W1, "MN1": self.MT5_TIMEFRAME_MN1,
        }
        # If mt5 module was loaded, prefer its constants
        if mt5:
            self.mt5_timeframes = {
                "M1": mt5.TIMEFRAME_M1, "M2": mt5.TIMEFRAME_M2, "M3": mt5.TIMEFRAME_M3,
                "M4": mt5.TIMEFRAME_M4, "M5": mt5.TIMEFRAME_M5, "M6": mt5.TIMEFRAME_M6,
                "M10": mt5.TIMEFRAME_M10, "M12": mt5.TIMEFRAME_M12, "M15": mt5.TIMEFRAME_M15,
                "M20": mt5.TIMEFRAME_M20, "M30": mt5.TIMEFRAME_M30,
                "H1": mt5.TIMEFRAME_H1, "H2": mt5.TIMEFRAME_H2, "H3": mt5.TIMEFRAME_H3,
                "H4": mt5.TIMEFRAME_H4, "H6": mt5.TIMEFRAME_H6, "H8": mt5.TIMEFRAME_H8,
                "H12": mt5.TIMEFRAME_H12,
                "D1": mt5.TIMEFRAME_D1, "W1": mt5.TIMEFRAME_W1, "MN1": mt5.TIMEFRAME_MN1,
            }


    def connect_mt5(self) -> bool:
        if not mt5: # Check if mt5 module is available
            print("Cannot connect: MetaTrader5 library not imported/available.")
            return False
        if self.mt5_connected:
            return True
        try:
            print("Attempting to initialize MT5 connection...")
            if mt5.initialize():
                self.mt5_connected = True
                print("MetaTrader 5 initialized successfully.")
                term_info = mt5.terminal_info()
                if term_info:
                    print(f"Connected to MT5 Terminal: {term_info.name}, Company: {term_info.company}")
                return True
            else:
                print(f"Failed to initialize MT5: {mt5.last_error()}")
                self.mt5_connected = False
                return False
        except Exception as e:
            print(f"Exception during MT5 initialization: {e}")
            self.mt5_connected = False
            return False

    def disconnect_mt5(self):
        if not mt5: return # MT5 library not available
        if self.mt5_connected:
            print("Shutting down MT5 connection...")
            mt5.shutdown()
            self.mt5_connected = False
            print("MetaTrader 5 connection closed.")

    def get_ohlcv_from_mt5(self, symbol: str, timeframe_str: str, count: int) -> list[dict]:
        if not self.connect_mt5(): # Ensures connection is attempted
            print("MT5 not connected. Cannot fetch OHLCV data.")
            return []

        mt5_tf = self.mt5_timeframes.get(timeframe_str.upper())
        if mt5_tf is None:
            print(f"Invalid timeframe string: {timeframe_str}. Supported values: {list(self.mt5_timeframes.keys())}")
            return []

        print(f"Fetching {count} rates for {symbol} on timeframe {timeframe_str} (ID: {mt5_tf}) from MT5...")
        try:
            rates = mt5.copy_rates_from_pos(symbol, mt5_tf, 0, count)
        except Exception as e: # Catch potential errors if symbol/tf invalid at MT5 level
            print(f"Error calling mt5.copy_rates_from_pos: {e}")
            return []

        if rates is None:
            print(f"Failed to fetch rates for {symbol} (TIMEFRAME: {timeframe_str}). Error: {mt5.last_error()}")
            return []
        if len(rates) == 0:
            print(f"No rates returned for {symbol} (TIMEFRAME: {timeframe_str}). Ensure symbol is available and chart has data.")
            return []

        formatted_candles = []
        for rate in rates:
            # Assuming rate is a structured array element or similar dict-like object
            # MT5 rate['time'] is a Unix timestamp (seconds)
            ts = datetime.fromtimestamp(rate['time'], tz=timezone.utc)
            formatted_candles.append({
                'timestamp': ts.strftime('%Y-%m-%d %H:%M:%S'), # Store as string for consistency with simulated data
                'open': float(rate['open']),
                'high': float(rate['high']),
                'low': float(rate['low']),
                'close': float(rate['close']),
                'volume': int(rate['tick_volume']) # or 'real_volume' if available and preferred
            })
        print(f"Successfully fetched and formatted {len(formatted_candles)} candles from MT5 for {symbol}.")
        return formatted_candles


    def get_latest_data(self, symbol: str, num_candles: int = 50, data_source: str = "simulated", timeframe_mt5: str = "M1") -> list[dict]:
        """
        Returns market data for the given symbol.
        data_source can be "simulated" or "mt5".
        timeframe_mt5 is used if data_source is "mt5".
        """
        if data_source.lower() == "mt5":
            print(f"MT5 mode selected for {symbol}. Attempting to fetch {timeframe_mt5} data from MetaTrader 5.")
            return self.get_ohlcv_from_mt5(symbol, timeframe_mt5, num_candles)
        else: # Default to simulated data
            if data_source.lower() != "simulated":
                 print(f"Warning: Unknown data_source '{data_source}'. Defaulting to simulated data.")
            print(f"Providing {num_candles} simulated EOD data points for {symbol}.")
            current_time_obj = dt.datetime.now() # Use alias for datetime module
            data_points = []
            for i in range(num_candles):
                price_movement = (i - num_candles // 2) * 50
                open_price = 34000 + price_movement
                close_price = open_price + (i % 3 - 1) * 20
                high_price = max(open_price, close_price) + 30
                low_price = min(open_price, close_price) - 30
                volume = 100 + i * 10
                data_points.append({
                    'timestamp': (current_time_obj - dt.timedelta(days=num_candles - 1 - i)).strftime('%Y-%m-%d %H:%M:%S'),
                    'open': open_price, 'high': high_price, 'low': low_price, 'close': close_price, 'volume': volume
                })
            return data_points

    def calculate_heikin_ashi(self, ohlcv_data: list[dict]) -> list[dict]:
        heikin_ashi_candles = []
        if not ohlcv_data: return []
        for i, candle_dict in enumerate(ohlcv_data):
            # Ensure candle_dict is a dictionary
            if not isinstance(candle_dict, dict):
                print(f"Error: Expected a dictionary for candle data, got {type(candle_dict)}. Data: {candle_dict}")
                continue # Skip this candle or handle error appropriately

            ha_close = (candle_dict['open'] + candle_dict['high'] + candle_dict['low'] + candle_dict['close']) / 4
            if i == 0:
                ha_open = candle_dict['open']
            else:
                prev_ha_open = heikin_ashi_candles[i-1]['ha_open']
                prev_ha_close = heikin_ashi_candles[i-1]['ha_close']
                ha_open = (prev_ha_open + prev_ha_close) / 2
            ha_high = max(candle_dict['high'], ha_open, ha_close)
            ha_low = min(candle_dict['low'], ha_open, ha_close)
            heikin_ashi_candles.append({
                'timestamp': candle_dict['timestamp'],
                'ha_open': ha_open, 'ha_high': ha_high, 'ha_low': ha_low, 'ha_close': ha_close,
                'original_volume': candle_dict.get('volume')
            })
        return heikin_ashi_candles

    def get_latest_heikin_ashi_data(self, symbol: str, num_candles: int = 50, data_source: str = "simulated", timeframe_mt5: str = "M1") -> list[dict]:
        print(f"\nFetching latest Heikin Ashi data for {symbol} ({num_candles} candles) using source: {data_source}, MT5 TF: {timeframe_mt5 if data_source=='mt5' else 'N/A'}...")
        # Pass all relevant parameters to get_latest_data
        ohlcv_data = self.get_latest_data(symbol, num_candles=num_candles, data_source=data_source, timeframe_mt5=timeframe_mt5)
        if not ohlcv_data:
            print(f"No OHLCV data received for {symbol} from source '{data_source}', cannot calculate Heikin Ashi.")
            return []
        heikin_ashi_data = self.calculate_heikin_ashi(ohlcv_data)
        print(f"Successfully calculated {len(heikin_ashi_data)} Heikin Ashi candles for {symbol}.")
        return heikin_ashi_data

if __name__ == '__main__':
    handler = DataHandler()

    print("\n--- Standard Simulated OHLCV Data ---")
    simulated_data_btc = handler.get_latest_data("BTC/USD_SIM", num_candles=5, data_source="simulated")
    for data_point in simulated_data_btc:
        print(data_point)

    print("\n--- Simulated Heikin Ashi Data ---")
    ha_data_eth_sim = handler.get_latest_heikin_ashi_data("ETH/USD_SIM", num_candles=5, data_source="simulated")
    for ha_candle in ha_data_eth_sim:
        print(ha_candle)

    print("\n--- Attempting MT5 Data Fetch (Conceptual) ---")
    print("    NOTE: This will likely fail or use simulated data if MT5 library is not installed")
    print("    or MT5 terminal is not running and connected.")

    # Conceptual test for MT5 - this will use simulated data if MT5 is not available
    # To truly test MT5, run this script in an environment where MT5 is set up.
    mt5_data_eurusd = handler.get_latest_data("EURUSD", num_candles=5, data_source="mt5")
    if mt5_data_eurusd:
        print("\n--- Data for EURUSD (Source: MT5 if connected, else Simulated) ---")
        for data_point in mt5_data_eurusd:
            print(data_point)
    else:
        print("\n--- No data returned for EURUSD (MT5 or Simulated) ---")

    mt5_ha_data_eurusd = handler.get_latest_heikin_ashi_data("EURUSD", num_candles=5, data_source="mt5")
    if mt5_ha_data_eurusd:
        print("\n--- Heikin Ashi Data for EURUSD (Source: MT5 if connected, else Simulated) ---")
        for ha_candle in mt5_ha_data_eurusd:
            print(ha_candle)
    else:
        print("\n--- No Heikin Ashi data returned for EURUSD (MT5 or Simulated) ---")

    # Explicitly try to disconnect if connection was attempted.
    # In a real app, connect/disconnect would be managed more carefully.
    handler.disconnect_mt5()
    print("\n--- DataHandler example usage finished ---")
