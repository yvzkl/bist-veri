# GECICI (13.12.2026): bist_cek v6'nin CoinGecko hacmini uretim ortaminda sinar; main'e yazmaz, birlestirmeden once silinir.
import datetime, math, bist_cek as b
simdi = datetime.datetime.now(datetime.timezone.utc); K = {m: d.isoformat() for m, d in b.kesimler(simdi).items()}
ad = sorted({s for _, L in b.KR for s in L}); GD = b.indir(ad, period="1y", interval="1d")
for anahtar, L in b.KR:
    for s in L:
        G = b.gunluk(GD.get(s))
        if not G: continue
        son = max(d for d in G if d <= K["KR"]); Y = {d: v for d, v in G.items() if d != son}
        C = b.cg_hacim(b.CG[anahtar]); b.time.sleep(b.CG_BEKLE); o = b.cg_olcekli(Y, son, C)
        g = G[son][4]
        print("DENEME %-9s %s yahoo %15d tahmin %15s log fark %s" % (anahtar, son, g, o, ("%+.3f" % math.log(o / g)) if o and g else "-"), flush=True)
        break
