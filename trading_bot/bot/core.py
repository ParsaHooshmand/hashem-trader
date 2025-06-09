class TradingBot:
    def __init__(self, config, data_handler, strategy, order_manager, data_mode: str = "standard"):
        self.config = config # Store config module
        self.data_handler = data_handler
        self.strategy = strategy
        # OrderManager now needs config for its own settings (e.g. RISK_PER_TRADE_PERCENT)
        # Assuming OrderManager's __init__ was updated to accept config.
        # If OrderManager was instantiated in main.py and passed here, this is fine.
        # Let's ensure OrderManager is instantiated with config in main.py and this is the instance.
        self.order_manager = order_manager # This instance should already have config
        self.data_mode = data_mode  # "standard" or "heikin_ashi"
        self.is_running = False # Initialize is_running status
        self.thread = None      # To store the bot's execution thread

        print(f"TradingBot initialized with data_mode: {self.data_mode}.")
        if not hasattr(self.order_manager, 'config'):
             print("WARNING: OrderManager might not have been initialized with config.")


    def start(self):
        print("TradingBot attempting to start...")
        if self.is_running:
            print("TradingBot is already running.")
            return

        self.is_running = True
        print("TradingBot started successfully.")

        while self.is_running:
            # Check if SIMULATED_SYMBOLS is non-empty before proceeding
            if not self.config.SIMULATED_SYMBOLS:
                print("No symbols configured to trade. Bot is idle.")
                import time # Use time.sleep for idle loop
                time.sleep(10) # Sleep for a bit before checking is_running again
                continue

            for symbol in self.config.SIMULATED_SYMBOLS:
                if not self.is_running: # Check before processing each symbol
                    break
                print(f"\n--- Processing symbol: {symbol} ---")

                # 1. Fetch data for the current symbol
            market_data = self._fetch_data(symbol)
            if not market_data or len(market_data) == 0:
                print(f"No market data fetched for {symbol}, skipping.")
                continue

            current_candle = market_data[-1]
            current_price = current_candle.get('ha_close') if self.data_mode == "heikin_ashi" else current_candle.get('close')
            if current_price is None:
                print(f"Could not determine current price for {symbol} from latest candle, skipping SL/TP check and signal processing.")
                continue

            # 2. Check and trigger SL/TP for any open trades for *this symbol* or *all symbols*
            # OrderManager's check_and_trigger_sl_tp needs a dict of current prices
            current_prices_for_sl_tp_check = {symbol: current_price}
                # Potentially, one could fetch latest prices for ALL open trade symbols here if they differ from current `symbol`
                self.order_manager.check_and_trigger_sl_tp(current_prices_for_sl_tp_check)

                # 3. Process signals for new trades
                # The signal generation should ideally not depend on already having a position,
                # but the decision to act on the signal might (e.g. don't open new BUY if already long).
                # For now, we assume strategy generates signal regardless of current position.
                if self.is_running: # Check again before potentially long operation
                    signal_action = self._process_signals(market_data, symbol) # Returns 'buy', 'sell', or 'hold'
                else:
                    break # Exit symbol loop if bot stopped

                if not signal_action or signal_action == 'hold':
                    print(f"Signal is '{signal_action}' for {symbol}, no new action taken.")
                elif self.is_running: # Check before executing trade
                    # 4. Execute trade based on signal
                    # _execute_trade now needs more info to calculate SL and determine entry.
                    self._execute_trade(signal_action, symbol, market_data)

            if not self.is_running: # Check after symbols loop
                break

            # Optional: add a sleep here to control loop frequency for live trading mode
            # For backtesting this loop runs as fast as possible.
            # For a live bot, you'd typically sleep for interval (e.g. 1 min, 5 mins, 1 hour)
            print("Completed a cycle through symbols. Waiting for next cycle or stop signal...")
            import time # Use time.sleep for controlled delay
            for _ in range(10): # Sleep for 10 seconds, but check is_running every second
                if not self.is_running:
                    break
                time.sleep(1)

        print("TradingBot loop finished.")
        # Get final portfolio summary when bot stops or loop finishes
        if hasattr(self.order_manager, 'get_portfolio_summary'):
             self.order_manager.get_portfolio_summary()

    def stop(self):
        print("TradingBot stop signal received.")
        self.is_running = False


    def _fetch_data(self, symbol):
        print(f"Fetching data for {symbol} using mode: {self.data_mode}...")
        # num_candles should ideally be part of config or strategy settings
        num_candles_to_fetch = self.config.NUM_CANDLES_FOR_STRATEGY if hasattr(self.config, 'NUM_CANDLES_FOR_STRATEGY') else 50

        if self.data_mode == "heikin_ashi":
            return self.data_handler.get_latest_heikin_ashi_data(symbol, num_candles=num_candles_to_fetch)
        else: # Default to standard OHLCV
            return self.data_handler.get_latest_data(symbol, num_candles=num_candles_to_fetch)


    def _process_signals(self, data, symbol): # Returns 'buy', 'sell', or 'hold'
        print(f"Processing signals for {symbol} with {len(data)} data points.")
        if not data:
            return 'hold'
        # Current strategies (SimpleStrategy, HeikinAshiTrendStrategy) return 'buy', 'sell', or 'hold'
        signal_action = self.strategy.generate_signals(data)
        print(f"Strategy generated signal: {signal_action} for {symbol}")
        return signal_action # This is 'buy', 'sell', or 'hold'

    def _execute_trade(self, signal_action: str, symbol: str, market_data: list[dict]):
        """
        Determines SL, TP, and entry price, then calls OrderManager.
        market_data is the list of candles (standard or HA).
        """
        if not market_data:
            print(f"Cannot execute trade for {symbol}: No market data provided.")
            return

        latest_candle = market_data[-1]

        if self.data_mode == "heikin_ashi":
            entry_price = latest_candle.get('ha_close')
            # For HA, SL could be based on ha_low for buy, ha_high for sell
            if signal_action == 'buy':
                stop_loss_price_raw = latest_candle.get('ha_low')
            elif signal_action == 'sell':
                stop_loss_price_raw = latest_candle.get('ha_high')
            else: # Should not happen if signal_action is 'buy' or 'sell'
                print(f"Invalid signal_action '{signal_action}' in _execute_trade. Skipping.")
                return
        else: # Standard OHLCV data
            entry_price = latest_candle.get('close')
            if signal_action == 'buy':
                stop_loss_price_raw = latest_candle.get('low')
            elif signal_action == 'sell':
                stop_loss_price_raw = latest_candle.get('high')
            else:
                print(f"Invalid signal_action '{signal_action}' in _execute_trade. Skipping.")
                return

        if entry_price is None or stop_loss_price_raw is None:
            print(f"Could not determine entry or raw SL price from latest candle for {symbol}. Candle: {latest_candle}")
            return

        # Apply fallback SL based on percentage if candle-based SL is too close or invalid
        if signal_action == 'buy':
            stop_loss_price_fallback = entry_price * (1 - self.config.MIN_STOP_LOSS_PERCENTAGE)
            # Choose the SL that is further away (safer) or simply the candle one if valid
            if stop_loss_price_raw >= entry_price: # Invalid SL (at or above entry for a buy)
                stop_loss_price = stop_loss_price_fallback
                print(f"  Raw SL {stop_loss_price_raw} for BUY is invalid relative to entry {entry_price}. Using fallback SL: {stop_loss_price:.2f}")
            else:
                # If candle SL is too close (e.g. less than min percentage away), use fallback
                if stop_loss_price_raw > stop_loss_price_fallback:
                     stop_loss_price = stop_loss_price_fallback
                     print(f"  Raw SL {stop_loss_price_raw} for BUY is too tight. Using fallback SL: {stop_loss_price:.2f}")
                else:
                    stop_loss_price = stop_loss_price_raw
        elif signal_action == 'sell':
            stop_loss_price_fallback = entry_price * (1 + self.config.MIN_STOP_LOSS_PERCENTAGE)
            if stop_loss_price_raw <= entry_price: # Invalid SL (at or below entry for a sell)
                stop_loss_price = stop_loss_price_fallback
                print(f"  Raw SL {stop_loss_price_raw} for SELL is invalid relative to entry {entry_price}. Using fallback SL: {stop_loss_price:.2f}")
            else:
                # If candle SL is too close, use fallback
                if stop_loss_price_raw < stop_loss_price_fallback:
                    stop_loss_price = stop_loss_price_fallback
                    print(f"  Raw SL {stop_loss_price_raw} for SELL is too tight. Using fallback SL: {stop_loss_price:.2f}")
                else:
                    stop_loss_price = stop_loss_price_raw
        else:
            return # Should be caught earlier

        print(f"Attempting to execute {signal_action.upper()} for {symbol} at entry: {entry_price:.2f}, SL: {stop_loss_price:.2f}")
        # Pass the latest_candle as current_market_data context for OrderManager
        self.order_manager.execute_order(symbol, signal_action, entry_price, stop_loss_price, latest_candle)
