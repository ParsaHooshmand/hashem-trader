from flask import Flask, render_template, url_for, request, jsonify
import sys
import os
import threading
import time
import json
import csv
import atexit # For MT5 shutdown

# --- Path Setup ---
current_dir = os.path.dirname(os.path.abspath(__file__))
parent_dir = os.path.dirname(current_dir)
trading_bot_path = os.path.join(parent_dir, 'trading_bot')

if trading_bot_path not in sys.path:
    sys.path.insert(0, trading_bot_path)
    print(f"Added {trading_bot_path} to sys.path")

# --- Bot Component Imports ---
try:
    from bot.core import TradingBot
    from bot.data_handler import DataHandler
    from bot.order_manager import OrderManager
    from bot.strategies.heikin_ashi_strategy import HeikinAshiTrendStrategy
    import config as bot_config_module
    # Try to import MT5, but allow failure for environments without it
    try:
        import MetaTrader5 as mt5
        print("MetaTrader5 library imported successfully for Flask app.")
    except ImportError:
        print("WARNING (Flask app): MetaTrader5 library not found. MT5 features will be unavailable.")
        mt5 = None
except ImportError as e:
    print(f"CRITICAL Error importing from trading_bot or MT5 library: {e}. Flask app might not function correctly.")
    mt5 = None # Ensure mt5 is None if core bot components fail to import

app = Flask(__name__)

# --- Global Variables for Bot Management ---
bot_instance = None
bot_thread = None
current_bot_config_dict = {} # Holds mutable config, including from bot_config_module
mt5_initialized_by_app = False # Track if this Flask app instance initialized MT5

def load_initial_config():
    global current_bot_config_dict
    print("Loading initial configuration for the app...")
    for key in dir(bot_config_module):
        if not key.startswith('__'):
            current_bot_config_dict[key] = getattr(bot_config_module, key)

    # Ensure some defaults if not in config.py, or set app-specific ones
    current_bot_config_dict.setdefault('INITIAL_CAPITAL', 10000.0)
    current_bot_config_dict.setdefault('DATA_SOURCE', 'simulated') # 'simulated' or 'mt5'
    current_bot_config_dict.setdefault('APP_REQUESTED_DATA_MODE', 'heikin_ashi') # 'standard' or 'heikin_ashi' (strategy data format)
    current_bot_config_dict.setdefault('MT5_TIMEFRAME', 'M1')
    print(f"Initial app configuration loaded: {list(current_bot_config_dict.keys())}")

def connect_to_mt5_if_needed():
    global mt5_initialized_by_app
    if not mt5:
        print("MT5 connect: MetaTrader5 library not available.")
        return False
    if mt5_initialized_by_app and mt5.terminal_info(): # Check if already connected by us
        return True
    try:
        print("Attempting to initialize MT5 connection from Flask app...")
        if mt5.initialize():
            mt5_initialized_by_app = True
            print("MT5 initialized successfully by Flask app.")
            term_info = mt5.terminal_info()
            if term_info: print(f"MT5 Terminal: {term_info.name}")
            return True
        else:
            print(f"Failed to initialize MT5 from Flask app: {mt5.last_error()}")
            mt5_initialized_by_app = False
            return False
    except Exception as e:
        print(f"Exception during MT5 initialization by Flask app: {e}")
        mt5_initialized_by_app = False
        return False

# Register MT5 shutdown at Flask app exit
@atexit.register
def shutdown_mt5_on_exit():
    global mt5_initialized_by_app
    if mt5 and mt5_initialized_by_app:
        print("Flask app exiting, shutting down MT5 connection initiated by app...")
        mt5.shutdown()
        mt5_initialized_by_app = False
        print("MT5 connection shut down by Flask app.")


# --- Web Routes ---
@app.route('/')
def index():
    return render_template('index.html')

@app.route('/config')
def config_page():
    return render_template('config.html', current_config=current_bot_config_dict)

# --- API Endpoints ---
@app.route('/api/status', methods=['GET'])
def api_status():
    global bot_instance, current_bot_config_dict
    mt5_status = False
    mt5_account_details = None
    if mt5 : # Check if library was even imported
        term_info = mt5.terminal_info() # terminal_info() itself doesn't mean "logged in" but "connected to terminal"
        if term_info and term_info.connected : # terminal_info.connected tells if API is connected to a terminal
            mt5_status = True
            acc_info = mt5.account_info()
            if acc_info:
                mt5_account_details = {
                    "login": acc_info.login, "server": acc_info.server,
                    "balance": acc_info.balance, "equity": acc_info.equity,
                    "currency": acc_info.currency
                }

    response_data = {
        'bot_status': 'stopped',
        'portfolio': None,
        'config': current_bot_config_dict,
        'mt5_connection_status': mt5_status,
        'mt5_account': mt5_account_details
    }
    if bot_instance and bot_instance.is_running:
        response_data['bot_status'] = 'running'
        try:
            response_data['portfolio'] = bot_instance.order_manager.get_portfolio_summary()
        except Exception as e:
            print(f"Error getting portfolio summary for API status: {e}")
            response_data['portfolio'] = {"error": str(e)}
    return jsonify(response_data)


