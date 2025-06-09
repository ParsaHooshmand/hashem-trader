// trading_app/static/js/main.js
console.log("main.js loaded for trading_app");

const API_BASE_URL = '';
let priceChartInstance = null;
let statusInterval = null;

// --- Helper function for API requests ---
async function apiRequest(url, method = 'GET', body = null, showLoadingMessage = true) {
    const options = { method, headers: {} };
    if (method === 'POST' || method === 'PUT') options.headers['Content-Type'] = 'application/json';
    if (body) options.body = JSON.stringify(body);

    try {
        const response = await fetch(API_BASE_URL + url, options);
        if (!response.ok) {
            const errorData = await response.json().catch(() => ({ message: response.statusText }));
            let errorMessage = `خطای API با کد ${response.status}: ${errorData.message || 'خطای ناشناخته.'}`;
            throw new Error(errorMessage);
        }
        const contentType = response.headers.get("content-type");
        if (contentType && contentType.includes("application/json")) return await response.json();
        const textData = await response.text();
        if (!textData && response.ok) return { status: 'success', message: 'عملیات موفق، پاسخی برای نمایش نیست.'};
        return { status: 'success', message: textData };
    } catch (error) {
        console.error('API Request Error:', error);
        throw error instanceof Error ? error : new Error(String(error));
    }
}

// --- Message Display Functions ---
function showBotControlMessage(message, isError = false) {
    const msgElement = document.getElementById('botControlMessage');
    if (msgElement) {
        msgElement.textContent = message;
        msgElement.className = `mt-2 alert ${isError ? 'alert-danger' : 'alert-success'}`;
        setTimeout(() => { msgElement.textContent = ''; msgElement.className = 'mt-2'; }, 5000);
    } else { alert((isError ? "خطا: " : "موفق: ") + message); }
}

function showConfigMessage(message, isError = false, isLoading = false) {
    const statusMessageElement = document.getElementById('configStatusMessage');
    if (statusMessageElement) {
        let alertClass = isLoading ? 'alert-info' : (isError ? 'alert-danger' : 'alert-success');
        statusMessageElement.innerHTML = `<div class="alert ${alertClass}" role="alert">${message}</div>`;
        if (!isLoading && !isError) setTimeout(() => { if (statusMessageElement) statusMessageElement.innerHTML = ''; }, 5000);
    }
}

// --- Dashboard Specific Functions ---
async function fetchBotStatus() {
    const statusTextElement = document.getElementById('botStatusText');
    const cashBalanceElement = document.getElementById('cashBalanceText');
    const openPositionsArea = document.getElementById('openPositionsArea');
    const startButton = document.getElementById('startButton');
    const stopButton = document.getElementById('stopButton');
    const mt5StatusElement = document.getElementById('mt5ConnectionStatusText'); // Assuming new element for MT5 status

    if (!statusTextElement) return;

    try {
        const data = await apiRequest('/api/status', 'GET', null, false);
        const botStatus = data.bot_status || 'unknown';
        if (botStatus === 'running') {
            statusTextElement.textContent = 'وضعیت ربات: در حال اجرا';
            statusTextElement.className = 'status-text text-success';
            if(startButton) startButton.disabled = true;
            if(stopButton) stopButton.disabled = false;
        } else {
            statusTextElement.textContent = 'وضعیت ربات: متوقف شده';
            statusTextElement.className = 'status-text text-danger';
            if(startButton) startButton.disabled = false;
            if(stopButton) stopButton.disabled = true;
        }

        if (data.mt5_connection_status) {
            let mt5Msg = `وضعیت اتصال MT5: متصل (${data.mt5_account?.login || 'ناشناخته'})`;
            if(mt5StatusElement) mt5StatusElement.textContent = mt5Msg; else console.log(mt5Msg);
        } else {
            let mt5Msg = 'وضعیت اتصال MT5: قطع';
            if(mt5StatusElement) mt5StatusElement.textContent = mt5Msg; else console.log(mt5Msg);
        }

        if (data.portfolio && data.portfolio.cash !== undefined) {
            cashBalanceElement.textContent = `سرمایه نقدی: ${formatPrice(data.portfolio.cash, data.portfolio.currency)}`;
        } else { cashBalanceElement.textContent = 'سرمایه نقدی: -'; }

        updatePositionsDisplay(data.portfolio, openPositionsArea);
        fetchTradeHistory();

    } catch (error) {
        statusTextElement.textContent = 'وضعیت ربات: خطا در دریافت وضعیت';
        statusTextElement.className = 'status-text text-warning';
        cashBalanceElement.textContent = 'سرمایه نقدی: -';
        if(openPositionsArea) openPositionsArea.innerHTML = `<p class="text-danger">خطا در بارگذاری پوزیشن‌ها: ${error.message}</p>`;
        if(startButton) startButton.disabled = false;
        if(stopButton) stopButton.disabled = true;
        if(mt5StatusElement) mt5StatusElement.textContent = 'وضعیت اتصال MT5: بررسی ناموفق';
        console.error('Failed to fetch bot status:', error);
    }
}

