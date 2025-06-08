from ..strategy import Strategy # Relative import for Strategy ABC

class SimpleStrategy(Strategy):
    """
    A simple trading strategy that generates signals based on whether
    the closing price of the latest candle is higher or lower than its open price.
    """
    def __init__(self):
        print("SimpleStrategy initialized.")

    def generate_signals(self, data: list[dict]) -> str:
        """
        Generates a trading signal based on the latest candle's open and close prices.

        Args:
            data: A list of dictionaries, where each dictionary represents
                  an OHLCV data point. Expected keys: 'open', 'close'.

        Returns:
            A string: 'buy', 'sell', or 'hold'.
        """
        print(f"SimpleStrategy generating signal based on data: {data}")
        if not data:
            print("No data provided, holding.")
            return 'hold'

        latest_candle = data[-1]

        if 'close' not in latest_candle or 'open' not in latest_candle:
            print("Latest candle does not have 'open' or 'close' price, holding.")
            return 'hold'

        if latest_candle['close'] > latest_candle['open']:
            print(f"Signal: BUY (Close: {latest_candle['close']} > Open: {latest_candle['open']})")
            return 'buy'
        elif latest_candle['close'] < latest_candle['open']:
            print(f"Signal: SELL (Close: {latest_candle['close']} < Open: {latest_candle['open']})")
            return 'sell'
        else:
            print(f"Signal: HOLD (Close: {latest_candle['close']} == Open: {latest_candle['open']})")
            return 'hold'

if __name__ == '__main__':
    # Example Usage
    strategy = SimpleStrategy()

    # Test case 1: Buy signal
    buy_data = [
        {'timestamp': '2023-10-26 09:00:00', 'open': 100, 'high': 105, 'low': 99, 'close': 102, 'volume': 1000},
        {'timestamp': '2023-10-26 10:00:00', 'open': 102, 'high': 108, 'low': 101, 'close': 105, 'volume': 1200} # Buy
    ]
    signal1 = strategy.generate_signals(buy_data)
    print(f"Test Case 1 Signal: {signal1}\n") # Expected: buy

    # Test case 2: Sell signal
    sell_data = [
        {'timestamp': '2023-10-26 11:00:00', 'open': 105, 'high': 106, 'low': 103, 'close': 104, 'volume': 1000},
        {'timestamp': '2023-10-26 12:00:00', 'open': 104, 'high': 105, 'low': 100, 'close': 101, 'volume': 1300} # Sell
    ]
    signal2 = strategy.generate_signals(sell_data)
    print(f"Test Case 2 Signal: {signal2}\n") # Expected: sell

    # Test case 3: Hold signal (close == open)
    hold_data_equal = [
        {'timestamp': '2023-10-26 13:00:00', 'open': 110, 'high': 112, 'low': 108, 'close': 110, 'volume': 900} # Hold
    ]
    signal3 = strategy.generate_signals(hold_data_equal)
    print(f"Test Case 3 Signal: {signal3}\n") # Expected: hold

    # Test case 4: Hold signal (no data)
    no_data = []
    signal4 = strategy.generate_signals(no_data)
    print(f"Test Case 4 Signal: {signal4}\n") # Expected: hold

    # Test case 5: Hold signal (missing keys)
    missing_key_data = [
        {'timestamp': '2023-10-26 14:00:00', 'opn': 100, 'cls': 102} # 'open' and 'close' keys are missing
    ]
    signal5 = strategy.generate_signals(missing_key_data)
    print(f"Test Case 5 Signal: {signal5}\n") # Expected: hold
