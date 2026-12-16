#!/usr/bin/env python3
# Piyasa günlük veri çekici v7 — Yatırım Ajanı için
# v7 (16.12.2026): gerilemeye karşı koruma. Her çekim iki dosyayı da Yahoo'nun o anki yanıtından baştan yazıyordu; 16.12
#     07:43 ve 08:02 UTC çekimlerinde Yahoo ABD hisselerinin ve SPY/QQQ/VIX'in 15.12 günlük çubuğunu vermedi (New York gece
#     saati), 15.12 22:55 UTC dosyasındaki doğru gün silindi ve "kesim;" satırı yine US=2026-12-15 dedi. Artık bir varlığın
#     önceki dosyada olan ve kesimden önce kapanmış bir günü, yeni çekimin son gününden SONRA geliyorsa ve Yahoo bu çekimde
#     vermediyse önceki dosyadan aynen korunur; korunan günler "korunan;" satırına, özet "uyari;" satırına yazılır.
#     Yalnızca yeni çekimin son gününden sonraki günler korunur (aradaki günlerde Yahoo'nun düzeltmesi esas kalır).
# v6 (13.12.2026): saatlik çubuklardan kurulan kapanmış kripto gününün hacmi artık 0 değil, CoinGecko'nun o günün 24 saatlik
#     toplam hacmidir (ertesi gün 00:00 UTC noktası), Yahoo ölçeğine çevrilerek: k = son 30 ortak günde Yahoo günlük hacmi /
#     CoinGecko hacmi oranının medyanı (en az 15 ortak gün). Teşhis (13.12.2026, 15 kripto, son 30 gün): ölçekli hacmin
#     Yahoo günlük hacminden medyan mutlak log farkı 0,02–0,18 (13 kriptoda ≤ 0,09), H10a'nın hacim koşulu (≥ 1,5 × önceki 20
#     gün ortalaması) günlerin %97–100'ünde aynı. CoinGecko'ya ulaşılamazsa ya da ortak gün azsa v5 gibi 0 yazılır. Hangi
#     günlerin hacminin CoinGecko'dan geldiği "hacim;" satırındadır. Yahoo'nun günlük çubuğu gelince sonraki çekimde yerini alır.
# v5 (07.12.2026): ABD'de 23/5 işlem başladı (Nasdaq, NYSE Arca, Cboe EDGX, MEMX ve 24X'te New York 21:00–04:00
#     gece seansı). Motor, ölçüm ve tahmin defteri yalnızca normal seansın (09:30–16:00) açılış ve kapanışını kullanır.
#     Koruma: son 3 kapanmış günde ABD günlük çubuğunun açılışı, normal seansın ilk saatlik çubuğunun (09:30) açılışıyla
#     karşılaştırılır; özeti "acilis;" satırına, fark yaygınsa (medyan %0,3'ü ya da gözlemlerin %30'unda %1'i aşarsa)
#     uyarı "uyari;" satırına yazılır (Yahoo'nun günlük çubuğu gece seansını içermeye başlarsa burada görünür). İş akışı ayrıca 'tetik' dalına gelen push ile de çalışır (sabah veri tazeleme).
#     Saatlik çubuklardan kurulan kripto gününün hacmi 0 yazılır (aşağıda; hacim karşılaştırılamaz; v6'da CoinGecko).
# Havuz: BIST 100 (1 Ekim–31 Aralık 2026 dönemi) + 30 ABD hissesi + 15 kripto.
# Kaynak: Yahoo Finance (yfinance), günlük OHLCV; motor.py'nin okuduğu veri.txt biçiminde yazar.
# v4: fiyatlar bölünme VE temettüye göre düzeltilmiştir (auto_adjust=True; geçmiş veriyle aynı politika), 1 yıllık;
#     ayrıca piyasa göstergeleri (BIST 100 endeksi, SPY, QQQ, VIX, USD/TRY, altın, BTC) 2 yıllık olarak
#     makro-gunluk.txt dosyasına her gün yazılır (aday sinyallerin canlı takibi için).
#
# Yalnızca KAPANMIŞ günlerin çubukları yazılır (yarım gün çubuğu dosyaya hiç girmez):
#   BIST  : İstanbul saatiyle 18:30'dan sonra o gün kapanmış sayılır
#   ABD   : New York saatiyle 16:30'dan sonra
#   Kripto: UTC günü bitmiş olmalı (bugünün UTC çubuğu yazılmaz); Yahoo'nun günlük çubuğu gecikirse kapanmış
#   gün saatlik çubuklardan kurulur (20.11.2026; BIST'te zaten böyleydi; XU100 ve BTC göstergeleri için de)
# BIST'te Yahoo'nun vermediği kapanmış gün, o günün saatlik çubuklarından kurulur ve "doldurulan;"
# satırında listelenir. Saatlik çubuklar kapanış seansını içermediği için bu kapanışlar kesin değildir;
# ajan sabah çalışırken son günü Google Finance ile karşılaştırıp düzeltir (gf_kontrol.py).
#
# Kullanım: python3 bist_cek.py /yol/bist-veri.txt   (pip install yfinance)
# '#' ile başlayan satır yalnızca blok başlığıdır (#BIST_KOD, #US_KOD, #KR_BTC-USD); motor her '#'
# satırını yeni varlık sayar, bu yüzden dosyaya başka yorum satırı yazılmaz.
# BIST 100 listesi her çeyrek değişir: bir sonraki dönem 1 Ocak 2027'de başlar, listeyi o zaman güncelle.
import sys
import json
import time
import datetime
import statistics
import urllib.request
from zoneinfo import ZoneInfo
import yfinance as yf

