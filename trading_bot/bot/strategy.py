from abc import ABC, abstractmethod

class Strategy(ABC):
    """
    Abstract base class for trading strategies.
    All concrete strategy classes must inherit from this class
    and implement the generate_signals method.
    """

    @abstractmethod
    def generate_signals(self, data: list[dict]) -> str:
        """
        Generates trading signals based on the provided market data.

        Args:
            data: A list of dictionaries, where each dictionary represents
                  an OHLCV data point (or other relevant market data).
                  Example: {'timestamp': 'YYYY-MM-DD HH:MM:SS', 'open': ..., 'close': ...}

        Returns:
            A string representing the trading signal (e.g., 'buy', 'sell', 'hold').
        """
        pass

if __name__ == '__main__':
    # This is an abstract class and cannot be instantiated directly.
    # The following lines are for demonstration and would cause errors if uncommented
    # without a concrete implementation.

    # class MyConcreteStrategy(Strategy):
    #     def generate_signals(self, data: list[dict]) -> str:
    #         if not data:
    #             return 'hold'
    #         # Example: Buy if last close price is higher than the one before
    #         if len(data) >= 2 and data[-1].get('close', 0) > data[-2].get('close', 0):
    #             return 'buy'
    #         elif len(data) >= 2 and data[-1].get('close', 0) < data[-2].get('close', 0):
    #             return 'sell'
    #         return 'hold'
    #
    # # Example usage of a concrete strategy:
    # dummy_data = [
    #     {'timestamp': '2023-10-26 10:00:00', 'close': 100},
    #     {'timestamp': '2023-10-26 10:01:00', 'close': 105},
    # ]
    # strategy_instance = MyConcreteStrategy()
    # signal = strategy_instance.generate_signals(dummy_data)
    # print(f"Generated signal: {signal}") # Expected: buy

    print("Strategy abstract base class defined.")
    print("Concrete implementations should inherit from Strategy and implement generate_signals.")
