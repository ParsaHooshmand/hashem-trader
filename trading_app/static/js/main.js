// trading_app/static/js/main.js
console.log("main.js loaded for trading_app");

const API_BASE_URL = '';
let priceChartInstance = null;
let statusInterval = null; // For periodic status polling

// --- Helper function for API requests ---
async function apiRequest(url, method = 'GET', body = null, showLoadingMessage = true) {
    // For now, loading messages are handled by calling functions.
    // This could be integrated here if a global loading spinner is used.
    const options = {
        method: method,
        headers: {}
    };
    if (method === 'POST' || method === 'PUT') {
        options.headers['Content-Type'] = 'application/json';
    }
    if (body) {
        options.body = JSON.stringify(body);
    }

    try {
        const response = await fetch(API_BASE_URL + url, options);
        if (!response.ok) {
            const errorData = await response.json().catch(() => ({ message: response.statusText }));
            let errorMessage = `خطای API با کد ${response.status}: `;
            errorMessage += errorData.message || 'خطای ناشناخته. لطفاً کنسول را بررسی کنید.';
            throw new Error(errorMessage);
        }
        const contentType = response.headers.get("content-type");
        if (contentType && contentType.indexOf("application/json") !== -1) {
            return await response.json();
        } else {
            // Handle non-JSON responses, e.g., if an endpoint returns simple text
            // For this app, most API endpoints should return JSON.
            const textData = await response.text();
            // If textData is empty and status is 200-299, it might be a successful "No Content" like response
            if (!textData && response.ok) return { status: 'success', message: 'عملیات با موفقیت انجام شد، پاسخی برای نمایش وجود ندارد.'};
            return { status: 'success', message: textData }; // Or parse if expected non-JSON
        }
    } catch (error) {
        console.error('API Request Error:', error);
        // Ensure the error is an actual Error object with a message property for consistency
        if (error instanceof Error) {
            throw error;
        } else {
            throw new Error(String(error));
        }
    }
}

// --- Message Display Functions ---
function showBotControlMessage(message, isError = false) {
    const msgElement = document.getElementById('botControlMessage');
    if (msgElement) {
        msgElement.textContent = message;
        msgElement.className = `mt-2 alert ${isError ? 'alert-danger' : 'alert-success'}`;
        setTimeout(() => { msgElement.textContent = ''; msgElement.className = 'mt-2'; }, 5000);
    } else { // Fallback if dedicated element not found
        alert((isError ? "خطا: " : "موفق: ") + message);
    }
}

function showConfigMessage(message, isError = false, isLoading = false) {
    const statusMessageElement = document.getElementById('configStatusMessage');
    if (statusMessageElement) {
        let alertClass = 'alert-info'; // For loading
        if (!isLoading) {
            alertClass = isError ? 'alert-danger' : 'alert-success';
        }
        statusMessageElement.innerHTML = `<div class="alert ${alertClass}" role="alert">${message}</div>`;
        if (!isLoading && !isError) { // Auto-dismiss for success messages
            setTimeout(() => {
                if (statusMessageElement) statusMessageElement.innerHTML = '';
            }, 5000);
        }
    }
}


// --- Dashboard Specific Functions ---
async function fetchBotStatus() {
    const statusTextElement = document.getElementById('botStatusText');
    const cashBalanceElement = document.getElementById('cashBalanceText');
    const openPositionsArea = document.getElementById('openPositionsArea');
    const startButton = document.getElementById('startButton');
    const stopButton = document.getElementById('stopButton');

    if (!statusTextElement) return;

    try {
        const data = await apiRequest('/api/status', 'GET', null, false); // No loading msg for polling
        if (data.bot_status === 'running') {
            statusTextElement.textContent = 'وضعیت ربات: در حال اجرا';
            statusTextElement.className = 'status-text text-success';
            if(startButton) startButton.disabled = true;
            if(stopButton) stopButton.disabled = false;
        } else { // 'stopped' or any other status
            statusTextElement.textContent = 'وضعیت ربات: متوقف شده';
            statusTextElement.className = 'status-text text-danger';
            if(startButton) startButton.disabled = false;
            if(stopButton) stopButton.disabled = true;
        }

        if (data.portfolio && data.portfolio.cash !== undefined) {
            cashBalanceElement.textContent = `سرمایه نقدی: ${parseFloat(data.portfolio.cash).toLocaleString('fa-IR', { style: 'currency', currency: 'USD' })}`;
        } else {
            cashBalanceElement.textContent = 'سرمایه نقدی: -';
        }

        if (data.portfolio && data.portfolio.positions && Object.keys(data.portfolio.positions).length > 0) {
            let positionsHTML = '<ul class="list-group">';
            let hasMeaningfulPositions = false;
            for (const [symbol, qty] of Object.entries(data.portfolio.positions)) {
                 if (parseFloat(qty) > 1e-9) {
                    hasMeaningfulPositions = true;
                    positionsHTML += `<li class="list-group-item d-flex justify-content-between align-items-center">${symbol}: ${parseFloat(qty).toLocaleString('fa-IR', {minimumFractionDigits: 2, maximumFractionDigits: 8})}</li>`;
                 }
            }
            positionsHTML += '</ul>';
            openPositionsArea.innerHTML = hasMeaningfulPositions ? positionsHTML : '<p>بدون پوزیشن باز.</p>';
        } else if (data.portfolio) {
            openPositionsArea.innerHTML = '<p>بدون پوزیشن باز.</p>';
        } else {
             openPositionsArea.innerHTML = '<p>اطلاعات پوزیشن در دسترس نیست.</p>';
        }

        fetchTradeHistory();

    } catch (error) {
        statusTextElement.textContent = 'وضعیت ربات: خطا در دریافت وضعیت';
        statusTextElement.className = 'status-text text-warning';
        cashBalanceElement.textContent = 'سرمایه نقدی: -';
        openPositionsArea.innerHTML = `<p class="text-danger">خطا در بارگذاری پوزیشن‌ها: ${error.message}</p>`;
        if(startButton) startButton.disabled = false; // Enable start if status unknown
        if(stopButton) stopButton.disabled = true;
        console.error('Failed to fetch bot status:', error);
    }
}

