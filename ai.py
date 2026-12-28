"""Commanders: legal orders with estimated benefit/cost, meta-analysis of the opponent, heuristic or LLM decision."""
import collections,json,os,re,urllib.request
from engine import TER
from ext import firms
CAT=dict(attack="ground",move="ground",fort="fort",mobilize="ground",pmc="ground",strike="air",sweep="air",sead="air",missile="missile",drone="drone",isr="drone",sea="naval",usv="naval",blockade="naval",cyber="cyber",info="cyber",diplo="diplo",peace="diplo",arms="diplo",nuke="nuke")
def vis(w,i):
    """provinces side i can observe: own land and troops plus one ring, two with a drone screen"""
    v={p for p in w.th if w.sd(p)==i}|{f["at"] for f in w.F if f["i"]==i}
    for _ in range(2 if w.S[i]["isr"] else 1):v|={q for p in list(v) for q,t,k in w.W.nb[p]}
    return v
def options(w,i):
    S,E=w.S[i],w.S[1-i];W=w.W;P=W.P;o=[];ep=E["pri"];ecap=W.cap.get(ep)
    def add(k,txt,ben,cost,**kw):o.append(dict(id=len(o),k=k,cat=CAT[k],txt=txt,ben=round(ben,1),cost=round(cost,1),**kw))
    V=vis(w,i);idle=collections.defaultdict(list);epw=collections.defaultdict(float);mw=collections.defaultdict(float)
    for f in w.F:
        if f["i"]==i:
            mw[f["at"]]+=w.pw(f,"d")
            if f["to"] is None and f["s"]>25 and f["k"]!="mil":idle[f["at"]].append(f)
        elif f["at"] in V:epw[f["at"]]+=w.pw(f,"d")*(1 if S["isr"] else w.r.uniform(.6,1.4))
    front=set();thr={}
    for p,fs in idle.items():
        if w.sd(p)!=i:continue
        for q,t,k in W.nb[p]:
            if q not in w.th or w.sd(q)!=1-i or (t=="s" and S["ships"]<4):continue
            front.add(p);n=min(len(fs),6);f2=sorted(fs,key=lambda f:-w.pw(f,"a"))[:n]
            A=sum(w.pw(f,"a") for f in f2)*(1+min(.5,.25*sum(1 for f in f2 if f["k"]=="art")));Q=P[q]
            D=epw.get(q,0)*(TER[Q["ter"]][0]+(.4 if Q["pop"]>1500 else 0))*(1+.15*w.fort.get(q,0))
            r=A/D if D>.05 else 9
            if len(fs)<2 and D>.3 and r<2.5:continue
            val=6+min(30,Q["pop"]/120)+(50 if q==ecap else 0)+(8 if Q["pt"] or Q["ab"] or Q["rl"] else 0)
            add("attack",f"Attack {Q['n']} from {P[p]['n']} with {n} formations (odds {r:.1f}:1)",val*min(1.5,r/1.1)*(1 if r>=.6 else .3),2+D*.4+w.fort.get(q,0)*3+w.mine.get(q,0)*2.5+(6 if t=="s" else 0)+(3 if q in w.wx else 0),a=p,b=q,n=n)
    ax=sorted([x for x in o if x["k"]=="attack"],key=lambda x:-x["ben"])[:2]
    for x in ax:
        p0=x["a"]
        for p,fs in idle.items():
            if p!=p0 and w.sd(p)==i and W.dist(p,p0)<700 and (p not in front or len(fs)>=3):add("move",f"Concentrate {min(len(fs),4)} formations {P[p]['n']} -> {P[p0]['n']} for the thrust on {P[x['b']]['n']}",x["ben"]*.55,1.5+W.dist(p,p0)/400,a=p,b=p0,n=min(len(fs),4))
    for p in front:thr[p]=sum(epw.get(q,0) for q,t,k in W.nb[p] if w.sd(q)==1-i)/(mw.get(p,0)+.5)
    h=max(front,key=thr.get) if front else None
    if front and firms(S["pri"]) and S["eco"]>30 and w.day-S.get("pmcday",-20)>=20:add("pmc",f"Hire a private military company for {P[h]['n']}",7+min(8,thr[h]*2),5,b=h)
    for p in front:
        if mw.get(p,0)>0 and w.fort.get(p,0)<4:add("fort",f"Fortify {P[p]['n']}: wire, mines, trenches",3+thr[p]*3,1.5,b=p)
    for p,fs in idle.items():
        if w.sd(p)==i and p not in front and len(fs)>=3 and front:
            f=min(front,key=lambda x:W.dist(p,x))
            if W.dist(p,f)<1500:add("move",f"Redeploy {min(len(fs)-1,4)} formations {P[p]['n']} -> {P[f]['n']}",4+thr[f]*3,1.5,a=p,b=f,n=min(len(fs)-1,4))
    if S["mob"]<3 and w.day>3:add("mobilize","Mobilise reserves",7+sum(epw.values())/(sum(mw.values())+1)*5,6+S["ex"]*.1)
    ab=[p for p in w.th if w.sd(p)==i and P[p]["ab"]];ad=w.adeff(1-i);rng=lambda b:any(W.dist(p,b)<1500 for p in ab)
    tg=[(v,p) for p,v in epw.items() if w.sd(p)==1-i and rng(p)];tg.sort(reverse=True);tg=tg[:3]
    eab=sorted([p for p in w.th if w.sd(p)==1-i and P[p]["ab"] and rng(p)],key=lambda p:-P[p]["pop"])[:2]
    hub=sorted([p for p in w.th if w.sd(p)==1-i and P[p]["rl"] and rng(p) and front and min(W.dist(p,x) for x in front)<500],key=lambda p:-P[p]["pop"])[:2]
    dep=sorted([p for p in epw if w.sd(p)==1-i and p not in [x[1] for x in tg] and rng(p)],key=lambda p:-epw[p])[:1]
    cap=[ecap] if ecap is not None and rng(ecap) else []
    T=[("troops",p,4+v*1.2,0) for v,p in tg]+[("airbase",p,6+E["jets"]*.02,0) for p in eab]+[("rail",p,5,0) for p in hub]+[("depot",p,6,0) for p in dep]+[("c2",p,5+S["taken"]*0+(8 if E["cap_hp"]<60 else 0),3) for p in cap]+[("energy",ecap,5,6)]*(1 if cap else 0)
    for t,p,b,x in T:
        if t=="energy":p=ecap
        if S["jets"]>=12:add("strike",f"Air strike: {t} at {P[p]['n']}",b,3.5+ad*6+x,b=p,t=t)
        if S["bm"]+S["cm"]>=20:add("missile",f"Missile salvo: {t} at {P[p]['n']}",b*1.1,4+ad*9+x+(1-(S["bm"]+S["cm"])/S["bm0"])*5,b=p,t=t,n=16)
    if S["jets"]>15 and E["jets"]>10:add("sweep","Air superiority sweep",9*E["jets"]/(S["jets"]+1)+2,6)
    if E["ad"]>5 and not E["ad_sup"] and S["jets"]>12:add("sead","SEAD: suppress enemy air defences",7+E["ad"]*.08,5)
    if S["dr"]>=100:
        for v,p in tg:add("drone",f"Loitering munitions + FPV swarms on {P[p]['n']}",4+v*(1-E["ew"]/22),2.5,b=p)
    if S["dr"]>40 and not S["isr"]:add("isr","Recon drone screen over the front",4,1.5)
    if S["ships"]>3 and E["ships"]>3:add("sea","Seek fleet action for sea control",6+E["ships"]*.1,5)
    if S["usv"]>=8 and E["ships"]:add("usv","Sea-drone raid on enemy fleet",4+E["ships"]*.05,3)
    if S["ships"]>=E["ships"]*.7 and S["seac"]>.45 and not E["blk"] and S["ships"]>3:add("blockade","Declare naval blockade",7,4)
    if S["cyber"]>=3:
        for t,b,n in(("rail",5,"railways"),("ad",3+(3 if S["jets"]>20 else 0),"air defence networks"),("c2",5,"command and control"),("grid",4,"power grid"),("fin",3,"financial system")):add("cyber",f"Cyber attack on {n}",b,3,t=t)
        add("info","Information operation against enemy morale",4,1.5)
    if w.opt.get("nuke") and S["nukes"]>0 and (S["ex"]>45 or S["taken"] or S["cap_hp"]<85 or S.get("net",0)<-.03):
        if tg:add("nuke","Tactical nuclear strike",70,20,b=tg[0][1],t="use")
        if S["ex"]>70 or S["taken"] or S.get("net",0)<-.12:add("nuke","Strategic nuclear launch",70,15,t="strategic")
    add("diplo","Appeal to UN Security Council",3+max(0,E["intl"]-S["intl"])*.2,1)
    if S["ex"]>50:add("peace","Offer ceasefire talks",(S["ex"]-35)*.9+(15 if w.un["stage"]>=4 else 0),7)
    if w.day-S["arms"]>8 and any(x not in w.mem for x in w.R[S["pri"]]["allies"]):add("arms","Request allied arms shipments",8,1)
    if w.R[S["pri"]]["nukes"]>0 and S["nukes"]>0 and (S["cap_hp"]<60 or S["taken"] or S["ex"]>70):
        add("nuke","Place nuclear forces on alert",6+S["ex"]*.05,10,t="alert")
        if tg and (S["ex"]>85 or S["taken"]):add("nuke","Tactical nuclear use (last resort)",45,60,b=tg[0][1],t="use")
    return o
