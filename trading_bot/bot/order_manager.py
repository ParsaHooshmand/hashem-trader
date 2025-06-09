import time
import math # For rounding quantities
import sys

# Attempt to import MetaTrader5. If it fails, mt5 will be None.
try:
    import MetaTrader5 as mt5
    print("MetaTrader5 library imported successfully in OrderManager (functionality depends on runtime).")
except ImportError:
    print("WARNING (OrderManager): MetaTrader5 library not found. MT5 functionalities will be simulated or unavailable.")
    mt5 = None

class OrderManager:
    def __init__(self, initial_capital: float, config_module): # initial_capital might be less relevant if always fetching from MT5
        self.config = config_module
        self.open_trades_cache = [] # Internal cache, MT5 is source of truth for positions
        self.closed_trades_log = [] # Log of trades closed by this system or detected as closed

        # MT5 connection status should ideally be managed by a higher-level component (e.g. TradingBot or App)
        # and checked before calling MT5-specific methods.
        # For robustness, methods here will also check `if not mt5: return ...`

        print(f"OrderManager initialized. RISK_PER_TRADE_PERCENT: {self.config.RISK_PER_TRADE_PERCENT*100}%")
        print("OrderManager is in MT5 mode. Portfolio will be fetched from MT5 if connected.")

    def _get_mt5_symbol_info(self, symbol: str):
        if not mt5:
            print("[OrderManager._get_mt5_symbol_info] ERROR: mt5 library not available.")
            return None

        print(f"[OrderManager._get_mt5_symbol_info] Fetching symbol info for {symbol}...")
        info = mt5.symbol_info(symbol)
        if not info:
            print(f"[OrderManager._get_mt5_symbol_info] Failed to get symbol_info for {symbol} initially: {mt5.last_error()}")
            print(f"[OrderManager._get_mt5_symbol_info] Attempting mt5.symbol_select({symbol}, True)...")
            if not mt5.symbol_select(symbol, True):
                print(f"[OrderManager._get_mt5_symbol_info] mt5.symbol_select({symbol}, True) also failed.")
                return None
            info = mt5.symbol_info(symbol) # Try again
            if not info:
                print(f"Still failed to get symbol_info for {symbol} after select: {mt5.last_error()}")
                return None
        return info

    def execute_order(self, symbol: str, side: str, entry_price_target: float, stop_loss_target_price: float, current_market_data: dict) -> dict | None:
        """
        Sends a market order to MT5 based on calculated volume, SL, and TP.
        entry_price_target is used for R:R calculation, actual fill price comes from MT5.
        """
        if not mt5 or not mt5.terminal_info():
            print("[OrderManager.execute_order] ERROR: MT5 library not available or not initialized.")
            return None

        print(f"[OrderManager.execute_order] Attempting order: {symbol}, side: {side}, entry_target: {entry_price_target}, sl_target: {stop_loss_target_price}")
        side = side.upper()
        if side not in ['BUY', 'SELL']:
            print(f"[OrderManager.execute_order] ERROR: Invalid side '{side}'. Must be 'BUY' or 'SELL'.")
            return None

        account_info = mt5.account_info()
        if not account_info:
            print(f"[OrderManager.execute_order] ERROR: Failed to get account_info: {mt5.last_error()}.")
            return None
        print(f"[OrderManager.execute_order] Account Info: login={account_info.login}, balance={account_info.balance}, equity={account_info.equity}, currency={account_info.currency}")
        portfolio_equity = account_info.balance

        symbol_info = self._get_mt5_symbol_info(symbol)
        if not symbol_info:
            print(f"[OrderManager.execute_order] ERROR: Could not get symbol_info for {symbol} (already logged in _get_mt5_symbol_info).")
            return None
        print(f"[OrderManager.execute_order] Symbol Info for {symbol}: Digits={symbol_info.digits}, Point={symbol_info.point}, ContractSize={symbol_info.trade_contract_size}, MinVol={symbol_info.volume_min}, MaxVol={symbol_info.volume_max}, StepVol={symbol_info.volume_step}, TickValue={symbol_info.trade_tick_value}, TickSize={symbol_info.trade_tick_size}")


        point = symbol_info.point
        if point == 0: # Avoid division by zero if point is unexpectedly zero
            print(f"[OrderManager.execute_order] ERROR: Symbol point for {symbol} is 0. Cannot proceed.")
            return None
        min_volume = symbol_info.volume_min
        max_volume = symbol_info.volume_max
        volume_step = symbol_info.volume_step
        trade_tick_value = symbol_info.trade_tick_value # Value of a tick for 1 lot. A point may have multiple ticks.

        # For many symbols, 1 point = 1 tick. If not, trade_tick_value might need adjustment.
        # Assuming point = tick size for simplicity here, so trade_tick_value is per point move for 1 lot.
        # If symbol_info.trade_tick_size != point, then value_per_point_per_lot = trade_tick_value * (point / symbol_info.trade_tick_size)
        # However, often trade_tick_value already considers this for the profit currency.

        if trade_tick_value <= 0:
            print(f"[OrderManager.execute_order] ERROR: Invalid trade_tick_value ({trade_tick_value}) for {symbol}.")
            return None

        print(f"[OrderManager.execute_order] Portfolio Equity (Balance): {portfolio_equity}")
        risk_amount_dollars = portfolio_equity * self.config.RISK_PER_TRADE_PERCENT
        print(f"[OrderManager.execute_order] Config Risk %: {self.config.RISK_PER_TRADE_PERCENT*100}%, Risk Amount $: {risk_amount_dollars}")

        if side == 'BUY':
            dollar_risk_per_unit_price_diff = entry_price_target - stop_loss_target_price
        else: # SELL
            dollar_risk_per_unit_price_diff = stop_loss_target_price - entry_price_target

        if dollar_risk_per_unit_price_diff <= 1e-9:
            print(f"[OrderManager.execute_order] ERROR: Invalid SL. Entry {entry_price_target}, SL {stop_loss_target_price}. Price difference is too small or negative.")
            return None

        price_diff_in_points = dollar_risk_per_unit_price_diff / point
        print(f"[OrderManager.execute_order] Target Price Diff (SL): {dollar_risk_per_unit_price_diff}, Points Diff: {price_diff_in_points}")
        if price_diff_in_points <= 0:
             print(f"[OrderManager.execute_order] ERROR: Invalid SL. Price difference in points is {price_diff_in_points}. Entry {entry_price_target}, SL {stop_loss_target_price}.")
             return None

        dollar_risk_per_lot = price_diff_in_points * trade_tick_value
        print(f"[OrderManager.execute_order] Symbol Tick Value (used for calc): {trade_tick_value}, Tick Size: {getattr(symbol_info, 'trade_tick_size', 'N/A')}, Point: {point}")
        print(f"[OrderManager.execute_order] Calculated Dollar Risk Per Lot: {dollar_risk_per_lot}")
        if dollar_risk_per_lot <= 1e-9:
            print(f"[OrderManager.execute_order] ERROR: Calculated dollar_risk_per_lot is too small or zero ({dollar_risk_per_lot}).")
            return None

        raw_volume = risk_amount_dollars / dollar_risk_per_lot
        print(f"[OrderManager.execute_order] Raw Volume: {raw_volume}, Min Vol: {min_volume}, Max Vol: {max_volume}, Step: {volume_step}")

        volume = max(min_volume, math.floor(raw_volume / volume_step) * volume_step) if volume_step > 0 else raw_volume
        volume = round(volume, len(str(volume_step).split('.')[-1]) if '.' in str(volume_step) and volume_step > 0 else 8)
        print(f"[OrderManager.execute_order] Adjusted Volume (step applied): {volume}")

        if volume > max_volume :
            volume = max_volume
            print(f"[OrderManager.execute_order] WARNING: Calculated volume {raw_volume:.4f} exceeds max_volume {max_volume}. Capping to max_volume.")
        if volume < min_volume and not math.isclose(volume, min_volume):
            print(f"[OrderManager.execute_order] ERROR: Calculated volume {volume:.4f} is less than min_volume {min_volume}.")
            return None
        if volume <= 1e-9 :
            print(f"[OrderManager.execute_order] ERROR: Final calculated volume is zero or too small ({volume:.4f}).")
            return None

        sl_price = round(stop_loss_target_price, symbol_info.digits)
        if side == 'BUY':
            tp_price = round(entry_price_target + (dollar_risk_per_unit_price_diff * self.config.DEFAULT_RISK_REWARD_RATIO), symbol_info.digits)
            order_type = mt5.ORDER_TYPE_BUY
            current_market_exec_price = mt5.symbol_info_tick(symbol).ask
        else: # SELL
            tp_price = round(entry_price_target - (dollar_risk_per_unit_price_diff * self.config.DEFAULT_RISK_REWARD_RATIO), symbol_info.digits)
            order_type = mt5.ORDER_TYPE_SELL
            current_market_exec_price = mt5.symbol_info_tick(symbol).bid

        print(f"[OrderManager.execute_order] SL Price: {sl_price}, TP Price: {tp_price} (Digits: {symbol_info.digits})")
        print(f"[OrderManager.execute_order] Market Execution Price (Bid/Ask): {current_market_exec_price}")

        if current_market_exec_price == 0 :
            print(f"[OrderManager.execute_order] ERROR: Could not get current market price for {symbol} (Ask/Bid is 0).")
            return None

        if sl_price <= 0 and order_type == mt5.ORDER_TYPE_BUY : sl_price = 0.0
        if sl_price <= 0 and order_type == mt5.ORDER_TYPE_SELL and stop_loss_target_price > 0: # For sell, SL is above entry. If target was 0 or less, it's an issue.
             print(f"[OrderManager.execute_order] WARNING: SL price for SELL is zero or negative ({sl_price}) but target was {stop_loss_target_price}. Setting SL to 0 (no SL).")
             sl_price = 0.0
        if tp_price <= 0 : tp_price = 0.0

        request = {
            "action": mt5.TRADE_ACTION_DEAL,
            "symbol": symbol, "volume": volume, "type": order_type,
            "price": current_market_exec_price,
            "sl": sl_price, "tp": tp_price,
            "deviation": getattr(self.config, 'MT5_SLIPPAGE', 20),
            "magic": getattr(self.config, 'MT5_MAGIC_NUMBER', 12345),
            "comment": "PythonBotTrade",
            "type_time": mt5.ORDER_TIME_GTC,
            "type_filling": mt5.ORDER_FILLING_IOC,
        }

        print(f"[OrderManager.execute_order] MT5 Order Request: {request}")
        result = mt5.order_send(request)

        if result is None:
            print(f"[OrderManager.execute_order] ERROR: order_send returned None. Last MT5 error: {mt5.last_error()}")
            return None

        print(f"[OrderManager.execute_order] MT5 Order Send Result: {result}")
        if result.retcode != mt5.TRADE_RETCODE_DONE:
            print(f"[OrderManager.execute_order] ERROR: Trade not successful. RetCode: {result.retcode}, Comment: {result.comment}. Last MT5 error: {mt5.last_error()}")
            if hasattr(result, 'request'): print(f"[OrderManager.execute_order] Failed Request Details: {result.request}")
            return None
        else:
            print(f"[OrderManager.execute_order] SUCCESS: Ticket: {result.order}, Price: {result.price}, Volume: {result.volume}, Comment: {result.comment}")
            order_details = {
                "order_id": str(result.order),
                "symbol": symbol,
                "side": side,
                "status": "OPEN", # Assuming it's open immediately, will be confirmed by positions_get
                "quantity": result.volume,
                "entry_price": result.price,
                "stop_loss_price": sl_price if sl_price > 0 else None, # Store None if no SL was set
                "take_profit_price": tp_price if tp_price > 0 else None, # Store None if no TP was set
                "entry_timestamp": datetime.now(timezone.utc).isoformat(), # Current time as entry approx.
                "mt5_ticket": result.order,
                "comment": result.comment
            }
            # self.open_trades_cache.append(order_details) # Cache it, but get_portfolio_summary will be source of truth
            # Instead of caching here, let get_portfolio_summary refresh the cache
            return order_details

    def check_and_trigger_sl_tp(self, current_prices: dict):
        """
        Broker-side SL/TP are used with MT5. This method's role is to synchronize
        the internal state with MT5 positions if needed, or it can be passive.
        For now, this method will be mostly passive for MT5 mode.
        Actual open positions are fetched in get_portfolio_summary.
        """
        if not mt5 or not mt5.terminal_info():
            # print("OrderManager (MT5): SL/TP check skipped, MT5 not connected.")
            return
        # print("OrderManager (MT5): SL/TP are managed by the broker. Syncing positions via get_portfolio_summary.")
        # Potentially, one could fetch mt5.history_deals_get() to find recent closures
        # and update self.closed_trades_log. This is complex for this subtask.
        pass


    def get_portfolio_summary(self) -> dict:
        if not mt5 or not mt5.terminal_info():
            print("OrderManager: MT5 not available/initialized. Cannot get MT5 portfolio summary.")
            return {
                "cash": getattr(self.config, 'INITIAL_CAPITAL', 0), # Fallback to initial if no MT5
                "equity": getattr(self.config, 'INITIAL_CAPITAL', 0),
                "margin": 0, "margin_free": 0, "margin_level":0, "currency": "USD",
                "positions": [], "open_trades_cache": list(self.open_trades_cache) # Return cache if no MT5
            }

        account_info = mt5.account_info()
        mt5_positions = mt5.positions_get()

        if not account_info:
            print("Failed to get MT5 account_info in summary.")
            return {"error": "Failed to get MT5 account_info."}

        summary_positions = []
        current_open_tickets = set()
        if mt5_positions:
            for pos in mt5_positions:
                current_open_tickets.add(pos.ticket)
                summary_positions.append({
                    "ticket": pos.ticket, "symbol": pos.symbol,
                    "type": "BUY" if pos.type == mt5.ORDER_TYPE_BUY else "SELL", # Convert type
                    "volume": pos.volume, "price_open": pos.price_open,
                    "sl": pos.sl if pos.sl > 0 else None, "tp": pos.tp if pos.tp > 0 else None,
                    "price_current": pos.price_current, "profit": pos.profit,
                    "time": datetime.fromtimestamp(pos.time, tz=timezone.utc).isoformat()
                })

        # Update internal cache and log closed trades
        new_open_trades_cache = []
        for cached_trade in self.open_trades_cache:
            if cached_trade['mt5_ticket'] in current_open_tickets:
                new_open_trades_cache.append(cached_trade) # Still open
            else:
                # This trade was in cache but no longer in MT5 positions, so it's closed
                print(f"Trade {cached_trade['mt5_ticket']} for {cached_trade['symbol']} no longer in MT5 positions. Moving to closed.")
                cached_trade['status'] = 'CLOSED_EXTERNALLY' # Or fetch history for exact reason
                cached_trade['exit_price'] = None # Unknown without history_deals
                self.closed_trades_log.append(cached_trade)
        self.open_trades_cache = new_open_trades_cache


        portfolio_dict = {
            "cash": account_info.balance, # Using balance as cash-like figure
            "equity": account_info.equity,
            "margin": account_info.margin,
            "margin_free": account_info.margin_free,
            "margin_level": account_info.margin_level,
            "currency": account_info.currency,
            "positions": summary_positions, # Live positions from MT5
            "open_trades_cache": list(self.open_trades_cache), # Our system's view of trades it opened
            "closed_trades_log": list(self.closed_trades_log)
        }
        # For consistency with Flask app API structure
        # The Flask app expects "open_trades" and "closed_trades" at top level of its own response
        # This function returns a more detailed portfolio summary for the bot's internal use.
        # The Flask app's /api/trades endpoint will re-format this if needed.
        # Let's align with what Flask /api/trades expects for "open_trades" and "closed_trades" in this manager too.
        # `open_trades` should be a list of dicts similar to how `execute_order` returns.
        self.open_trades = [] # This will be populated from mt5_positions to match the structure
        if mt5_positions:
            for pos in mt5_positions:
                self.open_trades.append({
                    "order_id": str(pos.ticket), "mt5_ticket": pos.ticket,
                    "symbol": pos.symbol,
                    "side": "BUY" if pos.type == mt5.ORDER_TYPE_BUY else "SELL",
                    "quantity": pos.volume, "entry_price": pos.price_open,
                    "stop_loss_price": pos.sl if pos.sl > 0 else None,
                    "take_profit_price": pos.tp if pos.tp > 0 else None,
                    "status": "OPEN", # All positions from mt5.positions_get() are open
                    "profit": pos.profit, # Add profit to open trade view
                    "entry_timestamp": datetime.fromtimestamp(pos.time, tz=timezone.utc).isoformat()
                })
        portfolio_dict["open_trades"] = self.open_trades # For Flask API
        portfolio_dict["closed_trades"] = self.closed_trades_log # For Flask API

        # print("\n--- MT5 Portfolio Summary ---")
        # print(f"Cash (Balance): ${portfolio_dict['cash']:,.2f} {portfolio_dict['currency']}")
        # print(f"Equity: ${portfolio_dict['equity']:,.2f}")
        # print("Open Positions (from MT5):")
        # if not portfolio_dict["positions"]:
        #     print("  No open positions in MT5.")
        # else:
        #     for pos in portfolio_dict["positions"]:
        #         print(f"  Ticket: {pos['ticket']}, {pos['symbol']} {pos['type']} {pos['volume']:.2f} @ {pos['price_open']:.5f}, SL: {pos['sl'] or 'N/A'}, TP: {pos['tp'] or 'N/A'}, Profit: {pos['profit']:.2f}")
        # print("-------------------------\n")
        return portfolio_dict


