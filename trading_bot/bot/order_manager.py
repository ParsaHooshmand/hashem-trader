import uuid
import math # For rounding quantities

# It's better to pass config explicitly rather than importing globally
# import config # Not ideal within a class module like this if it can be avoided.

class OrderManager:
    def __init__(self, initial_capital: float, config_module): # Added config_module
        self.cash = initial_capital
        self.positions = {}  # Stores quantity of each symbol, e.g., {'BTC/USD_SIM': 0.5}
        self.open_trades = [] # List of dicts for open trades
        self.closed_trades = [] # List of dicts for closed trades (for P&L tracking later)
        self.config = config_module # Store the passed config module
        self.next_order_id_counter = 1 # Simple order ID counter for simulation
        print(f"OrderManager initialized with initial capital: ${self.cash:,.2f} and risk per trade: {self.config.RISK_PER_TRADE_PERCENT*100}%")

    def _generate_order_id(self) -> str:
        # Using a simpler counter for sim, UUID was a bit overkill for this stage
        order_id = f"sim_ord_{self.next_order_id_counter}"
        self.next_order_id_counter += 1
        return order_id

    def execute_order(self, symbol: str, side: str, entry_price: float, stop_loss_price: float, current_market_data: dict) -> dict | None:
        """
        Executes a trade based on calculated position size, stop-loss, and take-profit.
        current_market_data is the latest candle data (dict), used if needed for context.
        """
        order_id = self._generate_order_id()
        side = side.upper()

        if side not in ['BUY', 'SELL']:
            print(f"Order {order_id} REJECTED: Invalid side '{side}'. Must be 'BUY' or 'SELL'.")
            return None

        if entry_price <= 0:
            print(f"Order {order_id} REJECTED: Entry price must be positive. Got: {entry_price}")
            return None

        if stop_loss_price <= 0:
            print(f"Order {order_id} REJECTED: Stop loss price must be positive. Got: {stop_loss_price}")
            return None

        # Calculate Portfolio Value (Simplified for now to cash - can be expanded)
        # True equity = self.cash + sum(self.positions[symbol] * current_market_prices[symbol])
        # Using cash for simplicity in this step, assuming no other open positions affect margin significantly for this trade.
        portfolio_equity = self.cash
        risk_amount_dollars = portfolio_equity * self.config.RISK_PER_TRADE_PERCENT

        if side == 'BUY':
            dollar_risk_per_unit = entry_price - stop_loss_price
        else: # SELL
            dollar_risk_per_unit = stop_loss_price - entry_price

        if dollar_risk_per_unit <= 1e-9: # Using epsilon for float comparison
            print(f"Order {order_id} REJECTED: Stop loss ({stop_loss_price}) must be different from entry price ({entry_price}) to calculate risk per unit.")
            print(f"Dollar risk per unit calculated as: {dollar_risk_per_unit}")
            return None

        quantity = risk_amount_dollars / dollar_risk_per_unit
        # Basic rounding for quantity (e.g., 8 decimal places for crypto)
        # This should be symbol-specific based on exchange rules in a real system
        quantity = math.floor(quantity * 1e8) / 1e8 # Floor to avoid over-exposure

        if quantity <= 1e-9: # Quantity is too small or zero
            print(f"Order {order_id} REJECTED: Calculated quantity ({quantity:.8f}) is too small based on risk parameters and stop distance.")
            return None

        trade_value = quantity * entry_price

        print(f"\nAttempting Order {order_id}: {side} {quantity:.8f} {symbol} at ${entry_price:,.2f}")
        print(f"  SL: ${stop_loss_price:,.2f}, Risk/Unit: ${dollar_risk_per_unit:,.2f}, Total Risk: ${risk_amount_dollars:,.2f}, Trade Value: ${trade_value:,.2f}")

        if side == 'BUY':
            if self.cash >= trade_value:
                self.cash -= trade_value
                self.positions[symbol] = self.positions.get(symbol, 0.0) + quantity

                take_profit_price = entry_price + (dollar_risk_per_unit * self.config.DEFAULT_RISK_REWARD_RATIO)

                trade_details = {
                    "order_id": order_id, "symbol": symbol, "side": "BUY", "status": "OPEN",
                    "quantity": quantity, "entry_price": entry_price,
                    "stop_loss_price": stop_loss_price, "take_profit_price": take_profit_price,
                    "entry_timestamp": current_market_data.get('timestamp') # From latest candle
                }
                self.open_trades.append(trade_details)
                print(f"  SIMULATED BUY EXECUTED: {quantity:.8f} {symbol} at ${entry_price:,.2f}. TP: ${take_profit_price:,.2f}. New Cash: ${self.cash:,.2f}")
                return trade_details
            else:
                print(f"  Order {order_id} FAILED: Insufficient funds. Required: ${trade_value:,.2f}, Available: ${self.cash:,.2f}")
                return None
        elif side == 'SELL': # Assuming we are selling an asset we own, not shorting yet
            if self.positions.get(symbol, 0.0) >= quantity:
                self.cash += trade_value # For selling owned asset, cash increases
                self.positions[symbol] -= quantity
                if abs(self.positions[symbol]) < 1e-9 : # Clean up if quantity becomes zero
                    del self.positions[symbol]

                take_profit_price = entry_price - (dollar_risk_per_unit * self.config.DEFAULT_RISK_REWARD_RATIO)

                trade_details = {
                    "order_id": order_id, "symbol": symbol, "side": "SELL", "status": "OPEN",
                    "quantity": quantity, "entry_price": entry_price,
                    "stop_loss_price": stop_loss_price, "take_profit_price": take_profit_price,
                    "entry_timestamp": current_market_data.get('timestamp')
                }
                self.open_trades.append(trade_details)
                print(f"  SIMULATED SELL EXECUTED: {quantity:.8f} {symbol} at ${entry_price:,.2f}. TP: ${take_profit_price:,.2f}. New Cash: ${self.cash:,.2f}")
                return trade_details
            else:
                print(f"  Order {order_id} FAILED: Insufficient holdings for {symbol}. Required: {quantity:.8f}, Available: {self.positions.get(symbol, 0.0):.8f}")
                return None
        return None # Should not be reached if side is validated

    def check_and_trigger_sl_tp(self, current_prices: dict):
        """
        Checks open trades against current market prices and triggers SL/TP if hit.
        current_prices: A dict {'SYMBOL': price, ...}
        """
        if not self.open_trades:
            return

        print(f"\nChecking SL/TP for {len(self.open_trades)} open trades against current prices: {current_prices}...")
        trades_to_remove = [] # Store trades that are closed
        for trade in self.open_trades:
            if trade['status'] != 'OPEN':
                continue

            current_price = current_prices.get(trade['symbol'])
            if current_price is None:
                # print(f"  No current price for {trade['symbol']} to check SL/TP for order {trade['order_id']}.")
                continue

            closed_at_price = None
            closure_reason = None

            if trade['side'] == 'BUY':
                if current_price <= trade['stop_loss_price']:
                    closed_at_price = trade['stop_loss_price']
                    closure_reason = 'CLOSED_SL'
                elif current_price >= trade['take_profit_price']:
                    closed_at_price = trade['take_profit_price']
                    closure_reason = 'CLOSED_TP'
            elif trade['side'] == 'SELL': # Assuming selling owned asset, not shorting
                if current_price >= trade['stop_loss_price']:
                    closed_at_price = trade['stop_loss_price']
                    closure_reason = 'CLOSED_SL'
                elif current_price <= trade['take_profit_price']:
                    closed_at_price = trade['take_profit_price']
                    closure_reason = 'CLOSED_TP'

            if closed_at_price and closure_reason:
                print(f"  CLOSING TRADE {trade['order_id']} ({trade['side']} {trade['quantity']:.8f} {trade['symbol']}) via {closure_reason} at ${closed_at_price:,.2f}")
                trade['status'] = closure_reason
                trade['exit_price'] = closed_at_price
                # Update cash and positions based on closure
                if trade['side'] == 'BUY':
                    # Selling the bought position
                    self.cash += trade['quantity'] * closed_at_price
                    self.positions[trade['symbol']] -= trade['quantity'] # Should already exist
                    if abs(self.positions[trade['symbol']]) < 1e-9: del self.positions[trade['symbol']]
                elif trade['side'] == 'SELL':
                    # Buying back to close the "sell" of owned asset (conceptually)
                    # or simply realizing profit/loss on the quantity sold from holdings
                    # For selling owned asset, the cash impact was at entry.
                    # Here we are realizing the P&L vs entry.
                    # The cash was already increased at entry by (entry_price * quantity)
                    # If closed_at_price < entry_price (good for sell), cash effectively gained more.
                    # If closed_at_price > entry_price (bad for sell), cash effectively gained less.
                    # This part of accounting for P&L on "sell of owned" needs careful thought if we are not shorting.
                    # For now, assuming the cash adjustment logic for SELL at entry was to increase cash by (qty * entry_price).
                    # If we sold at $100, got $100 cash. If SL is $110 (loss), we effectively "lose" $10 from initial proceeds.
                    # If TP is $90 (profit), we effectively "gain" $10 more.
                    # This simplified model doesn't involve "buying back" a short.
                    # The cash impact from closing a "sell of owned asset" is implicit in the change in value vs entry.
                    # Let's adjust cash based on the difference from entry.
                    # Proceeds at entry: trade['quantity'] * trade['entry_price'] (already added to cash)
                    # Value at close: trade['quantity'] * closed_at_price
                    # Difference: (trade['quantity'] * closed_at_price) - (trade['quantity'] * trade['entry_price'])
                    # This difference needs to be added to cash.
                    # No, this is wrong for selling an owned asset. The position is gone. Cash was gained at entry.
                    # The "closing" of a sell trade (of an owned asset) means the risk exposure is over.
                    # No further cash/position adjustment needed at SL/TP hit for this model,
                    # as the asset was already removed from positions and cash added at entry.
                    # The P&L is calculated by comparing entry_price and closed_at_price.
                    pass # For selling owned asset, cash/position already handled at entry.

                self.closed_trades.append(trade)
                trades_to_remove.append(trade)

        # Remove closed trades from open_trades list
        for trade_to_remove in trades_to_remove:
            self.open_trades.remove(trade_to_remove)
        if trades_to_remove:
            print(f"  {len(trades_to_remove)} trade(s) moved from open to closed.")


    def get_portfolio_summary(self) -> dict:
        print("\n--- Portfolio Summary ---")
        print(f"Cash: ${self.cash:,.2f}")

        print("Positions:")
        if not self.positions or all(abs(qty) < 1e-9 for qty in self.positions.values()):
            print("  No positions held.")
        else:
            for symbol, qty in self.positions.items():
                if abs(qty) > 1e-9:
                    print(f"  {symbol}: {qty:.8f}")

        print("Open Trades:")
        if not self.open_trades:
            print("  No open trades.")
        else:
            for trade in self.open_trades:
                print(f"  ID: {trade['order_id']}, {trade['side']} {trade['quantity']:.8f} {trade['symbol']} "
                      f"@ ${trade['entry_price']:,.2f}, SL: ${trade['stop_loss_price']:,.2f}, TP: ${trade['take_profit_price']:,.2f}, Status: {trade['status']}")
        print("-------------------------\n")
        return {"cash": self.cash, "positions": self.positions.copy(), "open_trades": self.open_trades.copy()}

    # Placeholder methods from previous version, can be expanded or removed if not used
    def get_order_status(self, order_id: str) -> dict | None:
        for trade in self.open_trades + self.closed_trades:
            if trade['order_id'] == order_id:
                return trade
        print(f"get_order_status: Order ID {order_id} not found.")
        return None

    def cancel_order(self, order_id: str) -> bool:
        print(f"cancel_order: Called for order_id {order_id}. (Not fully implemented for market simulation)")
        # If it were for limit orders, one would remove from self.open_orders if not yet filled.
        # For this model, orders are either executed (become open_trades) or fail immediately.
        return False