async function startBot() {
    const startButton = document.getElementById('startButton');
    const stopButton = document.getElementById('stopButton');
    if(startButton) startButton.disabled = true;
    showBotControlMessage('درحال تلاش برای شروع ربات...', false);

    try {
        const response = await apiRequest('/api/start', 'POST');
        showBotControlMessage(response.message || 'ربات با موفقیت شروع به کار کرد.', false);
        setTimeout(fetchBotStatus, 500);
    } catch (error) {
        showBotControlMessage(error.message || 'خطا در شروع ربات.', true);
        if(startButton) startButton.disabled = false; // Re-enable on error
        // fetchBotStatus(); // Refresh status to show it's likely still stopped
    } finally {
        // Final state of buttons will be set by fetchBotStatus
    }
}

async function stopBot() {
    const startButton = document.getElementById('startButton');
    const stopButton = document.getElementById('stopButton');
    if(stopButton) stopButton.disabled = true;
    showBotControlMessage('درحال تلاش برای توقف ربات...', false);

    try {
        const response = await apiRequest('/api/stop', 'POST');
        showBotControlMessage(response.message || 'ربات با موفقیت متوقف شد.', false);
        setTimeout(fetchBotStatus, 500);
    } catch (error) {
        showBotControlMessage(error.message || 'خطا در توقف ربات.', true);
        if(stopButton) stopButton.disabled = false; // Re-enable on error
        // fetchBotStatus();
    } finally {
        // Final state of buttons will be set by fetchBotStatus
    }
}

function formatPrice(price) {
    if (price === null || price === undefined || isNaN(parseFloat(price))) return '-';
    return parseFloat(price).toLocaleString('fa-IR', { minimumFractionDigits: 2, maximumFractionDigits: (parseFloat(price) < 1 ? 8 : 2) });
}

function formatQuantity(quantity) {
    if (quantity === null || quantity === undefined || isNaN(parseFloat(quantity))) return '-';
    return parseFloat(quantity).toLocaleString('fa-IR', { minimumFractionDigits: 2, maximumFractionDigits: 8 });
}

function translateSide(side) {
    if (!side) return '-';
    if (side.toLowerCase() === 'buy') return 'خرید';
    if (side.toLowerCase() === 'sell') return 'فروش';
    return side;
}

function translateStatus(status) {
    if (!status) return '-';
    const statusMap = {
        'OPEN': 'باز',
        'CLOSED_SL': 'بسته (حد ضرر)',
        'CLOSED_TP': 'بسته (حد سود)',
        'FILLED': 'انجام شده'
    };
    return statusMap[status.toUpperCase()] || status;
}

