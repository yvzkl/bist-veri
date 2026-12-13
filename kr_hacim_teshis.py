#!/usr/bin/env python3
# GECICI teshis (13.12.2026): kripto gunluk hacmi icin Yahoo disi kaynaklarin (CoinGecko, CryptoCompare) Yahoo gunluk
# hacmiyle uyumu. Main'e yazmaz; sonuc yalnizca is gunlugune basilir.
import json, math, time, statistics, datetime, urllib.request
import yfinance as yf
KR = {"BTC-USD": ("bitcoin", "BTC"), "ETH-USD": ("ethereum", "ETH"), "BNB-USD": ("binancecoin", "BNB"),
      "XRP-USD": ("ripple", "XRP"), "SOL-USD": ("solana", "SOL"), "TRX-USD": ("tron", "TRX"),
      "HYPE32196-USD": ("hyperliquid", "HYPE"), "ZEC-USD": ("zcash", "ZEC"), "XMR-USD": ("monero", "XMR"),
      "DOGE-USD": ("dogecoin", "DOGE"), "LINK-USD": ("chainlink", "LINK"), "ADA-USD": ("cardano", "ADA"),
      "XLM-USD": ("stellar", "XLM"), "AVAX-USD": ("avalanche-2", "AVAX"), "SUI20947-USD": ("sui", "SUI")}
GUN = datetime.timedelta(days=1)
def al(url):
    for d in range(2):
        t0 = time.time()
        try:
            q = urllib.request.Request(url, headers={"User-Agent": "bist-veri/1.0", "Accept": "application/json"})
            with urllib.request.urlopen(q, timeout=15) as r:
                J = json.load(r); print("  ok %.1fs" % (time.time() - t0), url.split("?")[0][-45:]); return J
        except Exception as e:
            print("  hata %.1fs" % (time.time() - t0), url.split("?")[0][-45:], e); time.sleep(10)
    return None
def cg(i):
    J = al("https://api.coingecko.com/api/v3/coins/%s/market_chart?vs_currency=usd&days=120&interval=daily" % i)
    out = {}
    for ms, v in (J or {}).get("total_volumes", []):
        t = datetime.datetime.fromtimestamp(ms / 1000, datetime.timezone.utc)
        if t.hour == 0 and t.minute == 0 and v:
            out[t.date().isoformat()] = float(v)  # 00:00 UTC noktasi (anahtar = noktanin gunu)
    return out
def cc(s):
    J = al("https://min-api.cryptocompare.com/data/v2/histoday?fsym=%s&tsym=USD&limit=120" % s)
    out = {}
    for r in ((J or {}).get("Data") or {}).get("Data", []) or []:
        if r.get("volumeto"):
            out[datetime.datetime.fromtimestamp(r["time"], datetime.timezone.utc).date().isoformat()] = float(r["volumeto"])
    return out
def kaydir(S, L):
    return {(datetime.date.fromisoformat(d) - L * GUN).isoformat(): v for d, v in S.items()}
def olc(Y, S, son):
    """Y: yahoo gunluk hacim, S: kaynak (ayni gun anahtarli). Son 60 gunde log oran std; son 30 gunde dışarıda birak
    tahmin hatasi (onceki 30 gunun medyan oraniyla) ve H10a hacim kosulunun (>= 1,5 x onceki 20 gun Yahoo ort.) uyumu."""
    G = sorted(d for d in Y if d in S and Y[d] > 0 and S[d] > 0 and d <= son)[-60:]
    if len(G) < 40: return None
    lr = [math.log(Y[d] / S[d]) for d in G]
    hata, uy, n = [], 0, 0
    Ys = sorted(d for d in Y if Y[d] > 0)
    for j in range(30, len(G)):
        k = math.exp(statistics.median(lr[j - 30:j])); d = G[j]; tah = k * S[d]
        hata.append(abs(math.log(tah / Y[d])))
        i = Ys.index(d)
        if i >= 20:
            ort = sum(Y[x] for x in Ys[i - 20:i]) / 20
            a, b = Y[d] >= 1.5 * ort, tah >= 1.5 * ort; uy += (a == b); n += 1
    return dict(n=len(G), sd=statistics.pstdev(lr), mae=statistics.median(hata), p25=sum(1 for h in hata if h < math.log(1.25)) / len(hata), uyum=(uy / n if n else float("nan")))
def main():
    print("basladi", flush=True)
    D = yf.download(list(KR), period="1y", interval="1d", group_by="ticker", auto_adjust=True, progress=False, threads=True)
    son = (datetime.datetime.now(datetime.timezone.utc).date() - 2 * GUN).isoformat()
    print("son karsilastirma gunu", son)
    for s, (ci, cs) in KR.items():
        df = D[s]; Y = {ts.strftime("%Y-%m-%d"): float(v) for ts, v in zip(df.index, df["Volume"]) if v == v and v > 0}
        A = cg(ci); time.sleep(7); B = cc(cs); time.sleep(1)
        sat = [s.split("-")[0], "yahoo %d" % len(Y), "cg %d" % len(A), "cc %d" % len(B)]
        for ad, S in (("cg", A), ("cc", B)):
            for L in (-1, 0, 1):
                r = olc(Y, kaydir(S, L), son)
                if r: sat.append("%s L%+d sd %.2f mae %.2f <25%% %.0f%% h10uyum %.0f%%" % (ad, L, r["sd"], r["mae"], 100 * r["p25"], 100 * r["uyum"]))
        print(" | ".join(sat))
main()
