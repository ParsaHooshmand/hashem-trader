import datetime

class DataHandler:
    def __init__(self):
        print("DataHandler initialized.")

    def get_latest_data(self, symbol: str, num_candles: int = 3) -> list[dict]: # Added num_candles parameter
        """
        Returns simulated market data for the given symbol.
        """
        print(f"Providing {num_candles} simulated EOD data points for {symbol}.")
        # Simulate some OHLCV data points
        current_time = datetime.datetime.now()
        data_points = []
        for i in range(num_candles):
            # Create somewhat realistic varying data
            price_movement = (i - num_candles // 2) * 50 # Make prices vary a bit
            open_price = 34000 + price_movement
            close_price = open_price + (i % 3 - 1) * 20 # Open, close, up, down
            high_price = max(open_price, close_price) + 30
            low_price = min(open_price, close_price) - 30
            volume = 100 + i * 10

            data_points.append({
                'timestamp': (current_time - datetime.timedelta(days=num_candles - 1 - i)).strftime('%Y-%m-%d %H:%M:%S'),
                'open': open_price, 'high': high_price, 'low': low_price, 'close': close_price, 'volume': volume
            })
        return data_points

    def calculate_heikin_ashi(self, ohlcv_data: list[dict]) -> list[dict]:
        """
        Calculates Heikin Ashi candles from standard OHLCV data.
        """
        heikin_ashi_candles = []
        if not ohlcv_data:
            return []

        for i, candle in enumerate(ohlcv_data):
            ha_close = (candle['open'] + candle['high'] + candle['low'] + candle['close']) / 4
            if i == 0:
                ha_open = candle['open'] # Some sources use (open+close)/2 for first HA open
                # Using current open for first HA open as per common formula
            else:
                previous_ha_open = heikin_ashi_candles[i-1]['ha_open']
                previous_ha_close = heikin_ashi_candles[i-1]['ha_close']
                ha_open = (previous_ha_open + previous_ha_close) / 2

            ha_high = max(candle['high'], ha_open, ha_close)
            ha_low = min(candle['low'], ha_open, ha_close)

            heikin_ashi_candles.append({
                'timestamp': candle['timestamp'],
                'ha_open': ha_open,
                'ha_high': ha_high,
                'ha_low': ha_low,
                'ha_close': ha_close,
                'original_volume': candle.get('volume') # Preserve original volume if available
            })
        return heikin_ashi_candles

    def get_latest_heikin_ashi_data(self, symbol: str, num_candles: int = 50) -> list[dict]:
        """
        Fetches latest standard OHLCV data and converts it to Heikin Ashi candles.
        """
        print(f"\nFetching latest Heikin Ashi data for {symbol} ({num_candles} candles)...")
        ohlcv_data = self.get_latest_data(symbol, num_candles=num_candles)
        if not ohlcv_data:
            print(f"No OHLCV data received for {symbol}, cannot calculate Heikin Ashi.")
            return []

        heikin_ashi_data = self.calculate_heikin_ashi(ohlcv_data)
        print(f"Successfully calculated {len(heikin_ashi_data)} Heikin Ashi candles for {symbol}.")
        return heikin_ashi_data

if __name__ == '__main__':
    handler = DataHandler()

    print("--- Standard OHLCV Data ---")
    simulated_data_btc = handler.get_latest_data("BTC/USD_SIM", num_candles=5)
    for data_point in simulated_data_btc:
        print(data_point)

    print("\n--- Heikin Ashi Data ---")
    ha_data_eth = handler.get_latest_heikin_ashi_data("ETH/USD_SIM", num_candles=5)
    for ha_candle in ha_data_eth:
        print(ha_candle)

    print("\n--- Heikin Ashi Data for BTC (more candles) ---")
    ha_data_btc_more = handler.get_latest_heikin_ashi_data("BTC/USD_SIM", num_candles=10)
    # Print only first few for brevity
    for i, ha_candle in enumerate(ha_data_btc_more):
        if i < 3:
            print(ha_candle)
        elif i == 3:
            print("...") # Indicate more data is available
            break