if __name__ == '__main__':
    print("OrderManager (MT5 Mode) - Example Usage (Conceptual)")
    print("NOTE: This requires a running & connected MT5 terminal and the MetaTrader5 library.")

    class MockConfig: # For standalone testing
        RISK_PER_TRADE_PERCENT = 0.01
        DEFAULT_RISK_REWARD_RATIO = 1.5
        MT5_MAGIC_NUMBER = 234567
        # Add other configs if OrderManager directly uses them beyond what's passed.

    mock_config = MockConfig()
    om = OrderManager(initial_capital=10000.00, config_module=mock_config)

    if not mt5:
        print("\nSkipping MT5 specific tests as MetaTrader5 library is not available.")
    else:
        # Conceptual MT5 connection for test (in real app, bot/app manages this)
        if mt5.initialize():
            print("\n(Conceptual Test) MT5 Initialized for __main__ block.")

            # 1. Get initial portfolio
            om.get_portfolio_summary()

            # 2. Simulate executing an order
            # For a real test, ensure EURUSD is available and visible in MarketWatch in your MT5
            symbol_to_trade = "EURUSD"
            # These would come from strategy and market data analysis
            example_entry_target = 1.08500
            example_sl_target = 1.08000
            example_current_candle = {'timestamp': datetime.now(timezone.utc).isoformat(), 'close': 1.08550} # Dummy candle

            print(f"\nAttempting conceptual BUY order for {symbol_to_trade}...")
            buy_order_details = om.execute_order(
                symbol=symbol_to_trade,
                side="BUY",
                entry_price_target=example_entry_target,
                stop_loss_target_price=example_sl_target,
                current_market_data=example_current_candle
            )
            if buy_order_details:
                print(f"Conceptual BUY order sent, details: {buy_order_details}")
            else:
                print("Conceptual BUY order failed or was not sent.")

            # 3. Get updated portfolio
            om.get_portfolio_summary()

            # Example: Conceptual Sell
            # example_entry_target_sell = 1.09000
            # example_sl_target_sell = 1.09500
            # print(f"\nAttempting conceptual SELL order for {symbol_to_trade}...")
            # sell_order_details = om.execute_order(symbol_to_trade,"SELL", example_entry_target_sell, example_sl_target_sell, example_current_candle)
            # if sell_order_details: print(f"Conceptual SELL order sent: {sell_order_details}")
            # else: print("Conceptual SELL order failed.")
            # om.get_portfolio_summary()

            mt5.shutdown()
            print("\n(Conceptual Test) MT5 Shutdown in __main__ block.")
        else:
            print("\n(Conceptual Test) Failed to initialize MT5 in __main__ block. Cannot run live tests.")

    print("\nOrderManager conceptual tests finished.")
