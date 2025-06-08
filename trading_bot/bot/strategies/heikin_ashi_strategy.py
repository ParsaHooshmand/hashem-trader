from ..strategy import Strategy # Relative import for Strategy ABC

class HeikinAshiTrendStrategy(Strategy):
    """
    A trading strategy based on Heikin Ashi candle color changes to identify trends.
    - Buy signal: When a Red Heikin Ashi candle is followed by a Green Heikin Ashi candle.
    - Sell signal: When a Green Heikin Ashi candle is followed by a Red Heikin Ashi candle.
    """
    def __init__(self):
        print("HeikinAshiTrendStrategy initialized.")

    def _get_candle_color(self, ha_candle: dict) -> str:
        """Determines the color of a Heikin Ashi candle."""
        if ha_candle['ha_close'] > ha_candle['ha_open']:
            return 'Green'
        elif ha_candle['ha_close'] < ha_candle['ha_open']:
            return 'Red'
        else:
            return 'Doji' # Neutral or Doji

    def generate_signals(self, data: list[dict]) -> str:
        """
        Generates trading signals based on Heikin Ashi candle data.

        Args:
            data: A list of dictionaries, where each dictionary represents
                  a Heikin Ashi candle (expected keys: 'ha_open', 'ha_close').

        Returns:
            A string: 'buy', 'sell', or 'hold'.
        """
        if not data or len(data) < 2:
            # Need at least two candles to compare current and previous
            print("HeikinAshiTrendStrategy: Not enough data to generate signal (requires at least 2 HA candles). Holding.")
            return 'hold'

        current_ha_candle = data[-1]
        previous_ha_candle = data[-2]

        # Ensure candles have the required keys
        if not all(k in current_ha_candle for k in ['ha_open', 'ha_close']) or \
           not all(k in previous_ha_candle for k in ['ha_open', 'ha_close']):
            print("HeikinAshiTrendStrategy: Data candles are missing 'ha_open' or 'ha_close' keys. Holding.")
            return 'hold'

        current_color = self._get_candle_color(current_ha_candle)
        previous_color = self._get_candle_color(previous_ha_candle)

        print(f"HeikinAshiTrendStrategy: Previous HA: {previous_color} (O:{previous_ha_candle['ha_open']:.2f} C:{previous_ha_candle['ha_close']:.2f}), "
              f"Current HA: {current_color} (O:{current_ha_candle['ha_open']:.2f} C:{current_ha_candle['ha_close']:.2f})")

        if previous_color == 'Red' and current_color == 'Green':
            print("HeikinAshiTrendStrategy: Signal -> BUY (Red followed by Green)")
            return 'buy'
        elif previous_color == 'Green' and current_color == 'Red':
            print("HeikinAshiTrendStrategy: Signal -> SELL (Green followed by Red)")
            return 'sell'
        else:
            print("HeikinAshiTrendStrategy: Signal -> HOLD (No clear trend change)")
            return 'hold'