BIST = ("AEFES AGHOL AHGAZ AKBNK AKCNS AKFYE AKSA AKSEN ALARK ALBRK ALTNY ANHYT ANSGR ARCLK ASELS "
        "ASTOR AYGAZ BERA BIMAS BINHO BRSAN BRYAT BTCIM CANTE CCOLA CIMSA CVKMD CWENE DOAS DOHOL "
        "ECILC ECZYT EGEEN EGGUB EKGYO ENERY ENJSA ENKAI ENTRA EREGL EUREN FENER FROTO GARAN GLRMK "
        "GLYHO GRSEL GUBRF GWIND HALKB HEKTS ISCTR ISDMR ISMEN KARSN KATMR KCAER KCHOL KORDS KRDMD "
        "LMKDC MAVI MGROS MPARK OBAMS ODAS OTKAR OYAKC PAHOL PETKM PGSUS RGYAS RYSAS SAHOL SASA "
        "SISE SNGYO SOKM TABGD TAVHL TCELL TCKRC THYAO TKFEN TOASO TRALT TRENJ TRGYO TRMET TSKB "
        "TTKOM TTRAK TUKAS TUPRS TURSG ULKER VAKBN VESTL YKBNK ZOREN").split()
US = ("NVDA TSLA AMD PLTR COIN MSTR SMCI META AMZN MU HOOD SOFI AVGO NFLX ARM "
      "MRVL CRWD SHOP UBER RBLX AFRM RIVN MARA IONQ RKLB APP SNOW NET DKNG UPST").split()
# Kripto: motor anahtarı -> Yahoo sembol adayları (ilk veri veren kullanılır)
KR = [("BTC-USD", ["BTC-USD"]), ("ETH-USD", ["ETH-USD"]), ("BNB-USD", ["BNB-USD"]),
      ("XRP-USD", ["XRP-USD"]), ("SOL-USD", ["SOL-USD"]), ("TRX-USD", ["TRX-USD"]),
      ("HYPE-USD", ["HYPE32196-USD", "HYPE-USD"]), ("ZEC-USD", ["ZEC-USD"]),
      ("XMR-USD", ["XMR-USD"]), ("DOGE-USD", ["DOGE-USD"]), ("LINK-USD", ["LINK-USD"]),
      ("ADA-USD", ["ADA-USD"]), ("XLM-USD", ["XLM-USD"]), ("AVAX-USD", ["AVAX-USD"]),
      ("SUI-USD", ["SUI20947-USD", "SUI-USD"])]

