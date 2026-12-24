import sys, numpy as np, pandas as pd
sys.argv=['x']; from src.store_weighted import prototype_store_weighted as p
ti=p.ti
for label,(d0,d1) in p.WINDOWS.items():
    a=ti._load_all_stores(d0)[0]; b=ti._load_all_stores(d1)[0]
    k=["store","canonical_key","tuik_category","sector"]
    m=b.merge(a[k+["price"]].rename(columns={"price":"p0"}),on=k); m["r"]=m.price/m.p0
    m=m[(m.r-1).abs()<=0.8]
    for div in ["01","03","05","13"]:
        g=m[m.tuik_category==div]
        if g.empty: continue
        prod=g.groupby("canonical_key").r.mean()                      # paper: cross-store product mean
        carli_prod=(prod.mean()-1)*100
        jev_prod=(np.exp(np.log(prod).mean())-1)*100
        st=g.groupby("store").r
        carli_store=(st.mean().mean()-1)*100                            # store-level, equal
        jev_store=((st.apply(lambda x: np.exp(np.log(x).mean()))).mean()-1)*100
        share=g.store.value_counts(normalize=True).round(2).head(3).to_dict()
        print(f"{label} {div}: paper Carli/product {carli_prod:6.2f} | Jevons/product {jev_prod:6.2f} | Carli/store-equal {carli_store:6.2f} | Jevons/store-equal {jev_store:6.2f} | SKU share {share}")