def meta(w,i):
    h=[x for d in w.hist[1-i][-10:] for x in d if x[0] not in("move","fort","mobilize","isr","arms")]
    if not h:return dict(txt="No intelligence on opponent yet",boost={},focus=None)
    c=collections.Counter(CAT[k] for k,a,b,t in h);tot=sum(c.values());top,n=c.most_common(1)[0]
    fp=collections.Counter(b for k,a,b,t in h if k=="attack");foc=fp.most_common(1)[0][0] if fp else None;bo={}
    if c["air"]+c["missile"]>.35*tot:bo.update(air=1.25,fort=1.15)
    if c["ground"]>.5*tot:bo.update(fort=1.3,drone=1.2)
    if c["cyber"]>.2*tot:bo.update(cyber=1.2)
    if c["drone"]>.3*tot:bo.update(drone=1.15)
    return dict(txt=f"Opponent mix: {top} {100*n//tot}%"+(f"; main thrust on {w.W.P[foc]['n']}" if foc is not None else ""),boost=bo,focus=foc)
def heur(w,i,opts):
    pref=w.R[w.S[i]["pri"]]["pref"];m=meta(w,i);foc=m["focus"];near=({foc}|{q for q,t,k in w.W.nb[foc]}) if foc is not None else set();sc=[]
    for o in opts:
        x=o["ben"]/(o["cost"]+1)*pref.get(o["cat"],1)*m["boost"].get(o["cat"],1)*w.r.uniform(.8,1.2)*(1.25 if o["k"]=="attack" else 1)
        if o["k"] in("move","fort") and o.get("b") in near:x*=1.4
        sc.append((x,o["id"]))
    rec=collections.Counter((k,tt) for d in w.hist[i][-5:] for k,aa,bb,tt in d)
    pen=lambda o:1+.9*rec[(o["k"],o.get("t"))] if o["k"] in("cyber","info","diplo","isr","arms","sead","sweep","blockade","usv","sea","nuke") else 1
    sc=[(x/pen(opts[id]),id) for x,id in sc]
    pick=[];cnt=collections.Counter();used=set()
    for x,id in sorted(sc,reverse=True):
        o=opts[id];key=(o["k"],o.get("b"),o.get("t"))
        if x<.3 or len(pick)==6:break
        if cnt[o["cat"]]>=dict(ground=4,air=2,fort=2).get(o["cat"],1) or key in used or (o["k"] in("attack","move") and o["a"] in used):continue
        pick.append(o);cnt[o["cat"]]+=1;used.add(key)
        if o["k"] in("attack","move"):used.add(o["a"])
    return pick,m["txt"],"; ".join(f"{o['txt']} [B/C {o['ben']}/{o['cost']}]" for o in pick[:3])