function updatePositionsDisplay(portfolio, areaElement) {
    if (!areaElement) return;
    if (portfolio && portfolio.positions && portfolio.positions.length > 0) { // MT5 positions are a list
        let positionsHTML = '<ul class="list-group">';
        portfolio.positions.forEach(pos => {
            positionsHTML += `<li class="list-group-item d-flex justify-content-between align-items-center">
                ${pos.symbol}: ${formatQuantity(pos.volume)} (${pos.type === 0 ? 'خرید' : 'فروش'}) @ ${formatPrice(pos.price_open)} | سود: ${formatPrice(pos.profit, portfolio.currency)}
            </li>`;
        });
        positionsHTML += '</ul>';
        areaElement.innerHTML = positionsHTML;
    } else if (portfolio && portfolio.open_trades_cache && Object.keys(portfolio.open_trades_cache).length > 0) { // Simulated positions are dict
        let positionsHTML = '<ul class="list-group">';
        let hasMeaningfulPositions = false;
        for (const [symbol, qty] of Object.entries(portfolio.open_trades_cache)) { // Assuming this is the structure for simulated
             if (parseFloat(qty) > 1e-9) {
                hasMeaningfulPositions = true;
                positionsHTML += `<li class="list-group-item d-flex justify-content-between align-items-center">${symbol}: ${formatQuantity(qty)}</li>`;
             }
        }
        positionsHTML += '</ul>';
        areaElement.innerHTML = hasMeaningfulPositions ? positionsHTML : '<p>بدون پوزیشن باز.</p>';
    }
     else {
        areaElement.innerHTML = '<p>بدون پوزیشن باز.</p>';
    }
}


async function startBot() { /* ... (same as before, ensure showBotControlMessage is used) ... */
    const startButton = document.getElementById('startButton');
    if(startButton) startButton.disabled = true;
    showBotControlMessage('درحال تلاش برای شروع ربات...', false);
    try {
        const response = await apiRequest('/api/start', 'POST');
        showBotControlMessage(response.message || 'ربات با موفقیت شروع به کار کرد.', false);
        setTimeout(fetchBotStatus, 500);
    } catch (error) {
        showBotControlMessage(error.message || 'خطا در شروع ربات.', true);
        if(startButton) startButton.disabled = false;
    }
}
async function stopBot() { /* ... (same as before, ensure showBotControlMessage is used) ... */
    const stopButton = document.getElementById('stopButton');
    if(stopButton) stopButton.disabled = true;
    showBotControlMessage('درحال تلاش برای توقف ربات...', false);
    try {
        const response = await apiRequest('/api/stop', 'POST');
        showBotControlMessage(response.message || 'ربات با موفقیت متوقف شد.', false);
        setTimeout(fetchBotStatus, 500);
    } catch (error) {
        showBotControlMessage(error.message || 'خطا در توقف ربات.', true);
        if(stopButton) stopButton.disabled = false;
    }
}