# v6: CoinGecko kimlikleri (yalnızca saatlikten kurulan günün hacmi için)
CG = {"BTC-USD": "bitcoin", "ETH-USD": "ethereum", "BNB-USD": "binancecoin", "XRP-USD": "ripple", "SOL-USD": "solana",
      "TRX-USD": "tron", "HYPE-USD": "hyperliquid", "ZEC-USD": "zcash", "XMR-USD": "monero", "DOGE-USD": "dogecoin",
      "LINK-USD": "chainlink", "ADA-USD": "cardano", "XLM-USD": "stellar", "AVAX-USD": "avalanche-2", "SUI-USD": "sui"}
CG_ORTAK = 30      # ölçek için en fazla bu kadar son ortak gün
CG_ASGARI = 15     # bundan az ortak gün varsa ölçek kurulmaz, hacim 0 kalır
CG_BEKLE = 8       # çağrılar arası saniye: anahtarsız CoinGecko art arda ~5 çağrıdan sonra 429 verebiliyor (13.12.2026)
CG_SURE = 420      # bir çalışmada CoinGecko'ya en fazla bu kadar saniye; aşılırsa kalan günlerin hacmi 0 (v5 gibi)

IST = ZoneInfo("Europe/Istanbul")
NY = ZoneInfo("America/New_York")
GUN = datetime.timedelta(days=1)
ASGARI_ORAN = 0.7   # beklenen varlıkların %70'inden azı gelirse eski dosyaya dokunma


def sayi(x):
    return repr(round(float(x), 6))


def bos(x):
    return x is None or x != x  # None ya da NaN


def kesimler(simdi_utc):
    """Her piyasa için dosyaya yazılabilecek en yeni (kapanmış) gün."""
    i = simdi_utc.astimezone(IST)
    n = simdi_utc.astimezone(NY)
    return {
        "BIST": i.date() if i.time() >= datetime.time(18, 30) else i.date() - GUN,
        "US": n.date() if n.time() >= datetime.time(16, 30) else n.date() - GUN,
        "KR": simdi_utc.date() - GUN,
    }


def indir(semboller, **kw):
    """yfinance toplu indirme; 50'lik partiler, her parti 3 deneme. {sembol: DataFrame}"""
    out = {}
    for b in range(0, len(semboller), 50):
        parti = semboller[b:b + 50]
        df = None
        for deneme in range(3):
            try:
                df = yf.download(parti, group_by="ticker", auto_adjust=True, actions=False,
                                 threads=True, progress=False, **kw)
                break
            except Exception as e:  # ağ / hız sınırı
                print("indirme hatasi (deneme %d): %s" % (deneme + 1, e))
                time.sleep(20 * (deneme + 1))
        if df is None or df.empty:
            continue
        for s in parti:
            try:
                out[s] = df[s]
            except KeyError:
                pass
        time.sleep(2)
    return out


def gunluk(df):
    """Günlük çubuklar: {tarih: (o, h, l, c, v)}; kapanışı boş satırlar alınmaz."""
    out = {}
    if df is None:
        return out
    for ts, r in df.iterrows():
        o, h, l, c = r.get("Open"), r.get("High"), r.get("Low"), r.get("Close")
        if any(bos(x) for x in (o, h, l, c)) or c <= 0:
            continue
        v = r.get("Volume")
        out[ts.strftime("%Y-%m-%d")] = (o, h, l, c, 0 if bos(v) else int(v))
    return out


