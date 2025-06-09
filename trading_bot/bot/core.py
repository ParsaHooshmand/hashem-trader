class TradingBot:
    def __init__(self, config, data_handler, strategy, order_manager, data_mode: str = "standard", on_trade_callback=None):
        self.config = config
        self.data_handler = data_handler
        self.strategy = strategy
        self.order_manager = order_manager

        self.data_mode_actual = data_mode # This can be "standard", "heikin_ashi" (referring to calculation type)
                                     # or "mt5" (referring to data source which also implies standard OHLCV from MT5)
                                     # or potentially "mt5_heikin_ashi" if HA is calculated on MT5 data.

        self.mt5_mode = (data_mode.lower() == "mt5" or data_mode.lower() == "mt5_heikin_ashi") # Is data source MT5?
        self.calculate_heikin_ashi_on_data = ("heikin_ashi" in data_mode.lower()) # Should HA be calculated?

        self.is_running = False
        self.thread = None
        self.on_trade_callback = on_trade_callback # For web app updates (optional)

        print(f"TradingBot initialized. Data Mode (requested): {data_mode}, MT5 Mode Active: {self.mt5_mode}, Calculate HA: {self.calculate_heikin_ashi_on_data}")
        if not hasattr(self.order_manager, 'config'):
             print("WARNING: OrderManager might not have been initialized with config module.")
        if self.mt5_mode and not hasattr(self.data_handler, 'connect_mt5'):
            print("CRITICAL WARNING: Bot in MT5 mode, but DataHandler does not support MT5 connection methods.")


    def start(self):
        print("TradingBot attempting to start...")
        if self.is_running:
            print("TradingBot is already running.")
            return

        if self.mt5_mode:
            print("MT5 mode is active. Attempting to connect DataHandler to MT5...")
            if not self.data_handler.connect_mt5():
                print("ERROR: Failed to connect DataHandler to MT5. Bot cannot start.")
                self.is_running = False # Ensure it's false
                return
            # OrderManager uses mt5 directly and assumes it's initialized.
            # DataHandler's connect_mt5 handles mt5.initialize()
            # No separate connect for OrderManager needed if it uses the same global mt5 instance.
            print("DataHandler connected to MT5 successfully.")

        self.is_running = True
        print("TradingBot started successfully.")

        loop_interval_seconds = getattr(self.config, 'BOT_LOOP_INTERVAL_SECONDS', 60) # Default to 60s if not in config

        while self.is_running:
            if not self.config.SIMULATED_SYMBOLS: # Renaming this config if it's also for live symbols
                print("No symbols configured (e.g., config.TRADING_SYMBOLS). Bot is idle.")
                self._sleep_interruptible(loop_interval_seconds)
                continue

            for symbol in self.config.SIMULATED_SYMBOLS: # Or TRADING_SYMBOLS
                if not self.is_running:
                    break
                print(f"\n--- Processing symbol: {symbol} ---")

                # 1. Fetch data for the current symbol (OHLCV or raw for HA)
            market_data = self._fetch_data(symbol)
            if not market_data or len(market_data) == 0:
                print(f"No market data fetched for {symbol}, skipping.")
                continue

            ohlcv_data = self._fetch_raw_data(symbol) # Gets OHLCV from MT5 or sim

            if not ohlcv_data or len(ohlcv_data) == 0:
                print(f"No market data fetched for {symbol}, skipping processing.")
                continue # Skip to next symbol or wait

            current_candle_for_price = ohlcv_data[-1] # Last OHLCV candle
            current_price = current_candle_for_price.get('close') # Use close for SL/TP checks

            if current_price is None:
                print(f"Could not determine current price for {symbol} from latest OHLCV candle, skipping SL/TP check and signal processing.")
                continue

            # 2. Check and trigger SL/TP (if OrderManager is MT5, this is more of a sync)
            if self.mt5_mode: # In MT5 mode, SL/TP are broker-side; this call syncs portfolio
                self.order_manager.get_portfolio_summary() # This updates OM's internal state from MT5
            else: # For simulated OM, explicit check
                current_prices_for_sl_tp_check = {symbol: current_price}
                self.order_manager.check_and_trigger_sl_tp(current_prices_for_sl_tp_check)

            # 3. Prepare data for strategy (potentially convert to HA)
            strategy_input_data = ohlcv_data
            if self.calculate_heikin_ashi_on_data:
                strategy_input_data = self.data_handler.calculate_heikin_ashi(ohlcv_data)
                if not strategy_input_data:
                    print(f"Failed to calculate Heikin Ashi data for {symbol}. Skipping signal generation.")
                    continue

            # 4. Process signals for new trades
            if not self.is_running: break
            signal_action = self._process_signals(strategy_input_data, symbol)

            if not signal_action or signal_action == 'hold':
                print(f"Signal is '{signal_action}' for {symbol}, no new trade action.")
            elif self.is_running: # Check before executing trade
                # 5. Execute trade based on signal using OHLCV data for SL/TP calculation context
                self._execute_trade(signal_action, symbol, ohlcv_data) # Pass raw OHLCV for SL calc

            if not self.is_running: break

            print(f"--- Finished processing for symbol: {symbol} ---")
            self._sleep_interruptible(1) # Small pause between symbols if many

            if not self.is_running: break

        if self.is_running: # If loop completed naturally for all symbols
            print(f"Completed a full cycle through symbols. Waiting for {loop_interval_seconds}s or stop signal...")
            self._sleep_interruptible(loop_interval_seconds)

        print("TradingBot main loop finished.")
        if hasattr(self.order_manager, 'get_portfolio_summary') and not self.mt5_mode: # Avoid redundant summary if MT5 already did it
             self.order_manager.get_portfolio_summary()

        if self.mt5_mode:
            self.data_handler.disconnect_mt5() # Disconnect on graceful stop

    def _sleep_interruptible(self, duration_seconds: int):
        """Sleeps for a duration but checks is_running every second."""
        import time
        for _ in range(duration_seconds):
            if not self.is_running:
                break
            time.sleep(1)

    def stop(self):
        print("TradingBot stop signal received.")
        self.is_running = False
        # MT5 disconnection is now handled at the end of the start() loop if it exits gracefully.
        # If forced stop, this ensures disconnection.
        if self.mt5_mode and hasattr(self.data_handler, 'disconnect_mt5'):
            print("Core.stop() calling data_handler.disconnect_mt5()")
            self.data_handler.disconnect_mt5()


    def _fetch_raw_data(self, symbol: str) -> list[dict]:
        """Fetches raw OHLCV data based on mode (MT5 or simulated)."""
        num_candles_to_fetch = getattr(self.config, 'NUM_CANDLES_FOR_STRATEGY', 50)
        data_source_mode = "mt5" if self.mt5_mode else "simulated"
        timeframe = getattr(self.config, 'MT5_TIMEFRAME', 'M1') # Used if data_source_mode is "mt5"

        print(f"Fetching raw OHLCV data for {symbol} using source: {data_source_mode}, TF: {timeframe if self.mt5_mode else 'N/A'}...")

        # Pass timeframe_mt5 only if it's MT5 mode, DataHandler's get_latest_data expects it
        if self.mt5_mode:
            return self.data_handler.get_latest_data(
                symbol,
                num_candles=num_candles_to_fetch,
                data_source="mt5", # Explicitly pass "mt5"
                timeframe_mt5=timeframe
            )
        else:
            return self.data_handler.get_latest_data(
                symbol,
                num_candles=num_candles_to_fetch,
                data_source="simulated"
            )

    def _process_signals(self, strategy_input_data: list[dict], symbol: str) -> str:
        # strategy_input_data is already prepared (e.g. HA calculated if needed)
        print(f"Processing signals for {symbol} with {len(strategy_input_data)} strategy data points.")
        if not strategy_input_data:
            return 'hold'
        signal_action = self.strategy.generate_signals(strategy_input_data)
        print(f"Strategy generated signal: {signal_action} for {symbol}")
        return signal_action

    def _execute_trade(self, signal_action: str, symbol: str, ohlcv_market_data: list[dict]):
        """
        Determines SL, TP, and entry price, then calls OrderManager.
        market_data is the list of candles (standard or HA).
        """
        # ohlcv_market_data is used for determining SL from raw candle features (low/high)
        # entry_price_target is derived from the latest candle's close (could be HA close if strategy used HA)
        if not ohlcv_market_data:
            print(f"Cannot execute trade for {symbol}: No OHLCV market data provided for SL calculation.")
            return

        latest_ohlcv_candle = ohlcv_market_data[-1]

        # Entry price target is based on the close of the candle that generated the signal.
        # If strategy used HA data, the signal was based on last HA close.
        # For execution, we use the actual close of the corresponding OHLCV candle.
        entry_price_target = latest_ohlcv_candle.get('close')
        if entry_price_target is None:
            print(f"Could not determine entry price (close) from latest OHLCV candle for {symbol}. Candle: {latest_ohlcv_candle}")
            return

        # Determine Stop Loss based on the raw OHLCV candle features
        raw_sl_price = 0
        if signal_action == 'buy':
            raw_sl_price = latest_ohlcv_candle.get('low')
        elif signal_action == 'sell':
            raw_sl_price = latest_ohlcv_candle.get('high')
        else:
            print(f"Invalid signal_action '{signal_action}' in _execute_trade. Skipping.")
            return

        if raw_sl_price is None:
            print(f"Could not determine raw SL price (low/high) from latest OHLCV candle for {symbol}. Candle: {latest_ohlcv_candle}")
            return

        # Apply fallback SL based on percentage if candle-based SL is too close or invalid
        stop_loss_price = 0
        if signal_action == 'buy':
            fallback_sl = entry_price_target * (1 - self.config.MIN_STOP_LOSS_PERCENTAGE)
            if raw_sl_price >= entry_price_target:
                stop_loss_price = fallback_sl
                print(f"  Raw SL {raw_sl_price} for BUY is invalid vs entry {entry_price_target}. Using fallback SL: {stop_loss_price:.5f}")
            elif raw_sl_price > fallback_sl: # Raw SL is valid but tighter than min %
                stop_loss_price = fallback_sl
                print(f"  Raw SL {raw_sl_price} for BUY is too tight vs min %. Using fallback SL: {stop_loss_price:.5f}")
            else: # Raw SL is valid and not tighter
                stop_loss_price = raw_sl_price
        elif signal_action == 'sell':
            fallback_sl = entry_price_target * (1 + self.config.MIN_STOP_LOSS_PERCENTAGE)
            if raw_sl_price <= entry_price_target:
                stop_loss_price = fallback_sl
                print(f"  Raw SL {raw_sl_price} for SELL is invalid vs entry {entry_price_target}. Using fallback SL: {stop_loss_price:.5f}")
            elif raw_sl_price < fallback_sl: # Raw SL is valid but tighter than min %
                stop_loss_price = fallback_sl
                print(f"  Raw SL {raw_sl_price} for SELL is too tight vs min %. Using fallback SL: {stop_loss_price:.5f}")
            else: # Raw SL is valid and not tighter
                stop_loss_price = raw_sl_price

        if abs(entry_price_target - stop_loss_price) < 1e-9 * entry_price_target : # Check if SL is effectively same as entry
             print(f"  Trade REJECTED for {symbol}: Entry price ({entry_price_target:.5f}) and Stop Loss price ({stop_loss_price:.5f}) are too close or identical.")
             return

        print(f"Attempting to execute {signal_action.upper()} for {symbol}. Entry Target: {entry_price_target:.5f}, Calculated SL: {stop_loss_price:.5f}")

        # OrderManager's execute_order now expects entry_price_target, stop_loss_target_price, and current_market_data (latest candle)
        # current_market_data is latest_ohlcv_candle here.
        trade_result = self.order_manager.execute_order(
            symbol,
            signal_action,
            entry_price_target, # The price strategy decided to enter at (e.g. close of signal candle)
            stop_loss_price,    # The calculated SL price
            latest_ohlcv_candle # Context for timestamp, or if OM needs more from current candle
        )

        if trade_result and self.on_trade_callback:
            try:
                self.on_trade_callback(trade_result) # Notify web app if callback provided
            except Exception as e:
                print(f"Error in on_trade_callback: {e}")
