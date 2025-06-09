from flask import Flask, render_template, url_for, request, jsonify
import sys
import os
import threading
import time
import json # For potential config persistence
import csv # For reading historical data CSV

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
    from bot.strategies.heikin_ashi_strategy import HeikinAshiTrendStrategy # Default strategy
    # from bot.strategies.simple_strategy import SimpleStrategy # Alternative
    import config as bot_config_module # The actual config.py from trading_bot
    print("Successfully imported TradingBot components and configuration module.")
except ImportError as e:
    print(f"CRITICAL Error importing from trading_bot: {e}. Flask app might not function correctly.")
    # In a production scenario, you might want to exit or raise a more critical error.
    # For development, we can let it proceed to see Flask errors if any.

app = Flask(__name__)

# --- Global Variables for Bot Management ---
bot_instance = None
bot_thread = None
# current_bot_config_dict will store a mutable copy of settings derived from bot_config_module
# and potentially updated by the UI.
current_bot_config_dict = {}

def load_initial_config():
    """Loads configuration from trading_bot.config into current_bot_config_dict."""
    global current_bot_config_dict
    print("Loading initial configuration for the bot from trading_bot.config...")
    # Iterate over attributes in the module that don't start with '__'
    for key in dir(bot_config_module):
        if not key.startswith('__'):
            current_bot_config_dict[key] = getattr(bot_config_module, key)

    # Ensure critical keys used by bot/OrderManager are present, even if not directly in config.py
    # For example, INITIAL_CAPITAL is used by OrderManager via config object.
    # If any values here are intended to be *overrides* or *UI-specific additions* to what's in config.py,
    # they can be set here. For now, we mostly mirror config.py.
    if 'INITIAL_CAPITAL' not in current_bot_config_dict:
         current_bot_config_dict['INITIAL_CAPITAL'] = 10000.0 # Default if not in config.py
         print(f"Set default INITIAL_CAPITAL to {current_bot_config_dict['INITIAL_CAPITAL']}")

    # Add other necessary defaults if they might be missing from a minimal config.py
    # For example, if the UI expects to control data_mode:
    current_bot_config_dict['APP_REQUESTED_DATA_MODE'] = 'heikin_ashi' # Default for UI selection

    print(f"Initial configuration loaded: {list(current_bot_config_dict.keys())}")


# --- Web Routes ---
@app.route('/')
def index():
    return render_template('index.html')

@app.route('/config')
def config_page():
    # Pass the current_bot_config_dict to the template for display if needed later
    return render_template('config.html', current_config=current_bot_config_dict)

# --- API Endpoints ---
@app.route('/api/status', methods=['GET'])
def api_status():
    global bot_instance, current_bot_config_dict
    if bot_instance and bot_instance.is_running:
        try:
            # portfolio_summary might involve locks if accessed by multiple threads,
            # but OrderManager methods are currently synchronous.
            portfolio = bot_instance.order_manager.get_portfolio_summary()
            # Strip non-serializable parts from portfolio if any (e.g. full objects)
            # For now, assume it returns serializable dicts.
        except Exception as e:
            print(f"Error getting portfolio summary: {e}")
            portfolio = {"error": str(e)}
        return jsonify({'bot_status': 'running', 'portfolio': portfolio, 'config': current_bot_config_dict})
    else:
        return jsonify({'bot_status': 'stopped', 'portfolio': None, 'config': current_bot_config_dict})

