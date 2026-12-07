import datetime, json, urllib.request
import yfinance as yf
print("simdi UTC", datetime.datetime.now(datetime.timezone.utc))
S = ["BTC-USD", "ETH-USD", "SOL-USD"]
df = yf.download(S, period="5d", interval="1d", group_by="ticker", auto_adjust=True, actions=False, progress=False)
for s in S:
    print("download", s, [(i.strftime("%Y-%m-%d"), round(float(r["Close"]), 2), int(r["Volume"])) for i, r in df[s].dropna().tail(3).iterrows()])
for s in S:
    h = yf.Ticker(s).history(period="5d", interval="1d", auto_adjust=True)
    print("history", s, [(i.strftime("%Y-%m-%d"), round(float(r["Close"]), 2), int(r["Volume"])) for i, r in h.tail(3).iterrows()])
for s in S:
    u = "https://query2.finance.yahoo.com/v8/finance/chart/%s?range=5d&interval=1d" % s
    try:
        req = urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0"})
        d = json.load(urllib.request.urlopen(req, timeout=30))["chart"]["result"][0]
        ts = d["timestamp"]; q = d["indicators"]["quote"][0]
        print("chart", s, [(datetime.datetime.utcfromtimestamp(t).strftime("%Y-%m-%d %H:%M"), q["close"][i], q["volume"][i]) for i, t in enumerate(ts)][-3:])
    except Exception as e:
        print("chart hata", s, e)
