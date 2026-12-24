"""Recalculate every month with plain loops from the store returns and compare with the tool.

    python -m src.daily_index.check_months 2026-12-22
"""
import sys
import numpy as np,pandas as pd
from src.upstream import CODES
import src.daily_index.daily_index_inflation as N
from datetime import date,timedelta
if __name__=='__main__':
    asof=sys.argv[1]; ret,mat=N.build(asof,6); head,div=N.monthly(ret,mat)
    W=pd.read_csv(CODES/'product-to-ctagory/tuik_cpi_categories_comma.csv',dtype=str,encoding='utf-8-sig').set_index('code').weight.str.replace(',','.').astype(float)
    dd={(r.month,r.division):r for r in div.itertuples()}; worst=0; out=[]
    end=pd.Timestamp(head.data_until.max()).date()
    for h in head.itertuples():
        y,m=map(int,h.month.split('-')); a=date(y,m,1); b=date(y+m//12,m%12+1,1); p=date(y,m-1,1); p2p=m!=12
        num=den=anum=aden=0.0; daily={}
        for c,r in ret.items():
            row=dd[h.month,c]
            for basis,n in(('first',row.n_stores_first),('avg',row.n_stores_avg)):
                if not n: continue
                pub=h.month in N.PUBLISHED; lo=(a if basis=='first' else p); hi=min(b if basis=='first' else b-timedelta(1),end)
                # same store rule, written out again
                s0,s1=(date(2026,10,2),date(2026,12,1)) if pub else (lo+timedelta(1),hi)
                win=[x for x in (s0+timedelta(i) for i in range((s1-s0).days+1))]
                sub=r.reindex(pd.to_datetime(win)); st=[s for s in r if sub[s].notna().sum()/len(win)>=.5]
                if pub: ro=N._roster(c,r,'2026-12-17'); st=[s for s in st if s in ro]
                st=[s for s in st if s not in str(getattr(row,'broken_'+basis)).split(';')]
                assert len(st)==n,(h.month,c,basis,len(st),n)
                w=N.store_weights(c,st); L=0.0; lev={lo:1.0}; t=lo+timedelta(1); X=r[st]
                while t<=hi:
                    ts=pd.Timestamp(t); q=X.loc[ts] if ts in X.index else pd.Series(np.nan,index=st); k=q.notna()
                    if k.any():
                        x=float((q[k]*w[k]).sum()/w[k].sum()); L+=x
                        if basis=='first': daily.setdefault(t,[]).append((W[c],np.exp(x/100)-1))
                    lev[t]=np.exp(L/100); t+=timedelta(1)
                if basis=='first' and p2p: v=(np.exp(L/100)-1)*100; num+=W[c]*v; den+=W[c]; worst=max(worst,abs(v-row.mom_first))
                if basis=='avg':
                    v=(np.mean([z for k,z in lev.items() if k>=a])/np.mean([z for k,z in lev.items() if k<a])-1)*100; anum+=W[c]*v; aden+=W[c]; worst=max(worst,abs(v-row.mom_avg))
        ch=1.0
        for t in sorted(daily): ch*=1+sum(w*x for w,x in daily[t])/sum(w for w,_ in daily[t])
        out.append((h.month,h.mom_avg,anum/aden,h.mom_first,num/den if den else np.nan,h.mom_chained,(ch-1)*100,h.days_chained,h.coverage_avg,h.coverage_chained,h.quality_avg,h.quality_first))
    o=pd.DataFrame(out,columns='month avg avg_check first first_check chained chained_check days cov_avg cov_ch q_avg q_first'.split()); print(o.round(3).to_string(index=False))
    e=max((o.avg-o.avg_check).abs().max(),(o['first']-o.first_check).abs().max(),(o.chained-o.chained_check).abs().max())
    print('largest headline gap',e,'largest division gap',worst); assert e<1e-3 and worst<1e-6; print('ALL MONTHS OK',asof)
