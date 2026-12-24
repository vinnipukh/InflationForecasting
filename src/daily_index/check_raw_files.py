"""Check the store indices against the raw price files with separately written code.

    python -m src.daily_index.check_raw_files [divisions, default all] [workers, default 4]

Recalculates each store's price change between its first file of one month and of the next, and compares it
with the links.csv files of build_index.py (git-ignored: run that first). Only the lookup that gives products
without a code a subclass by name is shared with the tool.
"""
import re,sys
import numpy as np,pandas as pd
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
from src.upstream import UPSTREAM as R
import src.daily_index.daily_index_inflation as N
F=N.ROOT
W=pd.read_csv(R/'Inflations/Codes/product-to-ctagory/tuik_cpi_categories_comma.csv',dtype=str,encoding='utf-8-sig').set_index('code').weight.str.replace(',','.').astype(float)
def price(x):
    x=re.sub(r'[^\d.,]','',str(x))
    if ',' in x and '.' in x: x=x.replace('.','').replace(',','.') if x.rfind(',')>x.rfind('.') else x.replace(',','')
    elif ',' in x: x=x.replace(',','.')
    elif re.fullmatch(r'\d{1,3}(\.\d{3})+',x): x=x.replace('.','')
    try: return float(x)
    except ValueError: return np.nan
def key(s): return re.sub(r'\s+',' ',str(s).translate(str.maketrans('ıİğĞşŞçÇöÖüÜ','iIgGsScCoOuU')).lower()).strip()
def load(fs):
    o=[]
    for f in fs:
        try: d=pd.read_csv(f,dtype=str,on_bad_lines='skip',encoding='utf-8-sig')
        except Exception: continue
        d.columns=[c.strip().lower() for c in d.columns]
        if not {'product_name','price'}<=set(d): continue
        o.append(pd.DataFrame({'k':d.product_name.map(key),'p':d.price.map(price).astype(float),'c':d.get('sub_category_number',pd.Series('',index=d.index)).fillna('').astype(str).str.replace(r'\D','',regex=True)}))
    if not o: return None
    d=pd.concat(o)
    d=d[(d.p>0)&(d.k!='')&(d.k!='nan')]
    return d.groupby('k').agg(p=('p','median'),c=('c','first'))
def one(a):
    div,store,d0,f0,d1,f1=a; x,y=load(f0),load(f1)
    if x is None or y is None: return None
    if div=='03':
        def cells(z):
            q=z.c.where(z.c.str.startswith('03'),'0'+z.c); q=q[(q.str.len()>=7)&q.str.startswith('03')]
            g=np.log(z.p[q.index]).groupby(q).agg(['mean','size']); return g[g['size']>=5]
        A,B_=cells(x),cells(y); j=A.join(B_,lsuffix='0',rsuffix='1',how='inner'); l=j.mean1-j.mean0; j=j[l.abs()<=np.log(1.8)]; l=l[j.index]
        g=l.groupby(l.index.str[:4]).mean(); g=g[g.index.isin(W.index)]; n=int(j[['size0','size1']].min(axis=1).sum())
        return (div,store,d0,d1,n,1.0,np.log((W[g.index]*np.exp(g)).sum()/W[g.index].sum())) if n>=30 else None
    m=y.join(x.p.rename('q'),how='inner'); lr=np.log(m.p/m.q); m=m.assign(lr=lr)[lr.abs()<=np.log(1.8)]
    if len(m)<30: return None
    c=m.c.where(m.c.str.startswith(div),'0'+m.c).str[:5]; coded=(c.str.len()==5)&c.isin(W.index)&(c.str[:2]==div); 
    nm=N.classify(list(m.index[~coded]),div)      # the name lookup is the tool's; everything else is separate code
    full=c.where(coded,pd.Series(m.index.map(lambda k:nm.get(k)),index=m.index)).dropna()
    def agg(cc):
        g=m.loc[cc.index].groupby(cc).lr.agg(['mean','size']); g=g[g['size']>=3]; w=W.reindex(g.index)
        return np.log((w*np.exp(g['mean'])).sum()/w.sum()) if len(g) else np.nan
    v=agg(full) if len(full)/len(m)>=.4 else m.lr.mean()
    return div,store,d0,d1,len(m),round(coded.mean(),2),v
if __name__=='__main__':
    DIVS=sys.argv[1].split(',') if len(sys.argv)>1 else sorted(N.DIVISIONS); WORKERS=int(sys.argv[2]) if len(sys.argv)>2 else 4
    T=[]
    for div,fold in[(p.name[:2],p.name) for p in sorted((R/'InflationItems/Datas').iterdir()) if p.is_dir() and p.name[:2] in DIVS]:
        base=R/'InflationItems/Datas'/fold; days={}
        for f in base.rglob('*.csv'):
            m=re.search(r'2026-\d\d-\d\d',f.name); parts=f.relative_to(base).parts[:-1]
            if m and parts and not set(parts)&{'InflationData','output','reports','archive'}:
                s='/'.join(p for p in parts if p.lower() not in('productdata','archive','datas'))
                if s and m[0]<='2026-12-17': days.setdefault(s,{}).setdefault(m[0],[]).append(f)
        for s,v in days.items():
            first={}
            for d in sorted(v): first.setdefault(d[:7],d)
            ms=sorted(first)
            T+=[(div,s,first[a],sorted(v[first[a]]),first[b],sorted(v[first[b]])) for a,b in zip(ms[:-1],ms[1:])]
    with ProcessPoolExecutor(WORKERS) as ex: res=[r for r in ex.map(one,T,chunksize=4) if r and np.isfinite(r[6])]
    assert res
    q=pd.DataFrame(res,columns='div store d0 d1 n coded raw'.split()); out=[]
    for div,g in q.groupby('div'):
        lk=pd.read_csv(F/('reports/forecasting/links.csv' if div=='01' else f'reports/index/{div}/links.csv')); lk=lk[lk.kind=='anchor']
        out.append(g.merge(lk[['store','d0','d1','n_matched','pct_change']],on=['store','d0','d1']))
    o=pd.concat(out); o['raw_pct']=(np.exp(o.raw)-1)*100; o['gap']=(o.raw_pct-o['pct_change']).abs();
    print(o.groupby(['div',o.d0.str[:7]]).agg(links=('gap','size'),max_gap=('gap','max'),median_gap=('gap','median')).round(4).to_string())
    print(o[o.gap>.05].sort_values('gap',ascending=False).round(3).head(12).to_string())
    print('links compared',len(o),'| largest gap',round(o.gap.max(),4),'points')
