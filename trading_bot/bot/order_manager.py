import uuid # For generating unique order IDs, though not fully utilized yet

class OrderManager:
    def __init__(self, initial_capital: float):
        self.cash = initial_capital
        self.positions = {}  # Stores quantity of each symbol, e.g., {'BTC/USD_SIM': 0.5}
        self.open_orders = {} # Stores active orders, not heavily used in this simple version
        print(f"OrderManager initialized with initial capital: ${self.cash:,.2f}")

    def execute_order(self, symbol: str, side: str, quantity: float, price: float, order_type: str = 'MARKET') -> dict | None:
        """
        Simulates executing a trade (buy or sell).
        For simplicity, 'MARKET' orders are assumed to fill at the given 'price'.
        Returns a dictionary with order details if successful, None otherwise.
        """
        order_id = str(uuid.uuid4()) # Generate a unique ID for this order attempt

        if order_type not in ['MARKET', 'LIMIT']:
            print(f"Order {order_id} REJECTED: Invalid order type '{order_type}'. Supported: 'MARKET', 'LIMIT'.")
            return None

        if quantity <= 0:
            print(f"Order {order_id} REJECTED: Quantity must be positive. Got: {quantity}")
            return None

        if price <= 0:
            print(f"Order {order_id} REJECTED: Price must be positive. Got: {price}")
            return None

        print(f"\nAttempting to execute {order_type} order {order_id}: {side} {quantity} {symbol} at ${price:,.2f}")

        if side.upper() == 'BUY':
            cost = quantity * price
            if self.cash >= cost:
                self.cash -= cost
                self.positions[symbol] = self.positions.get(symbol, 0.0) + quantity
                print(f"SIMULATED BUY EXECUTED: {quantity} {symbol} at ${price:,.2f}. Cost: ${cost:,.2f}. New Cash: ${self.cash:,.2f}")
                executed_order = {
                    "order_id": order_id, "symbol": symbol, "side": "BUY",
                    "quantity": quantity, "price": price, "status": "FILLED",
                    "order_type": order_type
                }
                # self.open_orders[order_id] = executed_order # If we were tracking open orders for LIMITs
                return executed_order
            else:
                print(f"Order {order_id} FAILED: Insufficient funds. Required: ${cost:,.2f}, Available: ${self.cash:,.2f}")
                return None
        elif side.upper() == 'SELL':
            if self.positions.get(symbol, 0.0) >= quantity:
                proceeds = quantity * price
                self.cash += proceeds
                self.positions[symbol] -= quantity
                if self.positions[symbol] == 0: # Clean up if quantity becomes zero
                    del self.positions[symbol]
                print(f"SIMULATED SELL EXECUTED: {quantity} {symbol} at ${price:,.2f}. Proceeds: ${proceeds:,.2f}. New Cash: ${self.cash:,.2f}")
                executed_order = {
                    "order_id": order_id, "symbol": symbol, "side": "SELL",
                    "quantity": quantity, "price": price, "status": "FILLED",
                    "order_type": order_type
                }
                return executed_order
            else:
                print(f"Order {order_id} FAILED: Insufficient holdings for {symbol}. Required: {quantity}, Available: {self.positions.get(symbol, 0.0)}")
                return None
        else:
            print(f"Order {order_id} REJECTED: Invalid side '{side}'. Must be 'BUY' or 'SELL'.")
            return None

    def get_portfolio_summary(self) -> dict:
        """
        Prints and returns the current portfolio summary (cash and positions).
        """
        print("\n--- Portfolio Summary ---")
        print(f"Cash: ${self.cash:,.2f}")
        print("Positions:")
        if not self.positions or all(qty == 0 for qty in self.positions.values()):
            print("  No positions held.")
        else:
            for symbol, qty in self.positions.items():
                if qty > 1e-9:  # Using a small epsilon to account for float precision
                    print(f"  {symbol}: {qty:.8f}") # Display with more precision for crypto
        print("-------------------------\n")
        return {"cash": self.cash, "positions": self.positions.copy()}

    def get_order_status(self, order_id: str) -> dict | None:
        """
        Placeholder for getting the status of a specific order.
        In a real system, this would query the exchange.
        """
        print(f"get_order_status: Called for order_id {order_id}. (Not fully implemented in simulation)")
        # Could check self.open_orders or a history of orders if maintained
        if order_id in self.open_orders:
            return self.open_orders[order_id]
        return {"order_id": order_id, "status": "UNKNOWN_OR_HISTORICAL_SIMULATED"}

    def cancel_order(self, order_id: str) -> bool:
        """
        Placeholder for cancelling an open order.
        In a real system, this would send a cancellation request to the exchange.
        """
        print(f"cancel_order: Called for order_id {order_id}. (Not fully implemented in simulation)")
        if order_id in self.open_orders:
            # Simulate cancellation
            # self.open_orders[order_id]['status'] = 'CANCELLED'
            print(f"Order {order_id} would be cancelled if it were an open LIMIT order.")
            return True
        return False

if __name__ == '__main__':
    # Example Usage
    om = OrderManager(initial_capital=10000.00)
    om.get_portfolio_summary()

    # Buy BTC
    buy_order_1 = om.execute_order("BTC/USD_SIM", "BUY", 0.1, 50000)
    om.get_portfolio_summary()

    # Buy ETH
    buy_order_2 = om.execute_order("ETH/USD_SIM", "BUY", 2, 2500)
    om.get_portfolio_summary()

    # Try to buy more BTC than cash allows
    om.execute_order("BTC/USD_SIM", "BUY", 1.0, 50000) # Should fail
    om.get_portfolio_summary()

    # Sell some BTC
    sell_order_1 = om.execute_order("BTC/USD_SIM", "SELL", 0.05, 52000)
    om.get_portfolio_summary()

    # Try to sell more ETH than holding
    om.execute_order("ETH/USD_SIM", "SELL", 3, 2600) # Should fail
    om.get_portfolio_summary()

    # Sell all ETH
    om.execute_order("ETH/USD_SIM", "SELL", 2, 2600)
    om.get_portfolio_summary()

    if buy_order_1:
        om.get_order_status(buy_order_1["order_id"])
    om.cancel_order("some_fake_order_id")