def saatlikten(df, utc_gun=False):
    """Saatlik çubuklardan gün gün çubuk kurar: {tarih: (o, h, l, c, v)}.
    utc_gun=True (kripto ve BTC): gün UTC'ye göre kurulur ve yalnızca tam günler (en az 20 saatlik çubuk ve
    23:00 UTC çubuğu var) alınır; yarım kalmış gün yazılmaz."""
    out = {}
    if df is None or df.empty:
        return out
    df = df[df["Close"] == df["Close"]]
    if utc_gun and getattr(df.index, "tz", None) is not None:
        df = df.tz_convert("UTC")
    for d, g in df.groupby(df.index.strftime("%Y-%m-%d")):
        if utc_gun and (len(g) < 20 or g.index[-1].hour != 23):
            continue
        out[d] = (g["Open"].iloc[0], g["High"].max(), g["Low"].min(),
                  g["Close"].iloc[-1], int(g["Volume"].fillna(0).sum()))
    return out


ACILIS_MEDYAN = 0.003  # 09:30 saatlik açılışla farkın medyanı bunu aşarsa uyarı (07.12 öncesi olağan fark ~0)
ACILIS_BUYUK = 0.01    # gözlemlerin %30'unda fark %1'i aşarsa da uyarı


def acilis_denetimi(GD, kesim, gun_sayisi=3):
    """23/5 koruması (07.12.2026): ABD günlük çubuğunun açılışı, normal seansın ilk saatlik çubuğunun (09:30 New York)
    açılışıyla aynı olmalı. Tek tek küçük farklar olağandır (resmi açılış fiyatı ile ilk işlem; 03–04.12.2026'da 90
    gözlemin 6'sında %0,5–1,1); günlük çubuk gece seansını içermeye başlarsa fark yaygınlaşır.
    Döner: (denetlenen varlık sayısı, [(kod, tarih, göreli fark), ...])."""
    try:
        SD = indir(US, period="5d", interval="1h", prepost=False)
    except Exception as e:  # denetim hiçbir zaman veri yazımını engellemez
        print("acilis denetimi yapilamadi:", e)
        return 0, []
    say, fark = 0, []
    for kod in US:
        df = SD.get(kod)
        G = gunluk(GD.get(kod))
        if df is None or df.empty or not G:
            continue
        df = df[df["Open"] == df["Open"]]
        if getattr(df.index, "tz", None) is not None:
            df = df.tz_convert(NY)
        ilk = {ts.strftime("%Y-%m-%d"): float(o) for ts, o in zip(df.index, df["Open"])
               if ts.hour == 9 and ts.minute == 30}
        gunler = sorted((d for d in G if d <= kesim and d in ilk), reverse=True)[:gun_sayisi]
        if not gunler:
            continue
        say += 1
        fark += [(kod, d, float(G[d][0]) / ilk[d] - 1) for d in gunler if ilk[d] > 0]
    return say, fark