@app.route('/api/start', methods=['POST'])
def api_start():
    global bot_instance, bot_thread, current_bot_config_dict
    if bot_instance and bot_instance.is_running:
        return jsonify({'status': 'error', 'message': 'ربات در حال حاضر در حال اجرا است'}), 400

    print("API: Received start command.")
    try:
        # Determine the true data_mode for TradingBot
        data_source = current_bot_config_dict.get('DATA_SOURCE', 'simulated')
        app_requested_data_format = current_bot_config_dict.get('APP_REQUESTED_DATA_MODE', 'heikin_ashi') # standard or heikin_ashi

        bot_data_mode = ""
        if data_source == "mt5":
            if not connect_to_mt5_if_needed(): # Ensure MT5 is up before starting bot in MT5 mode
                return jsonify({'status': 'error', 'message': 'اتصال به MetaTrader 5 برقرار نشد. ربات شروع نشد.'}), 500
            bot_data_mode = "mt5_" + app_requested_data_format # e.g., "mt5_heikin_ashi" or "mt5_standard"
        else: # simulated
            bot_data_mode = app_requested_data_format # e.g., "heikin_ashi" or "standard"


        class TempConfig: # Create a config object for the bot instance
            def __init__(self, config_dict):
                for key, value in config_dict.items():
                    setattr(self, key, value)

        temp_config_for_bot = TempConfig(current_bot_config_dict.copy())

        data_handler = DataHandler() # DataHandler itself doesn't take config for now
        order_manager = OrderManager(
            initial_capital=temp_config_for_bot.INITIAL_CAPITAL,
            config_module=temp_config_for_bot
        )
        # TODO: Allow strategy selection via UI/config
        strategy = HeikinAshiTrendStrategy()

        bot_instance = TradingBot(
            config=temp_config_for_bot,
            data_handler=data_handler,
            strategy=strategy,
            order_manager=order_manager,
            data_mode=bot_data_mode # Pass the determined combined data_mode
        )

        print(f"Bot instance created with data_mode: {bot_data_mode}. Starting thread...")
        bot_thread = threading.Thread(target=bot_instance.start, daemon=True)
        bot_thread.start()

        return jsonify({'status': 'success', 'message': 'ربات شروع به کار کرد'})
    except Exception as e:
        print(f"Error starting bot: {e}")
        bot_instance = None
        bot_thread = None
        return jsonify({'status': 'error', 'message': f'خطا در شروع ربات: {str(e)}'}), 500

@app.route('/api/stop', methods=['POST'])
def api_stop():
    global bot_instance, bot_thread
    if bot_instance and bot_instance.is_running:
        print("API: Received stop command.")
        try:
            bot_instance.stop()
            print("Waiting for bot thread to join...")
            if bot_thread: bot_thread.join(timeout=10)

            if bot_thread and bot_thread.is_alive():
                print("Warning: Bot thread did not terminate in time.")
            else:
                print("Bot thread joined successfully.")

            bot_instance = None
            bot_thread = None
            # Note: MT5 shutdown is handled by TradingBot.stop() or atexit for app-level init
            return jsonify({'status': 'success', 'message': 'ربات متوقف شد'})
        except Exception as e:
            print(f"Error stopping bot: {e}")
            bot_instance = None
            bot_thread = None
            return jsonify({'status': 'error', 'message': f'خطا در توقف ربات: {str(e)}'}), 500
    else:
        return jsonify({'status': 'error', 'message': 'ربات در حال اجرا نیست'}), 400

@app.route('/api/config', methods=['GET'])
def api_get_config():
    global current_bot_config_dict
    return jsonify(current_bot_config_dict)

@app.route('/api/config', methods=['POST'])
def api_post_config():
    global current_bot_config_dict
    try:
        new_config_data = request.get_json()
        if not new_config_data:
            return jsonify({'status': 'error', 'message': 'داده ای دریافت نشد'}), 400

        print(f"API: Received new config data: {new_config_data}")
        for key, value in new_config_data.items():
            known_float_fields = ['RISK_PER_TRADE_PERCENT', 'DEFAULT_RISK_REWARD_RATIO', 'MIN_STOP_LOSS_PERCENTAGE', 'INITIAL_CAPITAL']
            known_int_fields = ['NUM_CANDLES_FOR_STRATEGY', 'MT5_SLIPPAGE', 'MT5_MAGIC_NUMBER', 'BOT_LOOP_INTERVAL_SECONDS']

            if key in known_float_fields:
                try: current_bot_config_dict[key] = float(value) if value not in [None, ''] else getattr(bot_config_module, key, 0.0)
                except ValueError: print(f"Warning: Could not convert {key} value '{value}' to float.")
            elif key in known_int_fields:
                try: current_bot_config_dict[key] = int(value) if value not in [None, ''] else getattr(bot_config_module, key, 0)
                except ValueError: print(f"Warning: Could not convert {key} value '{value}' to int.")
            elif key == 'SIMULATED_SYMBOLS':
                if isinstance(value, str): current_bot_config_dict[key] = [s.strip() for s in value.split(',') if s.strip()]
                elif isinstance(value, list): current_bot_config_dict[key] = [s.strip() for s in value if isinstance(s, str) and s.strip()]
                else: print(f"Warning: SIMULATED_SYMBOLS value '{value}' is invalid.")
            elif key in ['APP_REQUESTED_DATA_MODE', 'LOG_LEVEL', 'DATA_SOURCE', 'MT5_TIMEFRAME']:
                 current_bot_config_dict[key] = str(value)
            else: # Store other keys as well, might be used by extensions or custom strategies
                current_bot_config_dict[key] = value
                if not hasattr(bot_config_module, key): # Check if it's a completely new key
                     print(f"Warning: Received new config key '{key}' not present in original bot_config_module.")

        return jsonify({'status': 'success', 'message': 'تنظیمات به روز شد. برای اعمال اکثر تغییرات، ربات را مجددا راه اندازی کنید.'})
    except Exception as e:
        print(f"Error updating config: {e}")
        return jsonify({'status': 'error', 'message': f'خطا در به روز رسانی تنظیمات: {str(e)}'}), 500