function formatPrice(price, currency = 'USD') {
    if (price === null || price === undefined || isNaN(parseFloat(price))) return '-';
    // Basic currency symbol handling, can be expanded
    let options = { minimumFractionDigits: 2, maximumFractionDigits: (parseFloat(price) < 1 ? 8 : 2) };
    if (currency && currency !== "USD") { // Only add style if not default USD for simplicity
        options.style = 'currency';
        options.currency = currency;
    }
    return parseFloat(price).toLocaleString('fa-IR', options) + (currency === "USD" && options.style !== 'currency' ? ' $' : '');
}
function formatQuantity(quantity) { /* ... (same as before) ... */
    if (quantity === null || quantity === undefined || isNaN(parseFloat(quantity))) return '-';
    return parseFloat(quantity).toLocaleString('fa-IR', { minimumFractionDigits: 2, maximumFractionDigits: 8 });
}
function translateSide(side) { /* ... (same as before) ... */
    if (!side) return '-';
    if (side.toLowerCase() === 'buy' || side === 0) return 'خرید'; // MT5 type 0 is buy
    if (side.toLowerCase() === 'sell' || side === 1) return 'فروش'; // MT5 type 1 is sell
    return side;
}
function translateStatus(status) { /* ... (same as before) ... */
    if (!status) return '-';
    const statusMap = { 'OPEN': 'باز', 'CLOSED_SL': 'بسته (حد ضرر)', 'CLOSED_TP': 'بسته (حد سود)', 'FILLED': 'انجام شده', 'CLOSED_EXTERNALLY': 'بسته (خارجی)' };
    return statusMap[String(status).toUpperCase()] || status;
}

async function fetchTradeHistory() { /* ... (same as before, ensure P&L calculation is robust for MT5 trades if profit field is used) ... */
    const openTradesTableBody = document.querySelector('#openTradesTable tbody');
    const closedTradesTableBody = document.querySelector('#closedTradesTable tbody');
    if (!openTradesTableBody || !closedTradesTableBody) return;

    try {
        const data = await apiRequest('/api/trades', 'GET', null, false);
        openTradesTableBody.innerHTML = '';
        if (data.open_trades && data.open_trades.length > 0) {
            data.open_trades.forEach(trade => {
                const row = openTradesTableBody.insertRow();
                row.insertCell().textContent = trade.symbol || '-';
                row.insertCell().textContent = translateSide(trade.side !== undefined ? trade.side : trade.type); // trade.type for MT5 positions
                row.insertCell().textContent = formatQuantity(trade.quantity !== undefined ? trade.quantity : trade.volume); // trade.volume for MT5
                row.insertCell().textContent = formatPrice(trade.entry_price !== undefined ? trade.entry_price : trade.price_open); // trade.price_open for MT5
                row.insertCell().textContent = formatPrice(trade.stop_loss_price !== undefined ? trade.stop_loss_price : trade.sl); // trade.sl for MT5
                row.insertCell().textContent = formatPrice(trade.take_profit_price !== undefined ? trade.take_profit_price : trade.tp); // trade.tp for MT5
                row.insertCell().textContent = translateStatus(trade.status || 'باز'); // MT5 positions are implicitly open
            });
        } else { openTradesTableBody.innerHTML = '<tr><td colspan="7" class="text-center">هیچ معامله بازی وجود ندارد.</td></tr>'; }

        closedTradesTableBody.innerHTML = '';
        if (data.closed_trades && data.closed_trades.length > 0) {
            data.closed_trades.forEach(trade => {
                const row = closedTradesTableBody.insertRow();
                let pnl = trade.profit; // Use profit field if available (e.g. from MT5 history/OrderManager log)
                if (pnl === undefined && trade.entry_price && trade.exit_price && trade.quantity) {
                    if (String(trade.side).toLowerCase() === 'buy' || trade.type === 0) {
                        pnl = (trade.exit_price - trade.entry_price) * trade.quantity;
                    } else if (String(trade.side).toLowerCase() === 'sell' || trade.type === 1) {
                        pnl = (trade.entry_price - trade.exit_price) * trade.quantity;
                    }
                }
                row.insertCell().textContent = trade.symbol || '-';
                row.insertCell().textContent = translateSide(trade.side !== undefined ? trade.side : trade.type);
                row.insertCell().textContent = formatQuantity(trade.quantity !== undefined ? trade.quantity : trade.volume);
                row.insertCell().textContent = formatPrice(trade.entry_price !== undefined ? trade.entry_price : trade.price_open);
                row.insertCell().textContent = formatPrice(trade.exit_price);
                row.insertCell().textContent = formatPrice(pnl) + (pnl === undefined ? '' : (pnl >= 0 ? ' ✅' : ' 🔻'));
                row.insertCell().textContent = translateStatus(trade.status || 'بسته شده');
            });
        } else { closedTradesTableBody.innerHTML = '<tr><td colspan="7" class="text-center">هیچ معامله بسته شده‌ای وجود ندارد.</td></tr>'; }
    } catch (error) {
        console.error('Failed to fetch trade history:', error);
        if (openTradesTableBody) openTradesTableBody.innerHTML = `<tr><td colspan="7" class="text-danger text-center">خطا در بارگذاری معاملات باز: ${error.message}</td></tr>`;
        if (closedTradesTableBody) closedTradesTableBody.innerHTML = `<tr><td colspan="7" class="text-danger text-center">خطا در بارگذاری معاملات بسته: ${error.message}</td></tr>`;
    }
}

