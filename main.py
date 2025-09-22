from fastapi import FastAPI, Query
from fastapi.middleware.cors import CORSMiddleware
import yfinance as yf
import numpy as np
import torch
from transformers import AutoTokenizer, AutoModelForSequenceClassification

# -------------------------------
# Init FastAPI
# -------------------------------
app = FastAPI()

# Allow frontend (React/Gradio) to talk to backend
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],   # ⚠️ In production, restrict this
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# -------------------------------
# Load FinBERT sentiment model
# -------------------------------
model_name = "yiyanghkust/finbert-tone"
device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
finbert = AutoModelForSequenceClassification.from_pretrained(model_name).to(device)
tokenizer = AutoTokenizer.from_pretrained(model_name)
labels = ["Negative", "Neutral", "Positive"]

def analyze_sentiment(text: str):
    """Run FinBERT sentiment analysis."""
    inputs = tokenizer(text, return_tensors="pt", truncation=True, padding=True).to(device)
    with torch.no_grad():
        outputs = finbert(**inputs)
        probs = torch.nn.functional.softmax(outputs.logits, dim=-1)[0]
    idx = torch.argmax(probs).item()
    return {"label": labels[idx], "score": float(probs[idx])}

# -------------------------------
# Stock Analysis Helper (NSE default)
# -------------------------------
def analyze_stock(ticker: str):
    """Fetch stock data, calculate signals, support/resistance, alerts."""
    t = ticker.upper().strip()
    if not (t.endswith(".NS") or t.endswith(".BO") or t.endswith(".BSE")):
        # Default fallback for Indian NSE
        t = t + ".NS"

    stock = yf.Ticker(t)
    hist = stock.history(period="6mo", interval="1d")
    if hist.empty:
        return {"error": "No data found for ticker", "ticker": t}

    # Moving averages
    hist["SMA20"] = hist["Close"].rolling(20).mean()
    hist["SMA50"] = hist["Close"].rolling(50).mean()

    # Trading signal
    signal = "HOLD"
    if not np.isnan(hist["SMA20"].iloc[-1]) and not np.isnan(hist["SMA50"].iloc[-1]):
        if hist["SMA20"].iloc[-1] > hist["SMA50"].iloc[-1]:
            signal = "BUY"
        elif hist["SMA20"].iloc[-1] < hist["SMA50"].iloc[-1]:
            signal = "SELL"

    # Key levels
    support = float(hist["Close"].min())
    resistance = float(hist["Close"].max())
    price = float(hist["Close"].iloc[-1])
    volume = int(hist["Volume"].iloc[-1])

    # Risk / volatility
    returns = hist["Close"].pct_change().dropna()
    volatility = np.std(returns) * np.sqrt(252)
    risk_score = "Low" if volatility < 0.2 else "Medium" if volatility < 0.35 else "High"

    # Stop-loss & target
    stop_loss = round(price * 0.95, 2)
    target = round(price * 1.08, 2)

    # Alert logic
    alert = None
    if price <= support * 1.02:
        alert = f"⚠️ ALERT: {t} is near/below support ({support:.2f})"
    elif price >= resistance * 0.98:
        alert = f"⚠️ ALERT: {t} is near/above resistance ({resistance:.2f})"

    return {
        "ticker": t,
        "price": price,
        "volume": volume,
        "signal": signal,
        "support": support,
        "resistance": resistance,
        "risk_score": risk_score,
        "stop_loss": stop_loss,
        "target": target,
        "advice": "💡 Diversify your portfolio across sectors for stability.",
        "alert": alert or f"✅ {t} trading normally",
    }

# -------------------------------
# Universal Stock Analysis Helper
# -------------------------------
def analyze_universal(symbol: str):
    """Handle global stocks, crypto, forex."""
    try:
        # Convert TradingView style to Yahoo Finance style
        if ":" in symbol:
            exchange, ticker = symbol.split(":")
            if exchange in ["BINANCE", "COINBASE"]:  # Crypto
                yf_symbol = ticker.replace("USDT", "-USD").replace("USD", "-USD")
            else:  # Stocks
                yf_symbol = ticker
        else:
            # Forex like EURUSD
            if len(symbol) == 6 and symbol.isalpha():
                yf_symbol = f"{symbol}=X"
            else:
                yf_symbol = symbol

        stock = yf.Ticker(yf_symbol)
        hist = stock.history(period="6mo", interval="1d")

        if hist.empty:
            return {"error": f"No data found for {yf_symbol}"}

        price = float(hist["Close"].iloc[-1])
        support = float(hist["Close"].min())
        resistance = float(hist["Close"].max())

        # Risk / volatility
        returns = hist["Close"].pct_change().dropna()
        volatility = np.std(returns) * np.sqrt(252)
        risk_score = "Low" if volatility < 0.2 else "Medium" if volatility < 0.35 else "High"

        signal = "Hold" if risk_score == "Medium" else "Buy" if risk_score == "Low" else "Sell"
        stop_loss = round(price * 0.95, 2)
        target = round(price * 1.08, 2)

        return {
            "ticker": yf_symbol,
            "price": price,
            "support": support,
            "resistance": resistance,
            "signal": signal,
            "risk_score": risk_score,
            "stop_loss": stop_loss,
            "target": target,
            "advice": f"Recommendation for {yf_symbol}: {signal}.",
        }

    except Exception as e:
        return {"error": str(e)}

# -------------------------------
# Endpoints
# -------------------------------
@app.get("/stock/{ticker}")
def stock_endpoint(ticker: str):
    """Get stock info + alerts (default Indian stocks)."""
    return analyze_stock(ticker)

@app.get("/universal-stock/{symbol}")
def universal_stock_endpoint(symbol: str):
    """Get stock/crypto/forex info globally."""
    return analyze_universal(symbol)

@app.get("/sentiment")
def sentiment_endpoint(text: str = Query(..., description="Text to analyze")):
    """Analyze sentiment of a text (FinBERT)."""
    return analyze_sentiment(text)

@app.get("/chat")
def chat_endpoint(message: str = Query(..., description="Message or stock ticker")):
    """Chatbot: decide between stock or sentiment analysis."""
    msg = message.strip().upper()
    if msg.isalpha() or msg.endswith(".NS") or msg.endswith(".BO") or msg.endswith(".BSE"):
        return analyze_stock(msg)
    else:
        return analyze_sentiment(msg)

@app.get("/")
def root():
    return {"message": "🚀 Universal Stock Chatbot API running!"}

device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
finbert = AutoModelForSequenceClassification.from_pretrained(model_name).to(device)