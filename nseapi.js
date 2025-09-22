const yahooFinance = require("yahoo-finance2").default;
const symbols = require("./nse_symbols.json"); // ~2155 NSE symbols

// Fetch first N stock quotes
async function getQuotes(limit = 10) {
  try {
    const data = await yahooFinance.quote(
      symbols.slice(0, limit).map(s => `${s}.NS`)
    );
    return data;
  } catch (err) {
    return { error: "Failed to fetch from Yahoo", details: err.message };
  }
}

// NIFTY 50 companies (static list for now)
const nifty50 = [
  "RELIANCE","TCS","INFY","HDFCBANK","ICICIBANK","HINDUNILVR","ITC","LT",
  "SBIN","BHARTIARTL","KOTAKBANK","BAJFINANCE","WIPRO","AXISBANK","ASIANPAINT",
  "HCLTECH","SUNPHARMA","MARUTI","NTPC","ONGC","POWERGRID","ADANIENT","ADANIPORTS",
  "TITAN","ULTRACEMCO","NESTLEIND","M&M","BAJAJFINSV","GRASIM","TECHM","TATASTEEL",
  "CIPLA","HDFCLIFE","DRREDDY","COALINDIA","BRITANNIA","BPCL","DIVISLAB","HEROMOTOCO",
  "JSWSTEEL","EICHERMOT","SHREECEM","SBILIFE","TATACONSUM","APOLLOHOSP","UPL",
  "BAJAJ-AUTO","HINDALCO","INDUSINDBK"
];

async function getNifty50() {
  try {
    const data = await yahooFinance.quote(nifty50.map(s => `${s}.NS`));
    return data;
  } catch (err) {
    return { error: "Failed to fetch NIFTY50", details: err.message };
  }
}

module.exports = { getQuotes, getNifty50 };
