# Python Trading Bot Framework

## Overview

This project is a Python-based trading bot framework designed for developing and testing various trading strategies. The initial goal is to support strategies based on Smart Money Concepts (SMC) and Price Action. Future enhancements may include strategies utilizing Heikin Ashi candles and other advanced techniques.

**Disclaimer:** This is a software development project for educational and experimental purposes. Trading financial instruments involves significant risk. Any strategies implemented or discussed are not financial advice. Past performance is not indicative of future results. Use at your own risk.

## Current Status

The foundational framework for the bot is currently under development. Core components such as the main bot engine, data handling (simulated), strategy interface, and basic order management (simulated) are being established.

## Structure

- `main.py`: The main entry point to run the bot.
- `config.py`: Configuration file for bot settings.
- `bot/`: Directory containing the core bot logic.
  - `core.py`: The main `TradingBot` class.
  - `data_handler.py`: Handles fetching and providing market data (currently simulated).
  - `strategy.py`: Abstract base class for trading strategies.
  - `order_manager.py`: Manages simulated order execution and portfolio.
  - `strategies/`: Directory for concrete strategy implementations.
    - `simple_strategy.py`: A basic example strategy.
- `tests/`: Directory for unit tests (to be developed).

## Getting Started (Simulated Environment)

1. Ensure you have Python 3.x installed.
2. Clone the repository (if applicable).
3. Navigate to the `trading_bot` directory.
4. Run the bot:
   ```bash
   python main.py
   ```
This will run the bot using simulated data and the `SimpleStrategy`.

## Future Development Ideas (Post-Foundation)

- Implementation of advanced strategies (SMC, Price Action).
- Integration with Heikin Ashi candles.
- Connection to live cryptocurrency exchange APIs.
- Robust backtesting framework.
- Enhanced risk management features.
- Detailed logging and performance tracking.