// --- Charting Functions ---
async function fetchHistoricalData() {
    const chartContainer = document.getElementById('chartContainer');
    if (!chartContainer) return;

    // Get parameters from current config (could be UI elements or a global JS config object)
    // For simplicity, using values that would be loaded by loadConfig into form fields
    // This assumes loadConfig has been called or these fields are pre-filled/have defaults.
    const dataSource = document.getElementById('configDataSource')?.value || current_bot_config_dict.DATA_SOURCE || 'simulated';
    let symbol = (document.getElementById('configSymbols')?.value || current_bot_config_dict.SIMULATED_SYMBOLS[0] || 'EURUSD').split(',')[0].trim(); // Take first symbol for chart
    const timeframe = document.getElementById('configMt5Timeframe')?.value || current_bot_config_dict.MT5_TIMEFRAME || 'M1';
    const count = document.getElementById('configNumCandles')?.value || current_bot_config_dict.NUM_CANDLES_FOR_STRATEGY || 100;

    chartContainer.innerHTML = `<p>در حال بارگذاری داده‌های نمودار برای ${symbol} (${dataSource})...</p>`;
    try {
        const apiUrl = `/api/historical_data?source=${dataSource}&symbol=${symbol}&timeframe=${timeframe}&count=${count}`;
        const response = await apiRequest(apiUrl);
        if (response.labels && response.data_points) {
            if (response.labels.length === 0) {
                 chartContainer.innerHTML = '<p class="text-warning">داده‌ای برای نمایش در نمودار یافت نشد.</p>';
                 return;
            }
            renderPriceChart(response.labels, response.data_points, symbol);
        } else {
            chartContainer.innerHTML = `<p class="text-danger">خطا در فرمت داده‌های نمودار: ${response.error || 'فرمت ناشناخته'}</p>`;
        }
    } catch (error) {
        chartContainer.innerHTML = `<p class="text-danger">خطا در بارگذاری داده‌های نمودار: ${error.message}</p>`;
    }
}