def acilis_ozeti(say, fark):
    """Döner: (başlık satırı 'acilis;...', uyarı metni ya da None)."""
    if not say or not fark:
        return "acilis;denetlenemedi", "ABD acilis denetimi yapilamadi (saatlik veri yok)"
    a = sorted(abs(x) for _, _, x in fark)
    med = a[len(a) // 2]
    buyuk = sum(1 for x in a if x > ACILIS_BUYUK)
    satir = "acilis;%d varlik, %d gozlem, medyan fark %.2f%%, %%1 ustu %d" % (say, len(a), 100 * med, buyuk)
    if med <= ACILIS_MEDYAN and buyuk < 0.3 * len(a):
        return satir, None
    ornek = sorted(fark, key=lambda z: -abs(z[2]))[:8]
    return satir, ("ABD acilis farki yaygin (medyan %.2f%%, %d/%d gozlemde %%1 ustu): gunluk cubuk gece seansini "
                   "iceriyor olabilir, ABD olcumu dogrulanmali; ornek: %s"
                   % (100 * med, buyuk, len(a), ", ".join("%s %s %+.1f%%" % (k, d, 100 * x) for k, d, x in ornek)))


def cg_hacim(cg_id):
    """CoinGecko günlük toplam hacim (USD): {UTC gün D: D'nin 24 saatlik hacmi}. Günlük kipte noktalar 00:00 UTC'dedir ve
    o andaki 24 saatlik hacmi verir; D+1 00:00 noktası D gününün hacmidir (13.12.2026 teşhisi: Yahoo günlük hacmiyle
    log oran std'si bu hizalamada 0,04–0,17, aynı gün hizalamasında 0,35–0,48). Hata olursa boş sözlük."""
    url = "https://api.coingecko.com/api/v3/coins/%s/market_chart?vs_currency=usd&days=120&interval=daily" % cg_id
    for deneme in range(3):
        try:
            q = urllib.request.Request(url, headers={"User-Agent": "bist-veri/6", "Accept": "application/json"})
            with urllib.request.urlopen(q, timeout=20) as r:
                J = json.load(r)
            out = {}
            for ms, v in J.get("total_volumes", []):
                t = datetime.datetime.fromtimestamp(ms / 1000, datetime.timezone.utc)
                if t.hour == 0 and t.minute == 0 and v and v > 0:
                    out[(t.date() - GUN).isoformat()] = float(v)
            return out
        except Exception as e:  # ağ, hız sınırı, biçim: v5 davranışına (0) düşülür
            print("coingecko hatasi (%s, deneme %d): %s" % (cg_id, deneme + 1, e))
            time.sleep(20 * (deneme + 1))
    return {}


def cg_olcekli(G, gun, C):
    """G: Yahoo günlük çubukları (saatlikten doldurulanlar hariç), gun: doldurulacak gün, C: cg_hacim çıktısı.
    Döner: Yahoo ölçeğinde hacim (int) ya da None."""
    if gun not in C:
        return None
    ortak = sorted(d for d in G if d in C and d < gun and G[d][4] > 0)[-CG_ORTAK:]
    if len(ortak) < CG_ASGARI:
        return None
    k = statistics.median(G[d][4] / C[d] for d in ortak)
    return int(round(k * C[gun]))


def eski_bloklar(yol):
    """v7: önceki dosyanın blokları {anahtar: {gün: (o, h, l, c, v)}}; dosya yoksa ya da okunamazsa boş sözlük."""
    out, k = {}, None
    try:
        with open(yol) as f:
            for ln in f:
                ln = ln.rstrip("\n")
                if ln.startswith("#"):
                    k = ln[1:].strip()
                    out.setdefault(k, {})
                    continue
                x = ln.split(";")
                if k is None or len(x) < 6 or not x[0][:4].isdigit():
                    continue
                try:
                    out[k][x[0][:10]] = (float(x[1]), float(x[2]), float(x[3]), float(x[4]), int(float(x[5] or 0)))
                except ValueError:
                    pass
    except OSError:
        pass
    return out


def koru(anahtar, G, kesim, ESKI, korunan):
    """v7: Yahoo'nun bu çekimde vermediği, önceki dosyada olan kapanmış günleri korur; yalnızca yeni çekimin son
    gününden sonraki ve kesimden önceki günler. G yerinde güncellenir."""
    E = ESKI.get(anahtar)
    if not E or not G:
        return
    son = max((d for d in G if d <= kesim), default="")
    for d in sorted(E):
        if son < d <= kesim and d not in G:
            G[d] = E[d]
            korunan.append(anahtar + ":" + d)


def blok(anahtar, G, kesim):
    gunler = sorted((d for d in G if d <= kesim), reverse=True)  # en yeni gün üstte
    if not gunler:
        return None
    satirlar = ["#" + anahtar, "datetime;open;high;low;close;volume"]
    for d in gunler:
        o, h, l, c, v = G[d]
        satirlar.append(";".join([d, sayi(o), sayi(h), sayi(l), sayi(c), str(v)]))
    return "\n".join(satirlar)


def main():
    cikti = sys.argv[1] if len(sys.argv) > 1 else "bist-veri.txt"
    simdi = datetime.datetime.now(datetime.timezone.utc)
    K = {m: d.isoformat() for m, d in kesimler(simdi).items()}
    bloklar, hatalar, doldurulan, uyari, korunan = [], [], [], [], []
    ESKI = eski_bloklar(cikti)  # v7: önceki dosya (iş akışında main'deki son sürüm)

    # BIST: günlük + eksik kapanmış günler için saatlik
    yb = [k + ".IS" for k in BIST]
    GD = indir(yb, period="1y", interval="1d")
    SD = indir(yb, period="5d", interval="1h")
    for kod in BIST:
        G = gunluk(GD.get(kod + ".IS"))
        for d, bar in saatlikten(SD.get(kod + ".IS")).items():
            if d <= K["BIST"] and d not in G:
                G[d] = bar
                doldurulan.append(kod + ":" + d)
        koru("BIST_" + kod, G, K["BIST"], ESKI, korunan)
        b = blok("BIST_" + kod, G, K["BIST"]) if G else None
        (bloklar.append(b) if b else hatalar.append("BIST_" + kod))

    # ABD
    GD = indir(US, period="1y", interval="1d")
    for kod in US:
        G = gunluk(GD.get(kod))
        koru("US_" + kod, G, K["US"], ESKI, korunan)
        b = blok("US_" + kod, G, K["US"]) if G else None
        (bloklar.append(b) if b else hatalar.append("US_" + kod))
    acilis_satiri, acilis_uyari = acilis_ozeti(*acilis_denetimi(GD, K["US"]))
    if acilis_uyari:
        uyari.append(acilis_uyari)
    print(acilis_satiri, "| uyari:", acilis_uyari or "-")

    # Kripto (sembol adayları): günlük + Yahoo'nun günlük çubuğu gecikirse kapanmış UTC günü saatlikten
    adaylar = sorted({s for _, L in KR for s in L})
    GD = indir(adaylar, period="1y", interval="1d")
    SD = indir(adaylar, period="5d", interval="1h")
    cg_kullanilan, cg_bas = [], time.time()
    for anahtar, L in KR:
        b = None
        for s in L:
            G = gunluk(GD.get(s))
            if G:
                yahoo = dict(G)  # ölçek yalnızca Yahoo'nun kendi günlük çubuklarından kurulur
                C = None
                for d, bar in sorted(saatlikten(SD.get(s), utc_gun=True).items()):
                    if d <= K["KR"] and d not in G:
                        # v5 (07.12.2026): Yahoo kapanmış UTC gününün günlük çubuğunu ~7–8 saat sonra doldurur; saatlik
                        # çubuklardan toplanan hacim günlük hacimle karşılaştırılamaz (02–04.12.2026: BTC'de 1/16 ile 4/5
                        # arası). v6 (13.12.2026): hacim CoinGecko'dan Yahoo ölçeğine çevrilerek yazılır; olmazsa 0
                        # (hacim kullanan sinyaller o gün "değerlendirilemedi", saglik.py HACIM_GECERSIZ). Günlük çubuk
                        # gelince sonraki çekimde yerini alır.
                        v = 0
                        if anahtar in CG and (C is not None or time.time() - cg_bas < CG_SURE):
                            if C is None:
                                C = cg_hacim(CG[anahtar])
                                time.sleep(CG_BEKLE)
                            o = cg_olcekli(yahoo, d, C)
                            if o:
                                v = o
                                cg_kullanilan.append("KR_" + anahtar + ":" + d)
                        G[d] = tuple(bar[:4]) + (v,)
                        doldurulan.append("KR_" + anahtar + ":" + d)
                koru("KR_" + anahtar, G, K["KR"], ESKI, korunan)
                b = blok("KR_" + anahtar, G, K["KR"])
                if b:
                    break
        (bloklar.append(b) if b else hatalar.append("KR_" + anahtar))
    print("coingecko hacmi:", ",".join(cg_kullanilan) or "-")

    beklenen = len(BIST) + len(US) + len(KR)
    print("Kesim gunleri:", K, "| varlik: %d/%d" % (len(bloklar), beklenen),
          "| hata:", ",".join(hatalar) or "-", "| saatlikten doldurulan:", ",".join(doldurulan) or "-")
    if len(bloklar) < ASGARI_ORAN * beklenen:
        print("YETERSIZ VERI: dosya yazilmadi, eski dosya korunuyor")
        sys.exit(1)

    if korunan:
        print("ONCEKI DOSYADAN KORUNAN:", ",".join(korunan))
        uyari.append("Yahoo bu cekimde %d varlik-gunu vermedi; onceki dosyadan korundu (korunan; satiri)" % len(korunan))

    damga = simdi.strftime("%Y-%m-%d %H:%M UTC")
    # Bu üst satırlar motor tarafından yok sayılır (ilk '#' başlığından önce geliyor).
    ust = ["olusturma;" + damga, "yfinance;" + getattr(yf, "__version__", "?"), "hata;" + ",".join(hatalar),
           "doldurulan;" + ",".join(doldurulan),
           "kesim;" + ",".join("%s=%s" % (m, K[m]) for m in ("BIST", "US", "KR")),
           acilis_satiri, "uyari;" + " | ".join(uyari),
           "hacim;" + ",".join(x + "=coingecko" for x in cg_kullanilan),
           "korunan;" + ",".join(korunan)]
    with open(cikti, "w") as f:
        f.write("\n".join(ust + bloklar) + "\n")
    print("Yazildi:", cikti)
    makro(cikti, simdi, K)


# Piyasa göstergeleri: ad, Yahoo sembolü, kapanmış gün kesimi (hangi piyasanın saatine göre)
MAKRO = [("XU100", "XU100.IS", "BIST"), ("SPY", "SPY", "US"), ("QQQ", "QQQ", "US"), ("VIX", "^VIX", "US"),
         ("USDTRY", "USDTRY=X", "KR"), ("ALTIN", "GC=F", "US"), ("BTC", "BTC-USD", "KR")]


# Günlük çubuğu Yahoo'da gecikebilen göstergeler: kapanmış gün saatlik çubuklardan tamamlanır
SAATLIK_MAKRO = {"XU100.IS": False, "BTC-USD": True}  # sembol: gün UTC'ye göre mi


def makro(cikti, simdi, K):
    import os
    MD = indir([s for _, s, _ in MAKRO], period="2y", interval="1d")
    SH = indir(list(SAATLIK_MAKRO), period="5d", interval="1h")
    ms, hata, doldurulan, korunan = [], [], [], []
    yol = os.path.join(os.path.dirname(os.path.abspath(cikti)), "makro-gunluk.txt")
    ESKI = eski_bloklar(yol)  # v7: önceki göstergeler dosyası
    for ad, s, m in MAKRO:
        G = gunluk(MD.get(s))
        if s in SAATLIK_MAKRO and G:
            for d, bar in saatlikten(SH.get(s), utc_gun=SAATLIK_MAKRO[s]).items():
                if d <= K[m] and d not in G:
                    G[d] = bar
                    doldurulan.append(ad + ":" + d)
        koru("MAKRO_" + ad, G, K[m], ESKI, korunan)
        gun = sorted(d for d in G if d <= K[m])
        if not gun:
            hata.append(ad)
            continue
        ms += ["#MAKRO_" + ad, "datetime;open;high;low;close;volume"]
        ms += [";".join([d, sayi(G[d][0]), sayi(G[d][1]), sayi(G[d][2]), sayi(G[d][3]), str(G[d][4])]) for d in gun]
    if len(hata) > 3:
        print("MAKRO YETERSIZ, dosya yazilmadi:", ",".join(hata))
        return
    with open(yol, "w") as f:
        f.write("\n".join(["olusturma;" + simdi.strftime("%Y-%m-%d %H:%M UTC"), "hata;" + ",".join(hata),
                           "doldurulan;" + ",".join(doldurulan), "korunan;" + ",".join(korunan)] + ms) + "\n")
    print("Yazildi:", yol, "| makro hata:", ",".join(hata) or "-", "| saatlikten doldurulan:", ",".join(doldurulan) or "-",
          "| onceki dosyadan korunan:", ",".join(korunan) or "-")


if __name__ == "__main__":
    main()
