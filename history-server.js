const express = require("express");
const cors = require("cors");
const yf = require("yahoo-finance2").default;

const app = express();
app.use(cors());
app.use(express.json());

// ----------- HISTORY ENDPOINT (Flexible) -----------
app.get("/history", async (req, res) => {
  const symbol = req.query.symbol;
  const interval = req.query.interval || "1d"; // default daily
  const range = req.query.range || "1y";       // default 1 year
  const limit = parseInt(req.query.limit) || 100;

  if (!symbol) {
    return res.status(400).json({ error: "Missing symbol" });
  }

  const yfSymbol = symbol.endsWith(".NS") ? symbol : `${symbol}.NS`;

  try {
    console.log("[History] Fetching:", { yfSymbol, interval, range });
    const result = await yf.chart(yfSymbol, { interval, range });

    if (!result || !result.timestamp || !result.indicators?.quote) {
      return res.json([]);
    }

    const quote = result.indicators.quote[0];
    const timestamps = result.timestamp;
    const data = [];

    for (let i = Math.max(0, timestamps.length - limit); i < timestamps.length; i++) {
      data.push({
        time: timestamps[i] * 1000, // ms since epoch
        open: quote.open[i],
        high: quote.high[i],
        low: quote.low[i],
        close: quote.close[i],
        volume: quote.volume[i],
      });
    }

    res.json(data);
  } catch (err) {
    console.error("History fetch error:", err, { symbol, interval, range });
    res.status(500).json({
      error: "Failed to fetch history",
      details: err.message,
      options: { symbol, interval, range },
    });
  }
});

// ----------- START SERVER -----------
const PORT = process.env.PORT || 5000;
app.listen(PORT, () => {
  console.log(`✅ Server running on http://localhost:${PORT}`);
});