function renderPriceChart(labels, dataPoints, symbol) { /* ... (Add symbol to dataset label) ... */
    const canvas = document.getElementById('priceChartCanvas');
    if (!canvas) { console.error('Price chart canvas not found!'); return; }
    const chartContainer = document.getElementById('chartContainer');
    if (chartContainer && chartContainer.firstChild.nodeName !== 'CANVAS') {
        chartContainer.innerHTML = ''; chartContainer.appendChild(canvas);
    }
    if (priceChartInstance) priceChartInstance.destroy();
    priceChartInstance = new Chart(canvas.getContext('2d'), {
        type: 'line',
        data: {
            labels: labels,
            datasets: [{
                label: `قیمت بسته شدن ${symbol}`,
                data: dataPoints,
                borderColor: 'rgb(75, 192, 192)', backgroundColor: 'rgba(75, 192, 192, 0.2)',
                tension: 0.1, fill: true,
            }]
        },
        options: { /* ... (same as before) ... */
            responsive: true, maintainAspectRatio: false,
            scales: { x: { title: { display: true, text: 'زمان' }, ticks: { autoSkip: true, maxTicksLimit: 20 } }, y: { title: { display: true, text: 'قیمت' } } }, // Increased maxTicksLimit
            plugins: { legend: { display: true, position: 'top' }, title: { display: true, text: `نمودار قیمت تاریخی برای ${symbol}` } }
        }
    });
}

// --- Configuration Page Specific Functions ---
let current_bot_config_dict = {}; // Store config fetched by loadConfig to pass to fetchHistoricalData for chart

async function loadConfig() {
    const configForm = document.getElementById('configForm');
    if (!configForm) return;
    const saveButton = document.getElementById('saveConfigButton');
    const mt5SpecificConfigDiv = document.getElementById('mt5SpecificConfig');

    showConfigMessage('در حال بارگذاری تنظیمات فعلی...', false, true);
    if(saveButton) saveButton.disabled = true;

    try {
        const config = await apiRequest('/api/config');
        current_bot_config_dict = config; // Store globally for chart params

        document.getElementById('configDataSource').value = config.DATA_SOURCE || 'simulated';
        document.getElementById('configAppRequestedDataMode').value = config.APP_REQUESTED_DATA_MODE || 'heikin_ashi';
        document.getElementById('configSymbols').value = Array.isArray(config.SIMULATED_SYMBOLS) ? config.SIMULATED_SYMBOLS.join(',') : (config.SIMULATED_SYMBOLS || '');
        document.getElementById('configInitialCapital').value = config.INITIAL_CAPITAL !== undefined ? config.INITIAL_CAPITAL : '';
        document.getElementById('configRiskPercent').value = config.RISK_PER_TRADE_PERCENT !== undefined ? config.RISK_PER_TRADE_PERCENT : '';
        document.getElementById('configRiskRewardRatio').value = config.DEFAULT_RISK_REWARD_RATIO !== undefined ? config.DEFAULT_RISK_REWARD_RATIO : '';
        document.getElementById('configMinStopLossPercent').value = config.MIN_STOP_LOSS_PERCENTAGE !== undefined ? config.MIN_STOP_LOSS_PERCENTAGE : '';
        document.getElementById('configNumCandles').value = config.NUM_CANDLES_FOR_STRATEGY !== undefined ? config.NUM_CANDLES_FOR_STRATEGY : 50;
        document.getElementById('configLogLevel').value = config.LOG_LEVEL || 'INFO';
        document.getElementById('configBotLoopInterval').value = config.BOT_LOOP_INTERVAL_SECONDS !== undefined ? config.BOT_LOOP_INTERVAL_SECONDS : 60;

        // MT5 specific fields
        document.getElementById('configMt5Timeframe').value = config.MT5_TIMEFRAME || 'M1';
        document.getElementById('configMt5MagicNumber').value = config.MT5_MAGIC_NUMBER !== undefined ? config.MT5_MAGIC_NUMBER : '';
        document.getElementById('configMt5Slippage').value = config.MT5_SLIPPAGE !== undefined ? config.MT5_SLIPPAGE : '';

        toggleMt5Fields(); // Show/hide MT5 fields based on loaded DATA_SOURCE
        showConfigMessage('تنظیمات با موفقیت بارگذاری شد.', false, false);
    } catch (error) {
        showConfigMessage(`خطا در بارگذاری تنظیمات: ${error.message}`, true, false);
    } finally {
        if(saveButton) saveButton.disabled = false;
    }
}