async function fetchTradeHistory() {
    const openTradesTableBody = document.querySelector('#openTradesTable tbody');
    const closedTradesTableBody = document.querySelector('#closedTradesTable tbody');
    const noTradesMessageElement = document.getElementById('noTradesMessage'); // Assuming this exists

    if (!openTradesTableBody || !closedTradesTableBody) return;

    try {
        const data = await apiRequest('/api/trades', 'GET', null, false); // No loading message for polling

        openTradesTableBody.innerHTML = '';
        if (data.open_trades && data.open_trades.length > 0) {
            data.open_trades.forEach(trade => {
                const row = openTradesTableBody.insertRow();
                row.insertCell().textContent = trade.symbol || '-';
                row.insertCell().textContent = translateSide(trade.side);
                row.insertCell().textContent = formatQuantity(trade.quantity);
                row.insertCell().textContent = formatPrice(trade.entry_price);
                row.insertCell().textContent = formatPrice(trade.stop_loss_price);
                row.insertCell().textContent = formatPrice(trade.take_profit_price);
                row.insertCell().textContent = translateStatus(trade.status);
            });
        } else {
            openTradesTableBody.innerHTML = '<tr><td colspan="7" class="text-center">هیچ معامله بازی وجود ندارد.</td></tr>';
        }

        closedTradesTableBody.innerHTML = '';
        if (data.closed_trades && data.closed_trades.length > 0) {
            data.closed_trades.forEach(trade => {
                const row = closedTradesTableBody.insertRow();
                let pnl = 0;
                if (trade.entry_price && trade.exit_price && trade.quantity) {
                    if (trade.side.toLowerCase() === 'buy') {
                        pnl = (trade.exit_price - trade.entry_price) * trade.quantity;
                    } else if (trade.side.toLowerCase() === 'sell') {
                        pnl = (trade.entry_price - trade.exit_price) * trade.quantity;
                    }
                }
                row.insertCell().textContent = trade.symbol || '-';
                row.insertCell().textContent = translateSide(trade.side);
                row.insertCell().textContent = formatQuantity(trade.quantity);
                row.insertCell().textContent = formatPrice(trade.entry_price);
                row.insertCell().textContent = formatPrice(trade.exit_price);
                row.insertCell().textContent = formatPrice(pnl) + (pnl >= 0 ? ' ✅' : ' 🔻');
                row.insertCell().textContent = translateStatus(trade.status);
            });
        } else {
            closedTradesTableBody.innerHTML = '<tr><td colspan="7" class="text-center">هیچ معامله بسته شده‌ای وجود ندارد.</td></tr>';
        }

        if (noTradesMessageElement) { // This was an older way, tables now show their own messages
            noTradesMessageElement.style.display = 'none';
        }

    } catch (error) {
        console.error('Failed to fetch trade history:', error);
        if (openTradesTableBody) openTradesTableBody.innerHTML = `<tr><td colspan="7" class="text-danger text-center">خطا در بارگذاری معاملات باز: ${error.message}</td></tr>`;
        if (closedTradesTableBody) closedTradesTableBody.innerHTML = `<tr><td colspan="7" class="text-danger text-center">خطا در بارگذاری معاملات بسته: ${error.message}</td></tr>`;
    }
}

// --- Charting Functions ---
async function fetchHistoricalData(symbol = 'default') {
    const chartContainer = document.getElementById('chartContainer');
    if (!chartContainer) return;
    chartContainer.innerHTML = '<p>در حال بارگذاری داده‌های نمودار...</p>';
    try {
        const response = await apiRequest(`/api/historical_data?symbol=${symbol}`);
        if (response.labels && response.data_points) {
            if (response.labels.length === 0) {
                 chartContainer.innerHTML = '<p class="text-warning">داده‌ای برای نمایش در نمودار یافت نشد.</p>';
                 return;
            }
            renderPriceChart(response.labels, response.data_points);
        } else {
            console.error('Historical data response is not in expected format:', response);
            chartContainer.innerHTML = `<p class="text-danger">خطا در فرمت داده‌های نمودار: ${response.error || 'فرمت ناشناخته'}</p>`;
        }
    } catch (error) {
        console.error('Failed to fetch historical data for chart:', error);
        chartContainer.innerHTML = `<p class="text-danger">خطا در بارگذاری داده‌های نمودار: ${error.message}</p>`;
    }
}

function renderPriceChart(labels, dataPoints) {
    const canvas = document.getElementById('priceChartCanvas');
    if (!canvas) {
        console.error('Price chart canvas not found!');
        return;
    }
    // If chart container was showing loading/error, clear it for canvas
    const chartContainer = document.getElementById('chartContainer');
    if (chartContainer && chartContainer.firstChild.nodeName !== 'CANVAS') {
        chartContainer.innerHTML = ''; // Clear placeholder text
        chartContainer.appendChild(canvas); // Re-add canvas if it was removed
    }


    if (priceChartInstance) {
        priceChartInstance.destroy();
    }

    priceChartInstance = new Chart(canvas.getContext('2d'), {
        type: 'line',
        data: {
            labels: labels,
            datasets: [{
                label: 'قیمت بسته شدن',
                data: dataPoints,
                borderColor: 'rgb(75, 192, 192)',
                backgroundColor: 'rgba(75, 192, 192, 0.2)',
                tension: 0.1,
                fill: true,
            }]
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            scales: {
                x: { title: { display: true, text: 'زمان' }, ticks: { autoSkip: true, maxTicksLimit: 15 } },
                y: { title: { display: true, text: 'قیمت' } }
            },
            plugins: {
                legend: { display: true, position: 'top' },
                title: { display: true, text: 'نمودار قیمت تاریخی' }
            }
        }
    });
}

