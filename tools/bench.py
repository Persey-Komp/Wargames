import json,time,collections,sys
sys.path.insert(0,".")
from engine import World,War
from ai import options,decide
W=World();R=json.load(open("data/countries.json"))
def run(a,b,seed,limit=150):
    w=War(W,R,a,b,seed,limit);res=None;ops=collections.Counter();t=time.time()
    while res is None:
        pl=[]
        for i in(0,1):
            o,m,y=decide(w,i,options(w,i));pl.append(o)
            for x in o:ops[x["cat"]]+=1
        res=w.step(pl);w.frame()
    return w,res,ops,time.time()-t
if __name__=="__main__":
    for a,b,s in[("GRC","TUR",1),("GRC","TUR",4),("USA","CHN",1),("RUS","UKR",1),("IND","PAK",1),("ISR","IRN",1),("CHN","TWN",1),("PRK","KOR",1),("ARM","AZE",1),("POL","RUS",1),("SAU","IRN",1),("JPN","CHN",1)]:
        try:
            w,r,ops,dt=run(a,b,s);ca=[sum(1 for f in w.F if f["i"]==i and f["k"]!="mil") for i in(0,1)];print(f"{a}v{b} s{s}: day {r['day']:3} win {r['winner']} | {r['reason'][:34]:34} lvl{r['level']} sev{r['severity']:3} | +{[x for S in w.S for x in S['m'][1:]]} UN{w.un['stage']} wex{w.wex:.0f} | ops {dict(ops)} | left {ca} | {dt:.1f}s")
        except Exception as e:
            import traceback;print(a,b,"ERR",repr(e));traceback.print_exc(limit=4)
