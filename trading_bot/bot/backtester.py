import csv
import datetime # For timestamp string parsing, if needed. Assume CSV timestamps are strings.
# Import necessary components from the trading_bot structure
# We pass config as an object, so direct import of its variables isn't strictly needed here,
# but good for type hinting or direct use if preferred.
# from ..config import RISK_PER_TRADE_PERCENT, DEFAULT_RISK_REWARD_RATIO, MIN_STOP_LOSS_PERCENTAGE

from ..strategies.heikin_ashi_strategy import HeikinAshiTrendStrategy # Example, can be parameterized
# from ..strategies.simple_strategy import SimpleStrategy # Example
from ..data_handler import DataHandler
from ..order_manager import OrderManager

class Backtester:
    def __init__(self, strategy_class, config, initial_capital: float, historical_data_path: str, strategy_data_mode: str = 'standard'):
        self.config = config # Full config object
        self.data_handler = DataHandler() # Used for HA calculation if needed
        self.strategy = strategy_class() # Instantiate the passed strategy class
        self.order_manager = OrderManager(initial_capital=initial_capital, config_module=config)

        self.historical_data_path = historical_data_path
        self.strategy_data_mode = strategy_data_mode # 'standard' or 'heikin_ashi'

        self.historical_ohlcv_data = [] # To store all loaded OHLCV data
        self.trade_log = [] # Log of executed trades from OrderManager

        # Symbol for backtesting - assuming single symbol from config for now
        # This should ideally be derived from the data file or be a parameter.
        if not self.config.SIMULATED_SYMBOLS or len(self.config.SIMULATED_SYMBOLS) == 0:
            raise ValueError("config.SIMULATED_SYMBOLS must contain at least one symbol for backtesting.")
        self.backtest_symbol = self.config.SIMULATED_SYMBOLS[0]

        print(f"Backtester initialized for symbol: {self.backtest_symbol}")
        print(f"  Strategy: {type(self.strategy).__name__}, Data Mode: {self.strategy_data_mode}")
        print(f"  Data Path: {self.historical_data_path}")

    def load_historical_data(self):
        """
        Loads historical OHLCV data from a CSV file.
        Expected CSV headers: Timestamp,Open,High,Low,Close,Volume (or similar)
        """
        print(f"Loading historical data from: {self.historical_data_path}")
        try:
            with open(self.historical_data_path, mode='r', newline='') as file:
                reader = csv.DictReader(file)
                # Attempt to auto-detect headers or assume standard ones
                # Standardizing to lowercase for keys internally
                expected_headers = ['timestamp', 'open', 'high', 'low', 'close', 'volume']

                for row_num, row in enumerate(reader):
                    # Normalize keys (e.g., 'Timestamp' -> 'timestamp')
                    parsed_row = {key.lower(): value for key, value in row.items()}

                    # Validate required headers are present in the parsed_row
                    missing_headers = [h for h in expected_headers if h not in parsed_row]
                    if missing_headers:
                        print(f"Error: Missing headers {missing_headers} in CSV row {row_num + 1}. Check CSV format.")
                        self.historical_ohlcv_data = [] # Clear any partial data
                        return False

                    try:
                        candle = {
                            'timestamp': parsed_row['timestamp'], # Keep as string, or parse to datetime if strategy needs it
                            'open': float(parsed_row['open']),
                            'high': float(parsed_row['high']),
                            'low': float(parsed_row['low']),
                            'close': float(parsed_row['close']),
                            'volume': float(parsed_row['volume'])
                        }
                        self.historical_ohlcv_data.append(candle)
                    except ValueError as ve:
                        print(f"Error parsing numeric value in CSV row {row_num + 1}: {ve}. Row: {row}")
                        self.historical_ohlcv_data = []
                        return False

            if not self.historical_ohlcv_data:
                print("No data loaded. The CSV file might be empty or headers might be incorrect.")
                return False
            print(f"Successfully loaded {len(self.historical_ohlcv_data)} data points.")
            return True
        except FileNotFoundError:
            print(f"Error: Historical data file not found at {self.historical_data_path}")
            return False
        except Exception as e:
            print(f"An unexpected error occurred while loading data: {e}")
            return False

    def calculate_performance_metrics(self):
        """
        Calculates and prints performance metrics after a backtest run.
        (Placeholder implementation)
        """
        print("\n--- Backtest Performance Metrics ---")
        num_closed_trades = len(self.order_manager.closed_trades)
        print(f"Total Trades Executed (opened): {len(self.trade_log)}") # Trades attempted by strategy
        print(f"Total Trades Closed: {num_closed_trades}")

        # P&L Calculation (simple)
        initial_capital = self.order_manager.config.INITIAL_CAPITAL # Assuming this was the true start
        final_equity = self.order_manager.cash # Current cash
        # For a more accurate equity, we'd add value of any remaining open positions
        # final_equity += sum(pos_qty * current_market_price_of_pos_symbol for pos_symbol, pos_qty in self.order_manager.positions.items())

        total_pnl = final_equity - initial_capital
        total_pnl_percent = (total_pnl / initial_capital) * 100 if initial_capital > 0 else 0

        print(f"Initial Capital: ${initial_capital:,.2f}")
        print(f"Final Cash Equity: ${final_equity:,.2f}")
        print(f"Total P&L: ${total_pnl:,.2f} ({total_pnl_percent:.2f}%)")

        # Further metrics: win rate, avg win/loss, Sharpe ratio, etc.
        wins = 0
        losses = 0
        total_profit_from_wins = 0
        total_loss_from_losses = 0

        for trade in self.order_manager.closed_trades:
            pnl_this_trade = 0
            if trade['side'] == 'BUY':
                pnl_this_trade = (trade['exit_price'] - trade['entry_price']) * trade['quantity']
            elif trade['side'] == 'SELL': # Assumed selling owned asset, not shorting
                pnl_this_trade = (trade['entry_price'] - trade['exit_price']) * trade['quantity']

            if pnl_this_trade > 0:
                wins += 1
                total_profit_from_wins += pnl_this_trade
            elif pnl_this_trade < 0:
                losses += 1
                total_loss_from_losses += abs(pnl_this_trade)

        win_rate = (wins / num_closed_trades) * 100 if num_closed_trades > 0 else 0
        avg_win = total_profit_from_wins / wins if wins > 0 else 0
        avg_loss = total_loss_from_losses / losses if losses > 0 else 0
        profit_factor = total_profit_from_wins / total_loss_from_losses if total_loss_from_losses > 0 else float('inf')

        print(f"Wins: {wins}, Losses: {losses}")
        print(f"Win Rate: {win_rate:.2f}%")
        print(f"Average Win: ${avg_win:,.2f}")
        print(f"Average Loss: ${avg_loss:,.2f}")
        print(f"Profit Factor: {profit_factor:.2f}")

        self.order_manager.get_portfolio_summary() # Display final state from OrderManager
        print("------------------------------------")

    def run(self):
        """
        Runs the backtest loop using the loaded historical data.
        """
        if not self.load_historical_data() or not self.historical_ohlcv_data:
            print("Backtest run aborted due to data loading issues.")
            return

        print(f"\n--- Starting Backtest Run for {self.backtest_symbol} ---")
        current_data_window = [] # Holds the lookback window for the strategy

        for i, current_candle in enumerate(self.historical_ohlcv_data):
            current_data_window.append(current_candle)
            # Ensure window doesn't grow indefinitely if strategy needs fixed size (not implemented here)
            # e.g., if len(current_data_window) > max_window_size: current_data_window.pop(0)

            # SL/TP Check based on current candle's data
            # For backtesting, typically use Open for SL/TP check if orders are placed at Open,
            # or High/Low for more realistic fill simulation. Using Close for simplicity here.
            current_prices_dict = {self.backtest_symbol: current_candle['close']}
            self.order_manager.check_and_trigger_sl_tp(current_prices_dict)

            # Prepare data for strategy
            strategy_input_data = []
            if self.strategy_data_mode == 'heikin_ashi':
                if len(current_data_window) > 0: # HA needs at least one candle
                    strategy_input_data = self.data_handler.calculate_heikin_ashi(current_data_window)
            else: # Standard OHLCV
                strategy_input_data = list(current_data_window) # Pass a copy

            # Ensure strategy_input_data has enough length for the strategy
            # Example: HeikinAshiTrendStrategy needs at least 2 HA candles
            min_candles_for_strategy = getattr(self.strategy, 'min_candles_needed', 2) # Default to 2 if not specified
            if len(strategy_input_data) < min_candles_for_strategy:
                # print(f"Not enough data yet for strategy ({len(strategy_input_data)}/{min_candles_for_strategy}). Skipping signal generation for candle {i+1}.")
                continue

            # Generate Signal
            signal = self.strategy.generate_signals(strategy_input_data) # 'buy', 'sell', or 'hold'

            if signal in ['buy', 'sell']:
                entry_price = current_candle['close'] # Simulate execution at close of current candle

                # Determine Stop Loss based on the *type* of data strategy uses
                sl_ref_candle = strategy_input_data[-1] # Last candle of strategy's input (could be HA or OHLCV)

                raw_sl_price = 0
                if signal == 'buy':
                    raw_sl_price = sl_ref_candle.get('ha_low') if self.strategy_data_mode == 'heikin_ashi' else sl_ref_candle.get('low')
                elif signal == 'sell':
                    raw_sl_price = sl_ref_candle.get('ha_high') if self.strategy_data_mode == 'heikin_ashi' else sl_ref_candle.get('high')

                if raw_sl_price is None or raw_sl_price == 0:
                    print(f"Warning: Could not determine raw SL price from candle: {sl_ref_candle}. Skipping trade.")
                    continue

                stop_loss_price = 0
                if signal == 'buy':
                    fallback_sl = entry_price * (1 - self.config.MIN_STOP_LOSS_PERCENTAGE)
                    if raw_sl_price >= entry_price: # Invalid (SL at or above entry)
                        stop_loss_price = fallback_sl
                    # If raw SL is valid but tighter than minimum percentage, use fallback.
                    # (raw_sl < entry_price already implied if not caught by above)
                    elif raw_sl_price > fallback_sl :
                        stop_loss_price = fallback_sl
                    else: # Raw SL is valid and not tighter than fallback
                        stop_loss_price = raw_sl_price
                    if stop_loss_price >= entry_price: stop_loss_price = entry_price * 0.999 # Ultimate fallback

                elif signal == 'sell':
                    fallback_sl = entry_price * (1 + self.config.MIN_STOP_LOSS_PERCENTAGE)
                    if raw_sl_price <= entry_price: # Invalid (SL at or below entry)
                        stop_loss_price = fallback_sl
                    # If raw SL is valid but tighter than minimum percentage, use fallback.
                    elif raw_sl_price < fallback_sl:
                        stop_loss_price = fallback_sl
                    else: # Raw SL is valid and not tighter than fallback
                        stop_loss_price = raw_sl_price
                    if stop_loss_price <= entry_price: stop_loss_price = entry_price * 1.001 # Ultimate fallback


                if abs(entry_price - stop_loss_price) < 1e-9: # Avoid SL being same as entry
                    print(f"Trade REJECTED for {self.backtest_symbol}: Entry price ({entry_price}) and Stop Loss price ({stop_loss_price}) are too close or identical. Signal: {signal}")
                    continue

                # Execute Trade
                # print(f"Candle {i+1}: Signal {signal} for {self.backtest_symbol} at entry {entry_price}, SL {stop_loss_price}")
                order_details = self.order_manager.execute_order(
                    symbol=self.backtest_symbol,
                    side=signal,
                    entry_price=entry_price,
                    stop_loss_price=stop_loss_price,
                    current_market_data=current_candle # Pass current candle for context (e.g., timestamp)
                )
                if order_details:
                    self.trade_log.append(order_details)
            # else: print(f"Candle {i+1}: Signal HOLD for {self.backtest_symbol}")

        print("\n--- Backtest Run Finished ---")
        self.calculate_performance_metrics()

