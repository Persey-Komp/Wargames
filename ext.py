"""Weather, partisans, PMCs and long-haul strategic lift."""
import json
PMC=json.load(open("data/pmcs.json"))
def firms(c):return[n for n,v in PMC.items() if c in v[0]]
def daily(w):rail(w);weather(w);partisans(w);contractors(w);lift(w)
def weather(w):
    W,r=w.W,w.r
    if not hasattr(w,"m0"):w.m0=r.randrange(12)
    month=(w.m0+w.day//30)%12;w.cells=[c for c in w.cells if c[2]>w.day]
    if r.random()<w.T["weather_rate"]:
        p=r.choice(sorted(w.th));P=W.P[p];y=abs(P["y"]);winter=(month in(11,0,1))==(P["y"]>0)
        t="sandstorm" if P["ter"]=="desert" else "blizzard" if y>42 and winter else "typhoon" if P["co"] and 8<y<35 and 5<=month<=9 else "monsoon" if y<25 else "heavy rain"
        w.cells.append((p,t,w.day+r.randint(2,6),r.choice((250,400,600))));w.say(0,f"WEATHER: {t} over {P['n']}",p,p,"wx")
    w.wx={q:t for p,t,d,km in w.cells for q in w.th if W.dist(q,p)<km}
    for c in w.cells:
        if c[1]=="typhoon":
            for S in w.S:S["ships"]-=int(S["ships"]*.004+r.random()*.3)
def partisans(w):
    r=w.r
    for p in sorted(w.th):
        own=w.sd(p);P=w.W.P[p]
        if own not in(0,1) or w.mem.get(P["c"],-1)!=1-own:w.part.pop(p,0);continue
        g=[f for f in w.F if f["at"]==p and f["i"]==own]
        v=w.part[p]=max(0,min(60,w.part.get(p,0)+(.5+min(2,P["pop"]/1000))*(1 if P["ter"] in("plain","desert") else 1.7)-len(g)*.7))
        if g and r.random()<v/150*w.T["partisan_strength"]:
            f=r.choice(g);f["s"]-=r.uniform(3,10);f["m"]-=4;S=w.S[own];S["cas"]+=.05;S["ex"]=min(100,S["ex"]+.15)
            if r.random()<.5:w.dmg[(p,"rail")]=min(1,w.dm(p,"rail")+.3)
            w.say(1-own,f"PARTISANS ambush occupiers in {P['n']}",p,p,"partisan")
        elif not g and v>15:w.ctl[p]=P["c"];del w.part[p];w.say(1-own,f"PARTISAN UPRISING retakes {P['n']}",p,p,"partisan")
def hire(w,i,p):
    S=w.S[i]
    if w.sd(p)!=i or not firms(S["pri"]):return
    n=w.r.choice(firms(S["pri"]));_,num,kind,cost=PMC[n];S["eco"]-=cost;S["pmcday"]=w.day
    for _ in range(num):
        w.nid+=1;w.F.append(dict(id=w.nid,c=S["pri"],i=i,k=kind,s=100.0,m=60,at=p,to=None,eta=0,path=[],src=p,mode="",arr=w.day,pmc=n))
    w.say(i,f"PMC CONTRACT: {n} deploys to {w.W.P[p]['n']}",p,p,"pmc")
def contractors(w):
    for i,S in enumerate(w.S):
        fs=[f for f in w.F if f.get("pmc") and f["i"]==i]
        if not fs:continue
        S["eco"]-=.03*len(fs)
        for f in fs:
            if(S["eco"]<40 or f["m"]<40) and w.r.random()<.15:f["s"]=0;w.say(i,"A contractor unit quits its contract",f["at"],f["at"],"pmc")
        if w.r.random()<.015:S["intl"]=min(100,S["intl"]+6);w.say(i,"Contractor conduct draws international criticism",k="pmc")
    w.F=[f for f in w.F if f["s"]>=8]
def lift(w):
    """ship/air-lift rear units to friendly ports or airbases near the enemy; great-circle, so it crosses the date line"""
    W,r=w.W,w.r
    for i,S in enumerate(w.S):
        E=w.S[1-i];goal=W.cap.get(E["pri"])
        if goal is None:continue
        hubs=sorted((p for p in w.th if w.sd(p)==i and(W.P[p]["pt"] or W.P[p]["ab"]) and W.dist(p,goal)<3000),key=lambda p:(W.dist(p,goal),p))[:4]
        if not hubs:continue
        far=[f for f in w.F if f["i"]==i and f["to"] is None and f["k"]!="mil" and W.dist(f["at"],goal)>W.dist(hubs[0],goal)+2000][:int(max(2,int(S["ships"]+10*S["car"])//40)*w.T["sealift_capacity"])]
        for f in far:
            q=r.choice(hubs);f.update(src=f["at"],to=q,eta=3+int(W.dist(f["at"],q)/650)+(3 if w.wx.get(q)=="typhoon" else 0),mode="lift",path=[],sea=False)
            if r.random()<min(.3,E["subs"]*.003+E["ships"]*.0005)*(1-S["seac"]*.6):f["s"]-=30;S["cas"]+=.3;w.say(1-i,"Troop convoy torpedoed mid-ocean",f["at"],q,"naval")
        if far:w.say(i,f"STRATEGIC LIFT: {len(far)} formations depart for the theatre",far[0]["at"],far[0]["to"],"lift")
def extra(w):
    return dict(wx=[[p,t,km] for p,t,d,km in w.cells],part={p:int(v) for p,v in w.part.items() if v>8},pmc=sorted({(f["i"],f["at"]) for f in w.F if f.get("pmc")}))
def network(w):
    """rail lines: each hub joins its 3 nearest hubs in the same country, over land"""
    W=w.W;out=set();hubs=[p for p in sorted(w.th) if W.P[p]["rl"]]
    for h in hubs:
        c=W.P[h]["c"]
        for q in sorted((q for q in hubs if q!=h and W.P[q]["c"]==c),key=lambda q:W.dist(h,q))[:3]:
            prev={h:None};todo=[h]
            for p in todo:
                if p==q:break
                for n,t,km in W.nb[p]:
                    if t!="s" and n not in prev and W.P[n]["c"]==c:prev[n]=p;todo.append(n)
            while prev.get(q) is not None:out.add(tuple(sorted((q,prev[q]))));q=prev[q]
    return out
def rail(w):
    """troop trains bring rear formations up over intact, friendly-held track"""
    W=w.W
    for i,S in enumerate(w.S):
        adj={}
        for a,b in sorted(w.rails):
            if w.sd(a)==i==w.sd(b) and w.dm(a,"rail")+w.dm(b,"rail")<.8:adj.setdefault(a,[]).append(b);adj.setdefault(b,[]).append(a)
        front=[p for p in w.th if w.sd(p)==i and any(w.sd(n)==1-i for n,t,k in W.nb[p])]
        if not front:continue
        memo={}
        def gap(p):
            if p not in memo:memo[p]=min(W.dist(p,q) for q in front)
            return memo[p]
        room=int((1+w.R[S["pri"]]["log"]//2)*w.T["rail_capacity"])
        for f in w.F:
            a=f["at"]
            if not room or f["i"]!=i or f["to"] is not None or f["k"]=="mil" or a not in adj or gap(a)<300:continue
            seen=[a]
            for p in seen:seen+=[n for n in adj[p] if n not in seen]
            q=min(seen,key=gap)
            if gap(q)+150<gap(a):
                f.update(src=a,to=q,eta=1+int(W.dist(a,q)/w.T["rail_speed"]),mode="rail",path=[],sea=False);room-=1
                w.say(i,f"TROOP TRAIN: {W.P[a]['n']} to {W.P[q]['n']}",a,q,"rail")
def strategic(w,i):
    if w.mad or w.S[i]["nukes"]<1:return
    for a in(i,1-i):
        S,E=w.S[a],w.S[1-a];n=min(int(S["nukes"]),20)
        if n<1:continue
        S["nukes"]-=n;w.mad+=1;E["cap_hp"]=max(0,E["cap_hp"]-8*n);E["eco"]=max(5,E["eco"]-4*n);E["ex"]=min(100,E["ex"]+3*n)
        for f in w.F:
            if f["i"]!=a:f["s"]*=max(.4,1-.02*n);f["m"]-=n
        c=w.W.cap.get(E["pri"]);w.say(a,"STRATEGIC NUCLEAR LAUNCH",c,c,"nuke")