@app.route('/api/start', methods=['POST'])
def api_start():
    global bot_instance, bot_thread, current_bot_config_dict
    if bot_instance and bot_instance.is_running:
        return jsonify({'status': 'error', 'message': 'ربات در حال حاضر در حال اجرا است'}), 400

    print("API: Received start command.")
    try:
        # Create a temporary config object or class instance from current_bot_config_dict
        # for the bot instance, as the bot components expect an object with attributes.
        class TempConfig:
            def __init__(self, config_dict):
                for key, value in config_dict.items():
                    setattr(self, key, value)

        temp_config_for_bot = TempConfig(current_bot_config_dict.copy())

        # Ensure necessary attributes for OrderManager are on this temp_config_for_bot
        # These should have been loaded into current_bot_config_dict by load_initial_config()
        # from bot_config_module.
        # Example: temp_config_for_bot.RISK_PER_TRADE_PERCENT, temp_config_for_bot.DEFAULT_RISK_REWARD_RATIO etc.

        data_handler = DataHandler()
        order_manager = OrderManager(
            initial_capital=temp_config_for_bot.INITIAL_CAPITAL,
            config_module=temp_config_for_bot # Pass the temp config object
        )
        strategy = HeikinAshiTrendStrategy() # TODO: Make strategy selectable via UI/config

        bot_instance = TradingBot(
            config=temp_config_for_bot, # Pass the temp config object
            data_handler=data_handler,
            strategy=strategy,
            order_manager=order_manager,
            data_mode=current_bot_config_dict.get('APP_REQUESTED_DATA_MODE', 'heikin_ashi')
        )

        print("Bot instance created. Starting thread...")
        bot_thread = threading.Thread(target=bot_instance.start, daemon=True)
        bot_thread.start()

        return jsonify({'status': 'success', 'message': 'ربات شروع به کار کرد'})
    except Exception as e:
        print(f"Error starting bot: {e}")
        bot_instance = None # Ensure cleanup if partial start
        bot_thread = None
        return jsonify({'status': 'error', 'message': f'خطا در شروع ربات: {str(e)}'}), 500


@app.route('/api/stop', methods=['POST'])
def api_stop():
    global bot_instance, bot_thread
    if bot_instance and bot_instance.is_running:
        print("API: Received stop command.")
        try:
            bot_instance.stop() # Signal the bot to stop its loop
            print("Waiting for bot thread to join...")
            bot_thread.join(timeout=10) # Wait up to 10 seconds

            if bot_thread.is_alive():
                print("Warning: Bot thread did not terminate in time.")
                # Potentially more forceful cleanup if necessary, but be careful with shared resources
            else:
                print("Bot thread joined successfully.")

            bot_instance = None
            bot_thread = None
            return jsonify({'status': 'success', 'message': 'ربات متوقف شد'})
        except Exception as e:
            print(f"Error stopping bot: {e}")
            # Attempt to nullify even if error during stop sequence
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
        # Basic validation could be added here (e.g. type checks)
        for key, value in new_config_data.items():
            if key in current_bot_config_dict: # Only update known keys or allow new ones?
                 # Example: Type casting for known numeric fields
                known_float_fields = ['RISK_PER_TRADE_PERCENT', 'DEFAULT_RISK_REWARD_RATIO', 'MIN_STOP_LOSS_PERCENTAGE', 'INITIAL_CAPITAL']
                known_int_fields = ['NUM_CANDLES_FOR_STRATEGY'] # New field

                if key in known_float_fields:
                    try:
                        current_bot_config_dict[key] = float(value) if value not in [None, ''] else getattr(bot_config_module, key, None) # Revert to default or None if empty
                    except ValueError:
                        print(f"Warning: Could not convert {key} value '{value}' to float. Keeping old value: {current_bot_config_dict.get(key)}")
                elif key in known_int_fields:
                    try:
                        current_bot_config_dict[key] = int(value) if value not in [None, ''] else getattr(bot_config_module, key, None)
                    except ValueError:
                        print(f"Warning: Could not convert {key} value '{value}' to int. Keeping old value: {current_bot_config_dict.get(key)}")
                elif key == 'SIMULATED_SYMBOLS':
                    if isinstance(value, str):
                         current_bot_config_dict[key] = [s.strip() for s in value.split(',') if s.strip()] # Ensure non-empty strings
                    elif isinstance(value, list) and all(isinstance(s, str) for s in value): # Already a list of strings
                        current_bot_config_dict[key] = [s.strip() for s in value if s.strip()]
                    else:
                        print(f"Warning: SIMULATED_SYMBOLS value '{value}' is not a list of strings or comma-separated string. Keeping old value.")
                elif key in ['APP_REQUESTED_DATA_MODE', 'LOG_LEVEL']: # These are string selects
                     current_bot_config_dict[key] = str(value)
                else: # For other keys, or if a key is not in current_bot_config_dict but is known by bot_config_module
                    current_bot_config_dict[key] = value # Store it anyway, bot might use it
                    if not hasattr(bot_config_module, key):
                         print(f"Warning: Received new config key '{key}' not present in original bot_config_module. It will be stored.")
            # No 'else' for unknown keys, just update what's sent from form.
            # If a key from bot_config_module is NOT sent by the form, it remains untouched in current_bot_config_dict.


        # Optional: Persist current_bot_config_dict to a file (e.g., app_config.json)
        # with open('app_config.json', 'w') as f:
        #     json.dump(current_bot_config_dict, f, indent=4)
        # print("Configuration saved to app_config.json")

        return jsonify({'status': 'success', 'message': 'تنظیمات به روز شد. برای اعمال اکثر تغییرات، ربات را مجددا راه اندازی کنید.'})
    except Exception as e:
        print(f"Error updating config: {e}")
        return jsonify({'status': 'error', 'message': f'خطا در به روز رسانی تنظیمات: {str(e)}'}), 500