# Example usage (to be moved to main.py or run_backtest.py)
# if __name__ == '__main__':
#     # Mock config for direct Backtester test
#     class MockConfig:
#         SIMULATED_SYMBOLS = ['BTC/USD_TEST']
#         INITIAL_CAPITAL = 10000.0
#         RISK_PER_TRADE_PERCENT = 0.01
#         DEFAULT_RISK_REWARD_RATIO = 1.5
#         MIN_STOP_LOSS_PERCENTAGE = 0.005
#         # Potentially add LOG_LEVEL etc. if Backtester or its components use them

#     mock_conf = MockConfig()

#     # Create a dummy CSV for testing
#     dummy_csv_path = "dummy_historical_data.csv"
#     with open(dummy_csv_path, 'w', newline='') as f:
#         writer = csv.writer(f)
#         writer.writerow(['Timestamp', 'Open', 'High', 'Low', 'Close', 'Volume'])
#         # HA Red -> Green example
#         # HA Candle 1 (Red): O=102, H=103, L=99, C=100 -> Original: O=102 H=103 L=99 C=99 (approx)
#         # HA Candle 2 (Green): O=101, H=106, L=100, C=105 -> Original: O=100 H=106 L=100 C=105 (approx)
#         # HA Candle 3 (Green): O=103, H=108, L=102, C=107 -> Original: O=102 H=108 L=102 C=107 (approx)