// --- Configuration Page Specific Functions ---
async function loadConfig() {
    const configForm = document.getElementById('configForm');
    if (!configForm) return;
    const saveButton = document.getElementById('saveConfigButton');

    showConfigMessage('در حال بارگذاری تنظیمات فعلی...', true, true); // isLoading = true
    if(saveButton) saveButton.disabled = true;

    try {
        const config = await apiRequest('/api/config');
        document.getElementById('configSymbols').value = Array.isArray(config.SIMULATED_SYMBOLS) ? config.SIMULATED_SYMBOLS.join(',') : (config.SIMULATED_SYMBOLS || '');
        document.getElementById('configInitialCapital').value = config.INITIAL_CAPITAL !== undefined ? config.INITIAL_CAPITAL : '';
        document.getElementById('configRiskPercent').value = config.RISK_PER_TRADE_PERCENT !== undefined ? config.RISK_PER_TRADE_PERCENT : '';
        document.getElementById('configRiskRewardRatio').value = config.DEFAULT_RISK_REWARD_RATIO !== undefined ? config.DEFAULT_RISK_REWARD_RATIO : '';
        document.getElementById('configMinStopLossPercent').value = config.MIN_STOP_LOSS_PERCENTAGE !== undefined ? config.MIN_STOP_LOSS_PERCENTAGE : '';
        document.getElementById('configAppRequestedDataMode').value = config.APP_REQUESTED_DATA_MODE || 'heikin_ashi';
        document.getElementById('configLogLevel').value = config.LOG_LEVEL || 'INFO';
        showConfigMessage('تنظیمات با موفقیت بارگذاری شد.', false, false); // Success, not loading
    } catch (error) {
        showConfigMessage(`خطا در بارگذاری تنظیمات: ${error.message}`, true, false); // isError=true, not loading
    } finally {
        if(saveButton) saveButton.disabled = false;
    }
}

async function saveConfig(event) {
    event.preventDefault();
    const saveButton = document.getElementById('saveConfigButton');
    showConfigMessage('در حال ذخیره تنظیمات...', true, true); // isLoading = true
    if(saveButton) saveButton.disabled = true;

    const formData = new FormData(event.target);
    const configData = {};
    formData.forEach((value, key) => {
        const numFields = ['INITIAL_CAPITAL', 'RISK_PER_TRADE_PERCENT', 'DEFAULT_RISK_REWARD_RATIO', 'MIN_STOP_LOSS_PERCENTAGE'];
        if (numFields.includes(key)) {
            configData[key] = value === '' ? null : parseFloat(value); // Allow empty to be null or handle in backend
        } else if (key === 'SIMULATED_SYMBOLS') {
            configData[key] = value.split(',').map(s => s.trim()).filter(s => s);
        }
        else {
            configData[key] = value;
        }
    });

    try {
        const response = await apiRequest('/api/config', 'POST', configData);
        showConfigMessage(response.message || 'تنظیمات با موفقیت ذخیره شد.', false, false); // Success
    } catch (error) {
        showConfigMessage(error.message || 'خطا در ذخیره تنظیمات.', true, false); // Error
    } finally {
        if(saveButton) saveButton.disabled = false;
    }
}

// --- Event Listeners ---
document.addEventListener('DOMContentLoaded', function() {
    // Dashboard page
    const startButton = document.getElementById('startButton');
    const stopButton = document.getElementById('stopButton');
    const priceChartCanvas = document.getElementById('priceChartCanvas');
    const refreshDataButton = document.getElementById('refreshDataButton');


    if (startButton && stopButton) {
        startButton.addEventListener('click', startBot);
        stopButton.addEventListener('click', stopBot);
        fetchBotStatus();
        if (statusInterval) clearInterval(statusInterval); // Clear existing interval if any
        statusInterval = setInterval(fetchBotStatus, 10000); // Poll every 10 seconds
        if (refreshDataButton) {
            refreshDataButton.addEventListener('click', () => {
                fetchBotStatus(); // This already calls fetchTradeHistory
                if (priceChartCanvas) fetchHistoricalData();
            });
        }
    }
    if (priceChartCanvas && !startButton) { // Ensure chart loads even if start/stop buttons aren't on a sub-page
        fetchHistoricalData();
    }


    // Config page
    const configForm = document.getElementById('configForm');
    if (configForm) {
        loadConfig();
        configForm.addEventListener('submit', saveConfig);
    }
});

// Clear interval when user navigates away (for traditional navigation)
window.addEventListener('beforeunload', () => {
    if (statusInterval) clearInterval(statusInterval);
});
