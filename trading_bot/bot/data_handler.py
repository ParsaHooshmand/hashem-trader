import datetime

class DataHandler:
    def __init__(self):
        print("DataHandler initialized.")

    def get_latest_data(self, symbol: str) -> list[dict]:
        """
        Returns simulated market data for the given symbol.
        """
        print(f"Providing simulated EOD data for {symbol}.")
        # Simulate some OHLCV data points
        current_time = datetime.datetime.now()
        data_points = [
            {
                'timestamp': (current_time - datetime.timedelta(days=2)).strftime('%Y-%m-%d %H:%M:%S'),
                'open': 34000, 'high': 34100, 'low': 33900, 'close': 34050, 'volume': 100
            },
            {
                'timestamp': (current_time - datetime.timedelta(days=1)).strftime('%Y-%m-%d %H:%M:%S'),
                'open': 34050, 'high': 34200, 'low': 34000, 'close': 34150, 'volume': 120
            },
            {
                'timestamp': current_time.strftime('%Y-%m-%d %H:%M:%S'),
                'open': 34150, 'high': 34300, 'low': 34100, 'close': 34250, 'volume': 110
            }
        ]
        return data_points

if __name__ == '__main__':
    # Example usage:
    handler = DataHandler()
    simulated_data_btc = handler.get_latest_data("BTC/USD")
    for data_point in simulated_data_btc:
        print(data_point)

    simulated_data_eth = handler.get_latest_data("ETH/USD")
    for data_point in simulated_data_eth:
        print(data_point)