#         # Standard OHLCV that would produce Red HA then Green HA
#         # Candle 1 (results in Red HA): O=200, H=205, L=195, C=198 (HA_C=(200+205+195+198)/4 = 199.5, HA_O=200 -> Red)
#         writer.writerow(['2023-01-01T00:00:00Z',200,205,195,198,10]) # Prev HA Red
#         # Candle 2 (results in Green HA): O=199, H=210, L=198, C=208 (HA_C=(199+210+198+208)/4 = 203.75, HA_O=(200+199.5)/2 = 199.75 -> Green)
#         writer.writerow(['2023-01-01T01:00:00Z',199,210,198,208,12]) # Current HA Green -> BUY
#         writer.writerow(['2023-01-01T02:00:00Z',208,215,207,212,11]) # Keep Green
#         writer.writerow(['2023-01-01T03:00:00Z',212,218,210,210,13]) # Green -> Red (TP might hit before this for BUY)
#         writer.writerow(['2023-01-01T04:00:00Z',210,212,205,206,14]) # Keep Red -> SELL
#         for i in range(5, 20): # Add more data
#             writer.writerow([f'2023-01-01T{i:02d}:00:00Z', 200+i, 205+i, 195+i, 198+i, 10+i])


#     print("Running Backtester with HeikinAshiTrendStrategy...")
#     bt_ha = Backtester(
#         strategy_class=HeikinAshiTrendStrategy,
#         config=mock_conf,
#         initial_capital=mock_conf.INITIAL_CAPITAL,
#         historical_data_path=dummy_csv_path,
#         strategy_data_mode='heikin_ashi'
#     )
#     bt_ha.run()

#     # Clean up dummy CSV
#     import os
#     os.remove(dummy_csv_path)