def decide(w,i,opts,llm=False):
    p="AI"+str(i+1);prov=os.getenv(p+"_PROVIDER","heuristic");key=os.getenv(p+"_API_KEY");model=os.getenv(p+"_MODEL")
    if llm and prov!="heuristic" and key and model:
        S,E=w.S[i],w.S[1-i];m=meta(w,i);v=lambda x:{k:x[k] for k in("ex","intl","cap_hp","jets","ships","adm","dr","usv","eco","mob","taken")}|dict(missiles=int(x["bm"]+x["cm"]))
        top=sorted(opts,key=lambda o:-o["ben"]/(o["cost"]+1))[:50];R=w.R[S["pri"]]
        pr=(f"Fictional wargame. You command {R['name']} (coalition {S['m']}). Doctrine: {R['doctrine']}. Developments: {R['dev']}.\nDay {w.day}/{w.limit}. UN stage {w.un['stage']}, world exhaustion {w.wex:.0f}%.\n"
            f"You: {v(S)}\nEnemy: {v(E)}\nOpponent analysis: {m['txt']}\nLegal orders (id|category|text|benefit/cost):\n"+"\n".join(f"{o['id']}|{o['cat']}|{o['txt']}|{o['ben']}/{o['cost']}" for o in top)+
            '\nWeigh cost vs benefit, analyse the opponent\'s pattern, pick up to 6 orders. Reply ONLY JSON: {"meta":"opponent analysis","reasoning":"why","orders":[ids]}')
        try:
            if prov=="anthropic":url="https://api.anthropic.com/v1/messages";h={"x-api-key":key,"anthropic-version":"2023-06-01"};body={"model":model,"max_tokens":1500,"messages":[{"role":"user","content":pr}]}
            else:url=os.getenv(p+"_BASE_URL","https://api.openai.com/v1")+"/chat/completions";h={"Authorization":"Bearer "+key};body={"model":model,"messages":[{"role":"user","content":pr}]}
            res=json.load(urllib.request.urlopen(urllib.request.Request(url,json.dumps(body).encode(),{**h,"content-type":"application/json"}),timeout=120))
            tx="".join(c.get("text","") for c in res["content"]) if prov=="anthropic" else res["choices"][0]["message"]["content"];j=json.loads(re.search(r"\{.*\}",tx,re.S).group())
            return [opts[x] for x in j["orders"][:6] if 0<=x<len(opts)],j.get("meta",""),j.get("reasoning","")
        except Exception as e:print(p,"API error, falling back to heuristic:",e)
    return heur(w,i,opts)
