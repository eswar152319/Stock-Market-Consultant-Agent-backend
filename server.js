// ---------------- Imports ----------------
const express = require("express");
const cors = require("cors");
const fs = require("fs");
const path = require("path");
const yf = require("yahoo-finance2").default;

// ---------------- App Setup ----------------
const app = express();
app.use(cors());
app.use(express.json());

// ---------------- NSE Symbols ----------------
const symbolsPath = path.join(__dirname, "nse_symbols.json");
let allSymbols = [];

if (fs.existsSync(symbolsPath)) {
  allSymbols = JSON.parse(fs.readFileSync(symbolsPath, "utf8"));
  console.log(`✅ Loaded ${allSymbols.length} NSE symbols`);
} else {
  console.warn("⚠️ nse_symbols.json not found! Add it first.");
}

// ---------------- Test Endpoint ----------------
app.get("/", (req, res) => {
  res.send("🚀 NSE Yahoo Finance API is running");
});

// ---------------- Utility: Fetch Quotes ----------------
async function fetchQuotes(symbols) {
  const promises = symbols.map((s) => yf.quote(s + ".NS"));
  return Promise.allSettled(promises).then((results) =>
    results.filter((r) => r.status === "fulfilled").map((r) => r.value)
  );
}

// ---------------- Quotes Endpoint ----------------
app.get("/quotes/:limit", async (req, res) => {
  const limit = parseInt(req.params.limit) || 50;
  const subset = allSymbols.slice(0, limit);

  try {
    const data = await fetchQuotes(subset);
    res.json(data);
  } catch (err) {
    console.error("Yahoo error:", err);
    res.status(500).json({ error: "Failed to fetch quotes", details: err.message });
  }
});

// ---------------- All Stocks Endpoint ----------------
async function fetchInChunks(symbols, chunkSize = 100) {
  const results = [];
  for (let i = 0; i < symbols.length; i += chunkSize) {
    const chunk = symbols.slice(i, i + chunkSize);
    const data = await fetchQuotes(chunk);
    results.push(...data);
  }
  return results;
}

app.get("/all-stocks", async (req, res) => {
  try {
    const results = await fetchInChunks(allSymbols, 100);
    res.json(results);
  } catch (err) {
    res.status(500).json({ error: "Failed to fetch all stocks", details: err.message });
  }
});

// ---------------- History Endpoint ----------------
app.get("/history", async (req, res) => {
  const symbolRaw = req.query.symbol;
  const interval = req.query.interval || "1d";
  let range = req.query.range || "6mo";
  const limit = parseInt(req.query.limit) || 100;

  if (!symbolRaw) {
    return res.status(400).json({ error: "Missing symbol" });
  }

  // Ensure NSE symbol has .NS
  const symbol = symbolRaw.endsWith(".NS") ? symbolRaw : `${symbolRaw}.NS`;

  try {
    let result;
    const intradayIntervals = ["1m", "2m", "5m", "15m", "30m", "60m", "90m"];
    if (intradayIntervals.includes(interval)) {
      // Intraday → only last 30 days allowed
      const period2Date = new Date();
      const period1Date = new Date();
      period1Date.setDate(period2Date.getDate() - 30);
      const period1 = Math.floor(period1Date.getTime() / 1000);
      const period2 = Math.floor(period2Date.getTime() / 1000);
      const params = { interval, period1, period2 };
      console.log("[History:Intraday] Params:", { symbol, ...params });
      result = await yf.chart(symbol, params);
    } else {
      // All other intervals (including 1d, 1wk, 1mo, 3mo, etc.) use range only
      const validRanges = ["1d", "5d", "1mo", "3mo", "6mo", "1y", "2y", "5y", "10y", "ytd", "max"];
      if (!validRanges.includes(range)) {
        console.warn(`[History] Invalid range '${range}' provided, defaulting to '1y'.`);
        range = "1y";
      }
      const params = { interval, range };
      console.log("[History:Daily/Long] Params:", { symbol, ...params });
      result = await yf.chart(symbol, params);
    }

    // --- Debug: log meta + first few candles ---
    console.log("[Yahoo Meta]", JSON.stringify(result.meta, null, 2));
    console.log("Result timestamps:", result.timestamp?.length || 0);
    console.log("First few timestamps:", result.timestamp?.slice(0, 5));

    if (!result || !result.timestamp || !result.indicators?.quote) {
      console.warn("[Yahoo Response Empty]");
      return res.json([]);
    }

    const quote = result.indicators.quote[0];
    const timestamps = result.timestamp;
    const data = [];

    for (let i = Math.max(0, timestamps.length - limit); i < timestamps.length; i++) {
      data.push({
        time: timestamps[i] * 1000,
        open: quote.open[i],
        high: quote.high[i],
        low: quote.low[i],
        close: quote.close[i],
        volume: quote.volume[i],
      });
    }

    res.json(data);
  } catch (err) {
    console.error("History fetch error:", err, { symbol, interval });
    res.status(500).json({
      error: "Failed to fetch history",
      details: err.message,
      options: { symbol, interval },
    });
  }
});
// ---------------- Start Server ----------------
const PORT = process.env.PORT || 5000;
app.listen(PORT, () => {
  console.log(`🔥 NSE Service running at http://localhost:${PORT}`);
});
