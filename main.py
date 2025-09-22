from fastapi import FastAPI, Query
from fastapi.middleware.cors import CORSMiddleware
import yfinance as yf
import numpy as np
import torch
from transformers import AutoTokenizer, AutoModelForSequenceClassification
from newsapi import NewsApiClient
from typing import List

# -------------------------------
# Init FastAPI
# -------------------------------
app = FastAPI()

# Initialize NewsAPI (get your API key from newsapi.org)
NEWS_API_KEY = "d1c013c61bd9482da05580b6103d4e26"
newsapi = NewsApiClient(api_key=NEWS_API_KEY)

@app.get("/news/{symbol}")
def get_stock_news(symbol: str):
    try:
        articles = newsapi.get_everything(
            q=symbol,
            language="en",
            sort_by="publishedAt",
            page_size=5
        )

        news_list = []
        for art in articles["articles"]:
            title = art["title"]
            description = art.get("description", "")
            text_to_analyze = f"{title}. {description}" if description else title

            # Run sentiment
            sentiment = analyze_sentiment(text_to_analyze)

            news_list.append({
                "title": title,
                "url": art["url"],
                "source": art["source"]["name"],
                "published": art["publishedAt"],
                "description": description,
                "sentiment": sentiment["label"],
                "confidence": f"{sentiment['score']*100:.1f}%"
            })

        return {"symbol": symbol, "news": news_list}

    except Exception as e:
        return {"error": str(e)}

# NEW -------------------------------
# Batch News Endpoint
# -------------------------------
@app.post("/portfolio-news")
def get_portfolio_news(symbols: List[str]):
    """Fetch latest news for multiple stocks in one go."""
    try:
        results = {}
        for symbol in symbols:
            try:
                articles = newsapi.get_everything(
                    q=symbol,
                    language="en",
                    sort_by="publishedAt",
                    page_size=3
                )
                results[symbol] = [
                    {
                        "title": art["title"],
                        "url": art["url"],
                        "source": art["source"]["name"],
                        "published": art["publishedAt"],
                        "description": art.get("description", "")
                    }
                    for art in articles["articles"]
                ]
            except Exception as e:
                results[symbol] = {"error": str(e)}
        return {"news": results}
    except Exception as e:
        return {"error": str(e)}

# -------------------------------
# Allow frontend to talk to backend
# -------------------------------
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
    inputs = tokenizer(text, return_tensors="pt", truncation=True, padding=True).to(device)
    with torch.no_grad():
        outputs = finbert(**inputs)
        probs = torch.nn.functional.softmax(outputs.logits, dim=-1)[0]
    idx = torch.argmax(probs).item()
    return {"label": labels[idx], "score": float(probs[idx])}

# -------------------------------
# Stock Analysis Helper
# -------------------------------
def analyze_stock(ticker: str):
    t = ticker.upper().strip()
    if not (t.endswith(".NS") or t.endswith(".BO") or t.endswith(".BSE")):
        t = t + ".NS"

    stock = yf.Ticker(t)
    hist = stock.history(period="6mo", interval="1d")
    if hist.empty:
        return {"error": "No data found for ticker", "ticker": t}

    hist["SMA20"] = hist["Close"].rolling(20).mean()
    hist["SMA50"] = hist["Close"].rolling(50).mean()

    signal = "HOLD"
    if not np.isnan(hist["SMA20"].iloc[-1]) and not np.isnan(hist["SMA50"].iloc[-1]):
        if hist["SMA20"].iloc[-1] > hist["SMA50"].iloc[-1]:
            signal = "BUY"
        elif hist["SMA20"].iloc[-1] < hist["SMA50"].iloc[-1]:
            signal = "SELL"

    support = float(hist["Close"].min())
    resistance = float(hist["Close"].max())
    price = float(hist["Close"].iloc[-1])
    volume = int(hist["Volume"].iloc[-1])

    returns = hist["Close"].pct_change().dropna()
    volatility = np.std(returns) * np.sqrt(252)
    risk_score = "Low" if volatility < 0.2 else "Medium" if volatility < 0.35 else "High"

    stop_loss = round(price * 0.95, 2)
    target = round(price * 1.08, 2)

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
    try:
        if ":" in symbol:
            exchange, ticker = symbol.split(":")
            if exchange in ["BINANCE", "COINBASE"]:
                yf_symbol = ticker.replace("USDT", "-USD").replace("USD", "-USD")
            else:
                yf_symbol = ticker
        else:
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
    return analyze_stock(ticker)

@app.get("/universal-stock/{symbol}")
def universal_stock_endpoint(symbol: str):
    return analyze_universal(symbol)

@app.get("/sentiment")
def sentiment_endpoint(text: str = Query(..., description="Text to analyze")):
    return analyze_sentiment(text)

@app.get("/chat")
def chat_endpoint(message: str = Query(..., description="Message or stock ticker")):
    msg = message.strip().upper()
    if msg.isalpha() or msg.endswith(".NS") or msg.endswith(".BO") or msg.endswith(".BSE"):
        return analyze_stock(msg)
    else:
        return analyze_sentiment(msg)

@app.get("/")
def root():
    return {"message": "🚀 Universal Stock Chatbot API running!"}