@app.route('/api/trades', methods=['GET'])
def api_get_trades():
    global bot_instance
    if bot_instance and hasattr(bot_instance, 'order_manager'):
        # Ensure OrderManager methods return serializable data
        open_trades = bot_instance.order_manager.open_trades # Assuming this is a list of dicts
        closed_trades = bot_instance.order_manager.closed_trades # Assuming this is a list of dicts
        return jsonify({'open_trades': open_trades, 'closed_trades': closed_trades})
    else:
        return jsonify({'open_trades': [], 'closed_trades': []})

@app.route('/api/historical_data', methods=['GET'])
def api_historical_data():
    # symbol = request.args.get('symbol', default='default_symbol_from_config_or_fixed')
    # For now, hardcode the path to the existing CSV used by backtester.
    # This assumes 'trading_bot' and 'trading_app' are siblings.
    csv_file_path = os.path.join(parent_dir, 'trading_bot', 'data', 'historical_data.csv')

    labels = []
    data_points = []

    try:
        with open(csv_file_path, mode='r', newline='', encoding='utf-8') as file:
            reader = csv.DictReader(file)
            for row in reader:
                # Assuming CSV has 'Timestamp' and 'Close' columns
                # Basic validation:
                if 'Timestamp' not in row or 'Close' not in row:
                    print(f"Skipping row due to missing Timestamp or Close: {row}")
                    continue
                try:
                    labels.append(row['Timestamp']) # Or format this timestamp as needed
                    data_points.append(float(row['Close']))
                except ValueError:
                    print(f"Skipping row due to invalid Close price: {row}")
                    continue

        if not labels or not data_points:
            return jsonify({'error': 'No data found or CSV format error.'}), 404

        return jsonify({'labels': labels, 'data_points': data_points})
    except FileNotFoundError:
        print(f"Historical data file not found at: {csv_file_path}")
        return jsonify({'error': 'Historical data file not found.'}), 404
    except Exception as e:
        print(f"Error reading historical data CSV: {e}")
        return jsonify({'error': f'Error processing historical data: {str(e)}'}), 500


# --- Main Execution ---
if __name__ == '__main__':
    load_initial_config() # Load config from trading_bot.config into current_bot_config_dict

    # Attempt to install Flask if not already present (useful for sandbox environments)
    # This check is more for CLI execution, actual import for Flask app is at the top.
    try:
        import flask
    except ImportError:
        print("Flask not found prior to app.run, attempting to install (might be redundant if already tried)...")
        import subprocess
        try:
            subprocess.check_call([sys.executable, "-m", "pip", "install", "Flask"])
            print("Flask installed successfully via subprocess call.")
        except Exception as e:
            print(f"Failed to install Flask via subprocess: {e}")
            print("Please ensure Flask is installed in your environment.")
            sys.exit(1) # Exit if Flask cannot be installed/imported

    app.run(debug=True, host='0.0.0.0', port=5001, use_reloader=False) # use_reloader=False is good for threaded apps