@app.route('/api/trades', methods=['GET'])
def api_get_trades():
    global bot_instance
    if bot_instance and hasattr(bot_instance, 'order_manager'):
        open_trades = getattr(bot_instance.order_manager, 'open_trades', [])
        closed_trades = getattr(bot_instance.order_manager, 'closed_trades_log', []) # Corrected attribute name
        return jsonify({'open_trades': open_trades, 'closed_trades': closed_trades})
    else:
        return jsonify({'open_trades': [], 'closed_trades': []})

@app.route('/api/historical_data', methods=['GET'])
def api_historical_data():
    source = request.args.get('source', current_bot_config_dict.get('DATA_SOURCE', 'simulated'))
    symbol = request.args.get('symbol', current_bot_config_dict.get('SIMULATED_SYMBOLS', [''])[0] if current_bot_config_dict.get('SIMULATED_SYMBOLS') else 'EURUSD')
    timeframe = request.args.get('timeframe', current_bot_config_dict.get('MT5_TIMEFRAME', 'M1'))
    try:
        count = int(request.args.get('count', str(current_bot_config_dict.get('NUM_CANDLES_FOR_STRATEGY', 100))))
    except ValueError:
        count = 100

    labels = []
    data_points = []

    if source == "mt5":
        if not connect_to_mt5_if_needed():
            return jsonify({'error': 'MetaTrader 5 not connected or available.'}), 503
        # Use a temporary DataHandler instance for this direct call, or ensure global one is MT5 connected
        temp_dh = DataHandler() # Assuming DataHandler can connect if mt5 is available
        if not temp_dh.connect_mt5(): # Ensure this specific DH instance is connected
             return jsonify({'error': 'Failed to connect temporary DataHandler to MT5 for historical data.'}), 503

        ohlcv_data = temp_dh.get_ohlcv_from_mt5(symbol, timeframe, count)
        temp_dh.disconnect_mt5() # Disconnect temporary DH

        for candle in ohlcv_data:
            labels.append(candle['timestamp']) # Already string formatted by get_ohlcv_from_mt5
            data_points.append(candle['close'])
    else: # CSV
        csv_file_path = os.path.join(parent_dir, 'trading_bot', 'data', 'historical_data.csv')
        try:
            with open(csv_file_path, mode='r', newline='', encoding='utf-8') as file:
                reader = csv.DictReader(file)
                for row in reader:
                    if 'Timestamp' in row and 'Close' in row:
                        try:
                            labels.append(row['Timestamp'])
                            data_points.append(float(row['Close']))
                        except ValueError: continue
            if len(labels) > count : # Trim to requested count if CSV is longer
                labels = labels[-count:]
                data_points = data_points[-count:]
        except FileNotFoundError:
            return jsonify({'error': 'Historical CSV data file not found.'}), 404
        except Exception as e:
            return jsonify({'error': f'Error processing CSV data: {str(e)}'}), 500

    if not labels or not data_points:
        return jsonify({'error': f'No data found for {symbol} from source {source}.'}), 404
    return jsonify({'labels': labels, 'data_points': data_points})

@app.route('/api/mt5_symbols', methods=['GET'])
def api_mt5_symbols():
    if not connect_to_mt5_if_needed():
        return jsonify({'symbols': [], 'error': 'MetaTrader 5 not connected or available.'}), 503

    try:
        symbols_info = mt5.symbols_get()
        if symbols_info:
            symbol_list = [s.name for s in symbols_info]
            return jsonify({'symbols': symbol_list})
        else:
            return jsonify({'symbols': [], 'error': f'Failed to get symbols from MT5: {mt5.last_error()}'})
    except Exception as e:
        return jsonify({'symbols': [], 'error': f'Exception getting symbols from MT5: {str(e)}'}), 500

# --- Main Execution ---
if __name__ == '__main__':
    load_initial_config()
    app.run(debug=True, host='0.0.0.0', port=5001, use_reloader=False)