if __name__ == '__main__':
    # Mock config for testing OrderManager directly
    class MockConfig:
        RISK_PER_TRADE_PERCENT = 0.01
        DEFAULT_RISK_REWARD_RATIO = 2.0
        MIN_STOP_LOSS_PERCENTAGE = 0.005 # Not directly used in OM's execute_order, but good to have for context
        SIMULATED_SYMBOLS = ['BTC/USD_SIM'] # Example

    mock_config = MockConfig()

    om = OrderManager(initial_capital=10000.00, config_module=mock_config)
    om.get_portfolio_summary()

    # Mock market data for entry
    latest_btc_candle = {'timestamp': '2023-01-01 10:00:00', 'open': 30000, 'high': 30500, 'low': 29800, 'close': 30200, 'volume': 100}

    # Test Case 1: Buy BTC
    print("\n--- Test Case 1: Buy BTC ---")
    # Assume entry_price is current close, SL is current low for this example
    entry_price_1 = latest_btc_candle['close'] # 30200
    sl_price_1 = latest_btc_candle['low']     # 29800
    buy_order_1 = om.execute_order("BTC/USD_SIM", "BUY", entry_price_1, sl_price_1, latest_btc_candle)
    om.get_portfolio_summary()

    if buy_order_1:
        # Test Case 2: Trigger SL for the buy order
        print("\n--- Test Case 2: Trigger SL for Buy Order ---")
        current_prices_sl = {"BTC/USD_SIM": sl_price_1 - 10} # Price drops below SL
        print(f"Simulating market price drop to: {current_prices_sl}")
        om.check_and_trigger_sl_tp(current_prices_sl)
        om.get_portfolio_summary()

    # Test Case 3: New Buy for TP test
    print("\n--- Test Case 3: New Buy for TP Test ---")
    # Reset cash a bit for a clean test, or use remaining cash. Let's use remaining.
    # om.cash = 10000 # Optional: reset cash for isolated test
    latest_eth_candle = {'timestamp': '2023-01-01 11:00:00', 'open': 2000, 'high': 2020, 'low': 1980, 'close': 2010, 'volume': 50}
    entry_price_2 = latest_eth_candle['close'] # 2010
    sl_price_2 = latest_eth_candle['low']     # 1980
    buy_order_2 = om.execute_order("ETH/USD_SIM", "BUY", entry_price_2, sl_price_2, latest_eth_candle)
    om.get_portfolio_summary()

    if buy_order_2:
        # Test Case 4: Trigger TP for the new buy order
        print("\n--- Test Case 4: Trigger TP for Buy Order ---")
        # TP price was calculated as: entry + (entry - SL) * RR_RATIO
        # TP = 2010 + (2010 - 1980) * 2.0 = 2010 + 30 * 2.0 = 2010 + 60 = 2070
        tp_price_2 = buy_order_2['take_profit_price']
        current_prices_tp = {"ETH/USD_SIM": tp_price_2 + 5} # Price goes above TP
        print(f"Simulating market price rise to: {current_prices_tp}")
        om.check_and_trigger_sl_tp(current_prices_tp)
        om.get_portfolio_summary()

    # Test Case 5: Attempt Sell (insufficient holdings initially)
    print("\n--- Test Case 5: Attempt Sell (Insufficient Holdings) ---")
    sell_order_fail = om.execute_order("ADA/USD_SIM", "SELL", 1.0, 1.1, latest_eth_candle) # Using eth candle for timestamp
    om.get_portfolio_summary()

    # Test Case 6: Buy an asset, then sell it (successful sell of owned asset)
    print("\n--- Test Case 6: Buy an asset, then sell it ---")
    buy_order_3 = om.execute_order("LTC/USD_SIM", "BUY", 100, 95, {'timestamp': 'T1'})
    om.get_portfolio_summary()
    if buy_order_3:
        # Now sell it
        sell_order_3 = om.execute_order("LTC/USD_SIM", "SELL", 105, 110, {'timestamp': 'T2'}) # SL for sell is above entry
        om.get_portfolio_summary()
        if sell_order_3:
            # Trigger SL on this sell trade (LTC price goes up to 110)
            print("\n--- Test Case 6b: Trigger SL on the Sell Order ---")
            om.check_and_trigger_sl_tp({"LTC/USD_SIM": 110})
            om.get_portfolio_summary()

    print("Order Manager tests finished.")