async function saveConfig(event) { /* ... (Ensure it reads new fields: DATA_SOURCE, MT5_TIMEFRAME, MT5_MAGIC_NUMBER, MT5_SLIPPAGE, BOT_LOOP_INTERVAL_SECONDS) ... */
    event.preventDefault();
    const saveButton = document.getElementById('saveConfigButton');
    showConfigMessage('در حال ذخیره تنظیمات...', false, true);
    if(saveButton) saveButton.disabled = true;

    const formData = new FormData(event.target);
    const configData = {};
    formData.forEach((value, key) => {
        const floatFields = ['RISK_PER_TRADE_PERCENT', 'DEFAULT_RISK_REWARD_RATIO', 'MIN_STOP_LOSS_PERCENTAGE', 'INITIAL_CAPITAL'];
        const intFields = ['NUM_CANDLES_FOR_STRATEGY', 'MT5_MAGIC_NUMBER', 'MT5_SLIPPAGE', 'BOT_LOOP_INTERVAL_SECONDS'];

        if (floatFields.includes(key)) configData[key] = value === '' ? null : parseFloat(value);
        else if (intFields.includes(key)) configData[key] = value === '' ? null : parseInt(value, 10);
        else if (key === 'SIMULATED_SYMBOLS') configData[key] = value.split(',').map(s => s.trim()).filter(s => s);
        else configData[key] = value;
    });

    try {
        const response = await apiRequest('/api/config', 'POST', configData);
        showConfigMessage(response.message || 'تنظیمات با موفقیت ذخیره شد.', false, false);
        current_bot_config_dict = { ...current_bot_config_dict, ...configData }; // Update global JS config
    } catch (error) {
        showConfigMessage(error.message || 'خطا در ذخیره تنظیمات.', true, false);
    } finally {
        if(saveButton) saveButton.disabled = false;
    }
}

function toggleMt5Fields() {
    const dataSourceSelect = document.getElementById('configDataSource');
    const mt5ConfigDiv = document.getElementById('mt5SpecificConfig');
    if (dataSourceSelect && mt5ConfigDiv) {
        mt5ConfigDiv.style.display = dataSourceSelect.value === 'mt5' ? 'block' : 'none';
    }
}

// --- Event Listeners ---
document.addEventListener('DOMContentLoaded', function() {
    const startButton = document.getElementById('startButton');
    const stopButton = document.getElementById('stopButton');
    const priceChartCanvas = document.getElementById('priceChartCanvas');
    const refreshDataButton = document.getElementById('refreshDataButton');
    const configForm = document.getElementById('configForm');
    const dataSourceSelect = document.getElementById('configDataSource');

    if (startButton && stopButton) {
        startButton.addEventListener('click', startBot);
        stopButton.addEventListener('click', stopBot);
        fetchBotStatus();
        if (statusInterval) clearInterval(statusInterval);
        statusInterval = setInterval(fetchBotStatus, 10000);
        if (refreshDataButton) {
            refreshDataButton.addEventListener('click', () => {
                fetchBotStatus();
                if (priceChartCanvas) fetchHistoricalData();
            });
        }
    }
    if (priceChartCanvas && !startButton) { // If chart is on a page without controls
        fetchHistoricalData();
    }

    if (configForm) {
        loadConfig().then(() => { // Ensure config is loaded before attaching change listener
             if (dataSourceSelect) {
                dataSourceSelect.addEventListener('change', toggleMt5Fields);
                toggleMt5Fields(); // Initial call based on loaded value
            }
        });
        configForm.addEventListener('submit', saveConfig);
    }
});

window.addEventListener('beforeunload', () => {
    if (statusInterval) clearInterval(statusInterval);
});