if __name__ == '__main__':
    strategy = HeikinAshiTrendStrategy()

    print("\n--- Test Cases for HeikinAshiTrendStrategy ---")

    # Test Case 1: Buy Signal (Red -> Green)
    buy_data = [
        {'timestamp': '2023-01-01 09:00', 'ha_open': 105, 'ha_close': 100, 'ha_high': 106, 'ha_low': 99}, # Prev: Red
        {'timestamp': '2023-01-01 10:00', 'ha_open': 100, 'ha_close': 108, 'ha_high': 109, 'ha_low': 99}  # Curr: Green
    ]
    signal1 = strategy.generate_signals(buy_data)
    print(f"Test Case 1 Signal: {signal1} (Expected: buy)\n")

    # Test Case 2: Sell Signal (Green -> Red)
    sell_data = [
        {'timestamp': '2023-01-01 11:00', 'ha_open': 100, 'ha_close': 108, 'ha_high': 109, 'ha_low': 99}, # Prev: Green
        {'timestamp': '2023-01-01 12:00', 'ha_open': 108, 'ha_close': 100, 'ha_high': 109, 'ha_low': 99}  # Curr: Red
    ]
    signal2 = strategy.generate_signals(sell_data)
    print(f"Test Case 2 Signal: {signal2} (Expected: sell)\n")

    # Test Case 3: Hold Signal (Green -> Green)
    hold_data_gg = [
        {'timestamp': '2023-01-01 13:00', 'ha_open': 100, 'ha_close': 105, 'ha_high': 106, 'ha_low': 99}, # Prev: Green
        {'timestamp': '2023-01-01 14:00', 'ha_open': 105, 'ha_close': 110, 'ha_high': 111, 'ha_low': 104} # Curr: Green
    ]
    signal3 = strategy.generate_signals(hold_data_gg)
    print(f"Test Case 3 Signal: {signal3} (Expected: hold)\n")

    # Test Case 4: Hold Signal (Red -> Red)
    hold_data_rr = [
        {'timestamp': '2023-01-01 15:00', 'ha_open': 110, 'ha_close': 105, 'ha_high': 111, 'ha_low': 104}, # Prev: Red
        {'timestamp': '2023-01-01 16:00', 'ha_open': 105, 'ha_close': 100, 'ha_high': 106, 'ha_low': 99}  # Curr: Red
    ]
    signal4 = strategy.generate_signals(hold_data_rr)
    print(f"Test Case 4 Signal: {signal4} (Expected: hold)\n")

    # Test Case 5: Hold Signal (Doji -> Green)
    hold_data_dg = [
        {'timestamp': '2023-01-01 17:00', 'ha_open': 100, 'ha_close': 100, 'ha_high': 102, 'ha_low': 98},  # Prev: Doji
        {'timestamp': '2023-01-01 18:00', 'ha_open': 100, 'ha_close': 105, 'ha_high': 106, 'ha_low': 99}   # Curr: Green
    ]
    signal5 = strategy.generate_signals(hold_data_dg)
    print(f"Test Case 5 Signal: {signal5} (Expected: hold)\n")

    # Test Case 6: Hold Signal (Green -> Doji)
    hold_data_gd = [
        {'timestamp': '2023-01-01 19:00', 'ha_open': 100, 'ha_close': 105, 'ha_high': 106, 'ha_low': 99},  # Prev: Green
        {'timestamp': '2023-01-01 20:00', 'ha_open': 105, 'ha_close': 105, 'ha_high': 107, 'ha_low': 103}   # Curr: Doji
    ]
    signal6 = strategy.generate_signals(hold_data_gd)
    print(f"Test Case 6 Signal: {signal6} (Expected: hold)\n")

    # Test Case 7: Not enough data (1 candle)
    not_enough_data_1 = [
        {'timestamp': '2023-01-02 09:00', 'ha_open': 100, 'ha_close': 105, 'ha_high': 106, 'ha_low': 99}
    ]
    signal7 = strategy.generate_signals(not_enough_data_1)
    print(f"Test Case 7 Signal: {signal7} (Expected: hold)\n")

    # Test Case 8: Not enough data (empty list)
    not_enough_data_0 = []
    signal8 = strategy.generate_signals(not_enough_data_0)
    print(f"Test Case 8 Signal: {signal8} (Expected: hold)\n")

    # Test Case 9: Missing keys in data
    missing_keys_data = [
        {'timestamp': '2023-01-03 09:00', 'open': 100, 'close': 105}, # Missing ha_open, ha_close
        {'timestamp': '2023-01-03 10:00', 'ha_open': 100, 'ha_close': 105, 'ha_high': 106, 'ha_low': 99}
    ]
    signal9 = strategy.generate_signals(missing_keys_data)
    print(f"Test Case 9 Signal: {signal9} (Expected: hold)\n")
