"""WARGAME engine v2: province graph, supply, combined-arms combat, strike/drone/naval/cyber war, alliances, UN pressure, treaties."""
import json,math,random,heapq,collections,ext,copy
ATK=dict(arm=1.7,mech=1.25,inf=.8,art=.35,sof=.3,mil=.12);DEF=dict(arm=1.0,mech=1.1,inf=1.2,art=.35,sof=.4,mil=.9);SPD=dict(arm=95,mech=85,inf=45,art=55,sof=60,mil=35)
TER=dict(mountain=(1.7,.35),hills=(1.3,.7),forest=(1.2,.7),desert=(1.0,.85),plain=(1.0,1.0));BIG={"RUS","CHN","USA"};KINDS=("arm","mech","inf","art","sof","mil")
wt=lambda f:.15 if f.get("pmc") else .3 if f["k"]=="mil" else 1
PRI=dict(cyber=0,info=0,diplo=1,peace=1,arms=1,sead=2,sweep=2,sea=3,usv=3,blockade=3,missile=4,strike=5,drone=5,isr=5,fort=6,mobilize=6,pmc=6,move=7,attack=8,nuke=9)
def hav(ax,ay,bx,by):
    p=.017453292519943295;h=math.sin((by-ay)*p/2)**2+math.cos(ay*p)*math.cos(by*p)*math.sin((bx-ax)*p/2)**2
    return 12742*math.asin(min(1,math.sqrt(h)))
class World:
    def __init__(s,path="data/world.json"):
        d=json.load(open(path));s.P=d["P"];s.nb=collections.defaultdict(list);s.by=collections.defaultdict(list);uf=list(range(len(s.P)))
        def f(a):
            while uf[a]!=a:uf[a]=uf[uf[a]];a=uf[a]
            return a
        for p in s.P:p.pop("g",None);s.by[p["c"]].append(p["i"])
        for a,b,t in d["L"]:
            k=hav(s.P[a]["x"],s.P[a]["y"],s.P[b]["x"],s.P[b]["y"]);s.nb[a].append((b,t,k));s.nb[b].append((a,t,k))
            if t=="l":uf[f(a)]=f(b)
        s.comp=[f(i) for i in range(len(s.P))];s.cap={c:v["cap"] for c,v in d["C"].items()};[s.cap.setdefault(p["c"],p["i"]) for p in s.P if p["cap"]]
    def split(s,F,codes):
        """carve rebel factions out of a parent state for this war only"""
        codes=[c for c in codes if c in F]
        if not codes:return s
        W=copy.copy(s);W.P=[dict(p) for p in s.P];W.cap=dict(s.cap);W.by=collections.defaultdict(list)
        for c in codes:
            par,sg,lon=F[c];m=[p for p in W.P if p["c"]==par and sg*(p["x"]-lon)>0]
            for p in m:p["c"]=c;p["cap"]=0
            top=max(m,key=lambda p:p["pop"]);top["cap"]=1;W.cap[c]=top["i"]
        for p in W.P:W.by[p["c"]].append(p["i"])
        return W
    def dist(s,a,b):return hav(s.P[a]["x"],s.P[a]["y"],s.P[b]["x"],s.P[b]["y"])
class War:
    def __init__(s,W,R,a,b,seed=1,limit=150,extra=((),())):
        s.W,s.R,s.r,s.limit=W,R,random.Random(seed),limit;s.day=0;s.ev=[];s.F=[];s.nid=0;s.mem={};s.pend=[];s.res=[];s.hist=[[],[]];s.dmg={};s.fort={};s.mine={};s.un=dict(stage=0,log=[]);s.wex=0.0
        s.ctl={};s.wx={};s.cells=[];s.part={};s.unit=1500 if max(R[a]["active"],R[b]["active"])<250000 else 5200;s.last={};s.attacked=None;s.sup=[{},{}];s.S=[s.side(),s.side()];s.th=set();s.cap_hit=[0,0]
        for i,c in enumerate((a,b)):s.S[i]["pri"]=c;s.th|=set(W.by[c])
        for c in(a,b):
            for x,cm in R[c]["allies"].items():
                if cm>=.3:s.th|=set(W.by[x])
        h=s.bfs([p for c in(a,b) for p in W.by[c]],2);s.th|=set(h)
        for p in s.th:s.ctl[p]=W.P[p]["c"]
        s.mem={a:0,b:1};s.opt={};s.T=json.load(open("data/tuning.json"));s.mad=0;s.rails=ext.network(s)
        for i,c in enumerate((a,b)):s.S[i]["m"].append(c)
        for i,c in enumerate((a,b)):s.stock(c,i,1.0);s.place(c,i,1.0,False)
        for i in(0,1):
            for c in extra[i]:
                if c in R and c not in s.mem:s.join(c,i,min(1,R[(a,b)[i]]["allies"].get(c,.7)*.7))
        s.supply();s.air();s.say(0,f"WAR DECLARED: {R[a]['name']} vs {R[b]['name']}",k="war")
    def side(s):return dict(m=[],pri=None,jets=0,heli=0,ships=0,subs=0,car=0,bm=0.,cm=0.,dr=0.,usv=0,mines=0,ad=0,adm=0.,cyber=0,ew=0,nukes=0,ex=0.,intl=0.,sanc=0,cap_hp=100.,taken=0,eco=100.,mob=0,cas=0.,init=0,terr=0.,ad_sup=0,rail_sup=0,c2_sup=0,grid_sup=0,blk=0,offer=-99,prod=0.,isr=0,civ=0.,civ0=0.,seac=.5,prev=0.,airc=.5,arms=-99,capt=0,bm0=1,nalert=0,capsince=0,capc=0)
    def sd(s,p):return s.mem.get(s.ctl.get(p),-1)
    def say(s,i,t,a=None,b=None,k="info"):s.ev.append([k,i,a,b,t])
    def dm(s,p,k):return s.dmg.get((p,k),0)
    def bfs(s,src,lim=99):
        h={p:0 for p in src};q=collections.deque(src)
        while q:
            p=q.popleft()
            if h[p]>=lim:continue
            for x,t,k in s.W.nb[p]:
                if x not in h and (not s.th or x in s.th or lim<99):h[x]=h[p]+1;q.append(x)
        return h
    def stock(s,c,i,fr):
        d=s.R[c];S=s.S[i]
        for a,b in(("jets","jets"),("heli","helis"),("ships","ships"),("subs","subs"),("car","carriers"),("usv","usv"),("ad","ad"),("nukes","nukes")):S[a]+=d[b]*fr
        S["bm"]+=d["missiles"]*.6*fr;S["cm"]+=d["missiles"]*.4*fr;S["dr"]+=d["drones"]*fr;S["mines"]+=(d["tanks"]+d["arty"])//4*fr;S["adm"]+=d["ad"]*12*fr;S["prod"]+=math.sqrt(d["gdp"])*fr
        S["cyber"]=max(S["cyber"],d["cyber"]);S["ew"]=max(S["ew"],d["ew"]);S["bm0"]=max(1,S["bm"]+S["cm"])
    def place(s,c,i,fr,exped,n=None):
        d=s.R[c];W=s.W;n0=n;n=n or max(3,min(140,round(d["active"]*.55*fr/s.unit)))
        k=["arm"]*int(min(n*.35,d["tanks"]/110))+["art"]*int(min(n*.12,d["arty"]/140))+["mech"]*int(min(n*.3,d["ifv"]/150))+["sof"]*max(1,n//30);k+=["inf"]*max(0,n-len(k))
        cp=W.cap.get(c);cp=W.P[cp] if cp is not None else None;lim=5500 if c in BIG else 2500
        home=[p for p in W.by[c] if cp is None or hav(W.P[p]["x"],W.P[p]["y"],cp["x"],cp["y"])<lim]
        hop=s.bfs([p for p in s.th if s.sd(p)==1-i])
        if exped:home=[p for p in W.by[c] if W.P[p]["pt"]] or home
        w=[(W.P[p]["pop"]**.5+4)*(3*math.exp(-hop.get(p,9)/1.4)+.15) for p in home]
        for kk in k:
            p=s.r.choices(home,w)[0];s.nid+=1;s.F.append(dict(id=s.nid,c=c,i=i,k=kk,s=100.0,m=62+d["qual"]*3,at=p,to=None,eta=0,path=[],src=p,mode="",arr=0))
        s.S[i]["init"]+=len(k)
        if not exped and n0 is None:
            mm=int(min(len(home),d["reserve"]/10000))
            for p in sorted(home,key=lambda p:-W.P[p]["pop"])[:mm]:s.nid+=1;s.F.append(dict(id=s.nid,c=c,i=i,k="mil",s=70.0,m=55+d["qual"]*3,at=p,to=None,eta=0,path=[],src=p,mode="",arr=0))
            s.S[i]["init"]+=.3*mm
    def join(s,c,i,fr):
        pri=s.S[i]["pri"];ex=not({s.W.comp[p] for p in s.W.by[c]}&{s.W.comp[p] for p in s.W.by[pri]}) or s.W.dist(s.W.cap[c],s.W.cap[pri])>1800
        s.mem[c]=i;s.S[i]["m"].append(c);s.stock(c,i,fr);s.place(c,i,fr,ex);s.th|=set(s.W.by[c])
        for p in s.W.by[c]:s.ctl.setdefault(p,c)
        s.say(i,f"{s.R[c]['name']} ENTERS THE WAR beside {s.R[pri]['name']} ({'expeditionary force' if ex else 'on its own front'})",k="join")
    # ---------- supply, air, damage
    def supply(s):
        W=s.W
        for i in(0,1):
            S=s.S[i];lq=.6+max(s.R[c]["log"] for c in S["m"])/12;h=[];D={}
            for p in s.th:
                if s.sd(p)==i:
                    P=W.P[p]
                    if P["cap"] or (P["pt"] and not S["blk"]) or (P["rl"] and P["pop"]>=400):D[p]=s.dm(p,"depot")*300;heapq.heappush(h,(D[p],p))
            while h:
                d,p=heapq.heappop(h)
                if d>D.get(p,1e9):continue
                for q,t,k in W.nb[p]:
                    if q not in s.th or s.sd(q)!=i:continue
                    c=d+k/(3 if W.P[p]["rl"] and W.P[q]["rl"] else 1)*(1+s.dm(q,"depot")+s.dm(q,"rail"))+(300 if t=="s" else 0)
                    if c<D.get(q,1e9):D[q]=c;heapq.heappush(h,(c,q))
            m=(1-.2*(S["rail_sup"]>0))*(1-.15*(S["sanc"]>0));s.sup[i]={p:max(0,1-d/(900*lq))*m for p,d in D.items()}
    def fsup(s,f):
        v=s.sup[f["i"]].get(f["at"])
        if v is None:v=max([s.sup[f["i"]].get(q,0) for q,t,k in s.W.nb[f["at"]]]+[0])-.12
        return max(.12,min(1,v+.12))
    def air(s):
        for i in(0,1):
            S,E=s.S[i],s.S[1-i];a=S["jets"]*s.R[S["pri"]]["qual"]*s.sortie(i);b=E["jets"]*s.R[E["pri"]]["qual"]*s.sortie(1-i);S["airc"]=a/(a+b+1)
    def sortie(s,i):
        ab=[s.dm(p,"airbase") for p in s.th if s.sd(p)==i and s.W.P[p]["ab"]];return max(.35,1-.6*(sum(ab)/len(ab) if ab else 0))
    def adeff(s,i):
        S=s.S[i];return (1-math.exp(-S["ad"]/70) if S["adm"]>5 else .05)*(.5 if S["ad_sup"]>0 else 1)
    def pw(s,f,m):
        return (ATK if m=="a" else DEF)[f["k"]]*f["s"]/100*s.R[f["c"]]["qual"]/6*(.5+f["m"]/160)*s.fsup(f)**.8
    def airmod(s,i):return .9+.25*s.S[i]["airc"]+.06*(s.S[i]["isr"]>0)
    # ---------- movement
    def edays(s,i,k,c,p,q,t,km):
        if t=="s":return 1+math.ceil(km/450)+(2 if s.sd(q)!=i else 0)
        P,Q=s.W.P[p],s.W.P[q];own=s.sd(q)==i;rail=own and tuple(sorted((p,q))) in s.rails and s.dm(p,"rail")+s.dm(q,"rail")<.8
        sp=s.T["rail_speed"] if rail else SPD[k]*(.8+s.R[c]["log"]/25)*TER[Q["ter"]][1]
        if not own:sp*=.4/(1+.25*s.mine.get(q,0))
        return max(1,math.ceil(km/(sp*(.6 if q in s.wx else 1))))
    def route(s,i,k,c,a,b):
        D={a:0};pr={};h=[(0,a)]
        while h:
            d,p=heapq.heappop(h)
            if p==b:break
            if d>D[p]:continue
            for q,t,km in s.W.nb[p]:
                if q not in s.th or s.sd(q)!=i:continue
                x=d+s.edays(i,k,c,p,q,t,km)
                if x<D.get(q,1e9):D[q]=x;pr[q]=p;heapq.heappush(h,(x,q))
        if b not in pr:return None
        r=[b]
        while pr[r[-1]]!=a:r.append(pr[r[-1]])
        return r[::-1]
    def go(s,f,q,mode):
        t=[x for x in s.W.nb[f["at"]] if x[0]==q][0];f["to"]=q;f["src"]=f["at"];f["mode"]=mode;f["eta"]=s.edays(f["i"],f["k"],f["c"],f["at"],q,t[1],t[2]);f["sea"]=t[1]=="s"
    def send(s,i,a,b,n,mode):
        fs=sorted([f for f in s.F if f["i"]==i and f["at"]==a and f["to"] is None and f["s"]>25 and f["k"]!="mil"],key=lambda f:-f["s"]*(1.4 if f["k"] in("arm","mech") and mode=="attack" else 1))[:n]
        if not fs:return
        if mode=="attack":
            if not any(x[0]==b for x in s.W.nb[a]):return
            if any(x[0]==b and x[1]=="s" for x in s.W.nb[a]):
                S=s.S[i];fr=int(S["ships"]*.25+S["car"]*2)+1-sum(1 for f in s.F if f["i"]==i and f["to"] is not None and f.get("sea"))
                if S["ships"]<4 or fr<=0:return
                fs=fs[:fr]
            for f in fs:s.go(f,b,"attack")
            s.say(i,f"{len(fs)} formations from {s.W.P[a]['n']} attack {s.W.P[b]['n']}",a,b,"attack")
        else:
            for f in fs:
                r=s.route(i,f["k"],f["c"],a,b)
                if r:f["path"]=r[1:];s.go(f,r[0],"move")
    # ---------- strike effects
    def hit(s,i,b,tgt,x,note):
        S,E=s.S[i],s.S[1-i];P=s.W.P[b];x*=.4 if b in s.wx else 1
        if s.attacked is None and s.sd(b)==1-i:s.attacked=1-i;s.say(i,f"FIRST STRIKE by {s.R[S['pri']]['name']}: international alarm",b,b,"intl")
        if tgt=="troops":
            fs=[f for f in s.F if f["at"]==b and f["i"]==1-i]
            for f in fs:l=min(f["s"],x*1.2/len(fs));f["s"]-=l;f["m"]=max(5,f["m"]-x*.5/len(fs)*4);E["cas"]+=l/100*wt(f)
        elif tgt=="c2":
            if P["cap"] and P["c"]==E["pri"]:E["cap_hp"]-=x*.1
            E["c2_sup"]=max(E["c2_sup"],1)
        elif tgt=="energy":E["eco"]-=x*.15;E["grid_sup"]=2;S["civ"]+=0;E["civ"]+=x*.01;S["intl"]+=x*.12;s.dmg[(b,"energy")]=min(1,s.dm(b,"energy")+x*.05)
        elif tgt=="city":E["civ"]+=x*.12;S["intl"]+=x*.35;E["ex"]+=x*.04;E["cap_hp"]-=x*.08 if P["cap"] and P["c"]==E["pri"] else 0
        else:s.dmg[(b,tgt)]=min(1,s.dm(b,tgt)+x*.07)
    def do(s,i,o):
        S,E=s.S[i],s.S[1-i];k=o["k"];a=o.get("a");b=o.get("b");r=s.r;q=s.R[S["pri"]]["qual"];t=o.get("t");P=s.W.P
        if S["c2_sup"]>0 and r.random()<.2 and k not in("diplo","peace","arms"):return s.say(i,"ORDER LOST (C2 disrupted): "+o["txt"],k="fail")
        if k in("attack","move"):return s.send(i,a,b,o["n"],k)
        if k=="fort":
            if any(f["at"]==b and f["i"]==i for f in s.F) and S["mines"]>=40:S["mines"]-=40;s.fort[b]=min(4,s.fort.get(b,0)+(1 if r.random()<.6 else 0));s.mine[b]=min(3,s.mine.get(b,0)+(1 if r.random()<.5 else 0));s.say(i,o["txt"],b,None,"fort")
        elif k=="pmc":ext.hire(s,i,b)
        elif k=="mobilize":
            if S["mob"]<3:
                S["mob"]+=1;S["ex"]+=2.5;S["eco"]-=4;s.res.append((s.day+6,i));s.say(i,f"MOBILISATION level {S['mob']}: reserves called up",k="mob")
        elif k=="strike":
            n=min(60,int(S["jets"]*.1*s.sortie(i)))
            if n<2:return
            ad=s.adeff(1-i);lo=sum(r.random()<.012+ad*.045 for _ in range(n));S["jets"]-=lo;E["adm"]=max(0,E["adm"]-n*ad*.5)
            s.hit(i,b,t,(n-lo)*(1-ad*.55)*.55*(.85+q*.03),o["txt"]);s.say(i,f"{o['txt']}: {n} sorties, {lo} aircraft lost",s.near(i,b),b,"air")
        elif k=="missile":
            ty="bm" if S["bm"]>=S["cm"] else "cm";n=int(min(S[ty],o.get("n",16)))
            if n<4:return
            ad=s.adeff(1-i)*(.6 if ty=="bm" else .9);ic=min(n*ad*.9,E["adm"]*.5);E["adm"]=max(0,E["adm"]-ic*2);S[ty]-=n
            s.hit(i,b,t,(n-ic)*1.3,o["txt"]);s.say(i,f"{o['txt']}: {n} {'ballistic' if ty=='bm' else 'cruise'} missiles, {int(ic)} intercepted",s.near(i,b),b,"missile")
        elif k=="drone":
            n=max(0,min(S["dr"],150));S["dr"]-=n;ef=n*(1-E["ew"]/22)*.8;s.hit(i,b,"troops",ef*.012*8,o["txt"]);s.say(i,f"{o['txt']}: {int(n)} munitions, ~{int(ef)} effective",s.near(i,b),b,"drone")
        elif k=="isr":S["isr"]=3;S["dr"]=max(0,S["dr"]-20);s.say(i,"Recon drone screen up over the front",k="drone")
        elif k=="sead":E["ad_sup"]=3;lo=r.randint(0,3);S["jets"]-=lo;s.say(i,f"SEAD campaign suppresses air defences ({lo} aircraft lost)",k="air")
        elif k=="sweep":
            me=S["jets"]*q;en=E["jets"]*s.R[E["pri"]]["qual"];x=me/(me+en+1);a1=int(E["jets"]*.07*x*(.6+r.random()));a2=int(S["jets"]*.07*(1-x)*(.6+r.random()));E["jets"]-=a1;S["jets"]-=a2;s.say(i,f"Air superiority sweep: {a2} lost, {a1} enemy aircraft shot down",k="air")
        elif k=="sea":
            me=S["ships"]*q+S["subs"]*.7+S["usv"]*.05;en=E["ships"]*s.R[E["pri"]]["qual"]+E["subs"]*.7+E["usv"]*.05;x=me/(me+en+1);a1=int(E["ships"]*.12*x*(.6+r.random()));a2=int(S["ships"]*.12*(1-x)*(.6+r.random()));E["ships"]-=a1;S["ships"]-=a2;S["seac"]=min(1,max(0,S["seac"]+(x-.5)*.4));E["seac"]=1-S["seac"];s.say(i,f"Fleet action: {a2} ships lost, {a1} enemy ships sunk",k="naval")
        elif k=="usv":
            n=min(S["usv"],10);S["usv"]-=int(n*.6);kl=min(E["ships"],int(n*.08*(1-E["ew"]/25)+r.random()*.8));E["ships"]-=kl;s.say(i,f"Sea-drone raid: {kl} enemy ships hit",k="naval")
        elif k=="blockade":
            if S["ships"]>=E["ships"]*.7 and S["seac"]>.45:E["blk"]=4;E["eco"]-=2;E["ex"]+=.4;s.say(i,"BLOCKADE of enemy ports in force",k="naval")
            else:S["ships"]-=1;s.say(i,"Blockade attempt contested; ship lost",k="naval")
        elif k=="cyber":
            ok=r.random()<S["cyber"]/(S["cyber"]+E["cyber"]+1)*1.15
            if ok:
                if t=="rail":E["rail_sup"]=3
                elif t=="ad":E["ad_sup"]=2
                elif t=="c2":E["c2_sup"]=2
                elif t=="grid":E["grid_sup"]=3;E["eco"]-=3;E["ex"]+=1;E["civ"]+=.5
                else:E["eco"]-=5
            s.say(i,f"{o['txt']} {'SUCCEEDS' if ok else 'repelled'}",k="cyber")
        elif k=="info":
            ok=r.random()<.5;E["ex"]+=1.3 if ok else 0;S["intl"]-=1.5 if ok else 0;s.say(i,"Information operation "+("lands" if ok else "fails"),k="cyber")
        elif k=="diplo":
            S["intl"]=max(0,S["intl"]-3);E["intl"]+=1.0 if s.attacked==i else .15;s.say(i,f"{s.R[S['pri']]['name']} appeals to the UN Security Council",k="intl")
        elif k=="peace":S["offer"]=s.day;s.say(i,"Ceasefire offered",k="diplo")
        elif k=="arms":
            c=sum(v for x,v in s.R[S["pri"]]["allies"].items() if x not in s.mem);S["arms"]=s.day;S["bm"]+=c*8;S["cm"]+=c*8;S["dr"]+=c*120;S["adm"]+=c*40;S["mines"]+=c*30;s.say(i,"Allied arms shipment arrives (munitions, interceptors, drones)",k="arms")
        elif k=="nuke":
            if t=="strategic":ext.strategic(s,i)
            elif t=="alert":S["nalert"]=3;E["ex"]+=1.5;s.wex+=2;S["intl"]+=4;s.say(i,"NUCLEAR FORCES PLACED ON ALERT",k="nuke")
            else:
                S["nukes"]-=1;S["intl"]+=40;s.wex+=25;E["ex"]+=8;s.hit(i,b,"troops",30,"");s.hit(i,b,"city",12,"");s.say(i,f"TACTICAL NUCLEAR USE on {P[b]['n']}: the world recoils",s.near(i,b),b,"nuke")
    def near(s,i,b):
        c=[p for p in s.th if s.sd(p)==i and s.W.P[p]["ab"]];return min(c,key=lambda p:s.W.dist(p,b)) if c else b
    # ---------- the day
    def step(s,plans):
        s.day+=1;s.ev=[];S0,S1=s.S;s.cap_hit=[0,0]
        for i in(0,1):
            S=s.S[i];S["capt"]=0
            for k in("ad_sup","rail_sup","c2_sup","grid_sup","blk","isr","nalert"):S[k]=max(0,S[k]-1)
            f=S["eco"]/100*(1-.25*(S["sanc"]>0));S["dr"]+=S["prod"]*.35*f;S["bm"]+=S["prod"]*.05*f;S["cm"]+=S["prod"]*.04*f;S["adm"]+=S["prod"]*.12*f;S["mines"]+=S["prod"]*.2*f;S["eco"]=min(100,S["eco"]+.4)
        for k in list(s.dmg):s.dmg[k]=max(0,s.dmg[k]-.05)
        s.dmg={k:v for k,v in s.dmg.items() if v>0}
        for d,i in[x for x in s.res if x[0]==s.day]:
            c=s.S[i]["pri"];s.place(c,i,1,False,n=max(2,int(s.R[c]["reserve"]*.35/s.unit)//3));s.say(i,"Reserve formations reach the front",k="mob")
        s.res=[x for x in s.res if x[0]>s.day]
        for d,c,i in[x for x in s.pend if x[0]<=s.day]:
            if c not in s.mem:s.join(c,i,min(1,s.R[s.S[i]["pri"]]["allies"].get(c,.5)*.6))
        s.pend=[x for x in s.pend if x[0]>s.day];s.allies();s.supply();s.air()
        for i in(0,1):s.hist[i].append([(o["k"],o.get("a"),o.get("b"),o.get("t")) for o in plans[i]])
        for _,_,i,o in sorted((PRI.get(o["k"],5),s.r.random(),i,o) for i in(0,1) for o in plans[i][:6]):s.do(i,o)
        ext.daily(s);s.advance();s.battles();s.attrition();s.politics();return s.verdict()
    def allies(s):
        if s.attacked is None:return
        for i in(0,1):
            pri=s.S[i]["pri"];oth=s.R[s.S[1-i]["pri"]]
            for c,cm in s.R[pri]["allies"].items():
                if c in s.mem or any(x[1]==c for x in s.pend) or cm<.5:continue
                if s.R[c]["bloc"]=="NATO" and oth["bloc"]=="NATO" and cm<.8:continue
                if oth["allies"].get(c,0)>=.5 and cm<.8:continue
                if s.r.random()<cm*(.25 if i==s.attacked else .08):s.pend.append((s.day+2+int((1-cm)*10),c,i));s.say(i,f"{s.R[c]['name']} mobilises to support {s.R[pri]['name']}",k="join")
    def advance(s):
        W=s.W;r=s.r
        for f in s.F:
            if f["to"] is None:continue
            f["eta"]-=1
            if f["eta"]>0:continue
            q=f["to"];f["at"]=q;f["to"]=None;f["arr"]=s.day;f["seaatk"]=1 if f.get("sea") and s.sd(q)!=f["i"] else 0;E=s.S[1-f["i"]]
            if f.get("sea") and s.sd(q)!=f["i"]:
                pk=min(.5,E["ships"]*.01+E["subs"]*.012+E["usv"]*.004+(.05 if E["cm"]>20 else 0))*(1-s.S[f["i"]]["seac"]*.6)
                if r.random()<pk:l=min(f["s"],25+r.random()*20);f["s"]-=l;s.S[f["i"]]["cas"]+=l/100;s.say(1-f["i"],"Convoy interdicted at sea",f["src"],q,"naval")
            if f["path"]:
                n=f["path"].pop(0)
                if s.sd(n)==f["i"] and any(x[0]==n for x in W.nb[q]):s.go(f,n,"move")
    def battles(s):
        by=collections.defaultdict(lambda:[[],[]])
        for f in s.F:by[f["at"]][f["i"]].append(f)
        for p,(A0,A1) in by.items():
            ctl=s.sd(p);L=[A0,A1]
            if ctl in(0,1):
                d=ctl;a=1-d
                if L[a] and L[d]:s.fight(p,L[a],L[d],a,d)
                else:
                    A2=[f for f in L[a] if f["arr"]<s.day and f["k"]!="mil"]
                    if A2:s.capture(p,A2[0]["c"],a)
            elif ctl==-1 and (L[0] or L[1]):pass
    def fight(s,p,A,D,a,d):
        P=s.W.P[p];r=s.r;art=lambda L:1+min(.75,.25*sum(1 for f in L if f["k"]=="art" and f["s"]>30))
        tm=TER[P["ter"]][0]+(.4 if P["pop"]>1500 else 0);fo=1+.15*s.fort.get(p,0);mi=s.mine.get(p,0)
        ap=sum(s.pw(f,"a") for f in A)*art(A)*(.7 if any(f.get("seaatk") for f in A) else 1)*s.airmod(a)*(1-.08*(s.S[a]["c2_sup"]>0));dp=sum(s.pw(f,"d") for f in D)*art(D)*tm*fo*s.airmod(d)*(1-.08*(s.S[d]["c2_sup"]>0))
        x=ap/max(dp,.05)*(.7 if p in s.wx else 1);la=min(.09,max(.004,.03*x**-.5*(1+.12*mi)))*100;ld=min(.09,max(.004,.03*x**.5))*100
        for L,lo,si,mor in((A,la,a,3.0 if x<1 else .8),(D,ld,d,3.5 if x>1.3 else .8)):
            for f in L:
                l=min(f["s"],lo*(.6+.8*r.random())*(1.4 if f["k"]=="art" else 1)/ (1+0*len(L)));f["s"]-=l;f["m"]-=mor*(.5+r.random());s.S[si]["cas"]+=l/100*wt(f)
        for f in A:f["seaatk"]=0
        s.say(a,f"Battle of {P['n']}: odds {x:.1f}:1, attacker -{la:.1f}%, defender -{ld:.1f}%",p,p,"battle")
        for f in list(D):
            if f["s"]<20 or f["m"]<22:s.rout(f,d)
        for f in list(A):
            if f["s"]<20 or f["m"]<22:s.rout(f,a)
        s.F=[f for f in s.F if f["s"]>=8]
        if not [f for f in s.F if f["at"]==p and f["i"]==d]:
            A2=[f for f in s.F if f["at"]==p and f["i"]==a and f["k"]!="mil"]
            if A2:s.capture(p,A2[0]["c"],a)
    def rout(s,f,i):
        opts=[q for q,t,k in s.W.nb[f["at"]] if t=="l" and s.sd(q)==i and not any(g["at"]==q and g["i"]!=i for g in s.F)]
        if opts:f["at"]=max(opts,key=lambda q:s.sup[i].get(q,0));f["to"]=None;f["m"]=max(f["m"],30);f["s"]*=.85
        else:s.S[i]["cas"]+=f["s"]/100*wt(f);f["s"]=0;s.say(i,"Formation encircled and surrenders",f["at"],f["at"],"battle")
    def capture(s,p,c,a):
        P=s.W.P[p];old=s.ctl[p]
        if s.mem.get(old)==a:return
        s.ctl[p]=c;E=s.S[1-a];s.S[a]["capt"]+=1;s.say(a,f"{P['n']} ({P['city'] or 'province'}) CAPTURED by {s.R[c]['name']}",p,p,"capture")
        if s.attacked is None:s.attacked=1-a
        if P["cap"] and P["c"]==E["pri"]:E["capsince"]=s.day;s.say(a,f"CAPITAL {P['city']} FALLS to enemy forces (counts as occupied after 3 days)",p,p,"capital")
        s.fort[p]=max(0,s.fort.get(p,0)-1)
    def attrition(s):
        for f in s.F:
            if f["to"] is not None:continue
            v=s.fsup(f);S=s.S[f["i"]];busy=any(g["at"]==f["at"] and g["i"]!=f["i"] for g in s.F)
            if v<.4:l=.7*(.4-v)*2;f["s"]-=l;f["m"]-=.8*(.4-v)*3;S["cas"]+=l/100*wt(f)
            elif not busy and v>.6:f["s"]=min(100,f["s"]+.9);f["m"]=min(95,f["m"]+1.2)
        s.F=[f for f in s.F if f["s"]>=8]
    def politics(s):
        W=s.W;t=0
        for i,S in enumerate(s.S):
            E=s.S[1-i];dc=S["civ"]-S["civ0"];r=s.R[S["pri"]]["regime"];c=S["cas"]/max(1,S["init"]);d=max(0,c-S["prev"]);S["prev"]=c
            hm=[p for p in s.th if W.P[p]["c"] in S["m"]];tot=sum(W.P[p]["pop"]+300 for p in hm) or 1;lost=sum(W.P[p]["pop"]+300 for p in hm if s.sd(p)==1-i)/tot;dl=lost-S["terr"];S["terr"]=lost
            x=.16*(.6+.8*r)+d*(20+50*r)+dl*45+(S["civ"]-S["civ0"])*.04+(100-S["eco"])/100*.3+.25*(S["sanc"]>0)+S["mob"]*.04+.2*(S["blk"]>0)-.08*S["capt"]-(.2 if s.day<=8 and s.attacked==i else 0)+(.3 if s.un["stage"]>=2 and S["intl"]>=E["intl"] else 0)
            W8=lambda c,h:sum(s.W.P[p]["pop"]+50 for p in s.th if s.W.P[p]["c"]==c and s.sd(p)==h)/(sum(s.W.P[p]["pop"]+50 for p in s.th if s.W.P[p]["c"]==c) or 1)
            net=W8(E["pri"],i)-W8(S["pri"],1-i);up=net-S.get("net",0);S["net"]=net
            if net>0:x=(x*max(.25,1-8*net) if x>0 else x)-s.T["morale_recovery"]*(min(1.5,60*max(0,up))+min(.3,3*net))
            for f in s.F:
                if f["i"]==i:f["m"]=max(20,min(95,f["m"]+(.6 if net>.02 else -.4 if net<-.02 else 0)))
            S["civ0"]=S["civ"];S["ex"]=min(100,max(0,S["ex"]+max(-1.5,x*(s.T["exhaustion_rate"] if x>0 else 1))));S["cap_hp"]=min(100,S["cap_hp"]+1.2);S["ex"]=min(S["ex"],90) if net>.005 else S["ex"];S["eco"]=max(5,S["eco"])
            occ=sum(1 for p in s.th if s.sd(p)==i and W.P[p]["c"] in E["m"]);ag=s.attacked==1-i
            S["intl"]=min(100,max(0,S["intl"]*.985+.05*occ*(1 if ag else .4 if s.attacked==i else 0)+(.12 if ag else 0)-(.05 if s.attacked==i else 0)));E["intl"]=min(100,E["intl"]+dc*.3)
        for i,S in enumerate(s.S):
            cp=W.cap.get(S["pri"])
            if cp is not None and s.sd(cp)==1-i:
                if not S["capc"] and s.day-S["capsince"]>=3:S["capc"]=1;S["taken"]+=1;s.say(1-i,f"OCCUPATION OF {S['pri']} CAPITAL CONFIRMED (#{S['taken']})",cp,cp,"capital")
            else:S["capc"]=0
        t=max(S["intl"] for S in s.S);tg=0 if s.S[0]["intl"]>=s.S[1]["intl"] else 1;new=4 if t>=85 else 3 if t>=65 else 2 if t>=45 else 1 if t>=25 else 0
        if new>s.un["stage"]:
            s.un["stage"]=new;nm=s.R[s.S[tg]["pri"]]["name"]
            if new==1:m=f"UN SECURITY COUNCIL emergency session on {nm}"
            elif new==2:m=f"UN GENERAL ASSEMBLY resolution condemns {nm}"
            elif new==3:
                pri=s.S[tg]["pri"];vt=[c for c in("USA","RUS","CHN","GBR","FRA") if c==pri or s.R[pri]["allies"].get(c,0)>=.5 and c not in s.mem or s.mem.get(c)==tg]
                if vt:m=f"SC sanctions draft on {nm} VETOED by {vt[0]}";s.S[tg]["sanc"]=0
                else:m=f"SC imposes SANCTIONS on {nm}";s.S[tg]["sanc"]=1
            else:m="UN demands IMMEDIATE CEASEFIRE; both sides under maximum pressure"
            s.un["log"].append([s.day,m]);s.say(tg,m,k="intl")
        if s.un["stage"]>=4:
            for S in s.S:S["ex"]=min(100,S["ex"]+.15)
        n=sum(1 for e in s.ev if e[0] in("air","missile","drone","battle"));gd=sum(s.R[c]["gdp"] for S in s.S for c in S["m"])
        s.wex+=.3+gd/60000*.5+n*.01+(.2 if {"SAU","IRN"}&set(s.mem) else 0)+(.3 if {"TWN","CHN"}&set(s.mem)=={"TWN","CHN"} else 0)
    def unviable(s,i):
        al=sum(f["s"]*wt(f) for f in s.F if f["i"]==i)/100;en=sum(f["s"]*wt(f) for f in s.F if f["i"]==1-i)/100;return al<s.S[i]["init"]*.22 and en>al*1.5
    def verdict(s):
        if s.mad:return s.treaty(None,"strategic nuclear exchange: mutual devastation")
        for i,S in enumerate(s.S):
            w=None
            if S["ex"]>=100:w="war exhaustion reached 100%"
            elif S["cap_hp"]<=0:w="capital destroyed"
            elif S["taken"]>=2:w="capital occupied twice"
            elif s.unviable(i):w="continued hostilities unviable"
            if w:return s.treaty(1-i,w)
        if s.opt.get("wex",True) and s.wex>=100:return s.treaty(None,"international community imposes armistice (world exhaustion 100%)")
        if all(S["offer"]>=s.day-3 for S in s.S):return s.treaty(None,"negotiated ceasefire")
        if s.day>=s.limit:return s.treaty(None,"stalemate at turn limit")
    def treaty(s,w,why):
        W=s.W;dec=w is not None;w=w if dec else int(s.S[1]["ex"]<s.S[0]["ex"]);l=1-w;S,L=s.S[w],s.S[l]
        cede=[W.P[p]["n"] for p in sorted(s.th) if s.sd(p)==w and W.P[p]["c"] in L["m"]]
        al=sum(f["s"]*wt(f) for f in s.F if f["i"]==l)/100;sev=L["terr"]*90+(1-min(1,al/max(1,L["init"])))*30+(25 if L["taken"] else 0)+(15 if L["cap_hp"]<=0 else 0)+.15*L["ex"]+(5 if dec else 0)-.1*S["ex"];lv=0 if sev<20 else 1 if sev<42 else 2 if sev<68 else 3
        T=[["Ceasefire along the line of contact","Prisoner exchange","UN observer mission, talks within 30 days"],["Withdrawal to a demilitarised belt","Phased return of occupied provinces","Reparations fund for civilian damage"],["Cession of occupied provinces: "+(", ".join(cede[:8]) or "none"),"Force caps for 10 years","Reparations; sanctions relief for the victor"],["UNCONDITIONAL CAPITULATION","Occupation administration of: "+(", ".join(cede[:8]) or "capital region"),"Disarmament; transitional government"]][lv]
        return dict(winner=S["pri"] if dec else None,leader=S["pri"],loser=L["pri"],reason=why,severity=round(sev),level=lv,terms=T,cede=cede,day=s.day)
    # ---------- replay frame
    def frame(s):
        st=collections.defaultdict(lambda:[0,0,0,0,0,0,0.0,0.0,0])
        for f in s.F:
            if f["to"] is not None and f["mode"]=="lift":continue
            e=st[(f["c"],f["at"])];e[KINDS.index(f["k"])]+=1;e[6]+=f["s"];e[7]+=f["m"];e[8]+=1
        mv=collections.Counter((f["c"],f["at"],f["to"],f["mode"]) for f in s.F if f["to"] is not None)
        ch={p:c for p,c in s.ctl.items() if s.last.get(p)!=c};s.last=dict(s.ctl);sm=[]
        for S in s.S:
            al=[f for f in s.F if f["i"]==S["m"] and False]
            sm.append({k:round(S[k],1) for k in("ex","intl","cap_hp","eco","mob","taken","seac","airc")}|{k:int(S[k]) for k in("jets","ships","subs","usv","adm","nukes")}|dict(msl=int(S["bm"]+S["cm"]),dr=int(S["dr"]),mines=int(S["mines"]),m=S["m"],ad=int(S["ad"]),
              n=sum(1 for f in s.F if f["i"]==s.S.index(S) and f["k"]!="mil"),mil=sum(1 for f in s.F if f["i"]==s.S.index(S) and f["k"]=="mil"),str=round(sum(f["s"]*wt(f) for f in s.F if f["i"]==s.S.index(S))/100,1),init=S["init"],sanc=S["sanc"],blk=S["blk"],cas=round(S["cas"],1),civ=round(S["civ"],1),
              sup=round(100*sum(s.sup[s.S.index(S)].values())/max(1,len(s.sup[s.S.index(S)])))))
        fl=[]
        for i,S in enumerate(s.S):
            pt=[p for p in s.th if s.sd(p)==i and s.W.P[p]["pt"] and s.W.P[p]["c"] in S["m"]]
            if pt:
                e=s.W.cap.get(s.S[1-i]["pri"]);b=min(pt,key=lambda p:s.W.dist(p,e)-s.W.P[p]["pop"]*.02) if e is not None else pt[0];fl.append([i,b,int(S["ships"]),int(S["subs"]),int(S["usv"])])
        return dict(d=s.day,fl=fl,ctl=ch,st=[[c,p,*e[:6],round(e[6]/e[8]),round(e[7]/e[8])] for (c,p),e in st.items()],mv=[[*k,n] for k,n in mv.items()],ev=s.ev,S=sm,
          un=dict(stage=s.un["stage"],wex=round(s.wex,1),log=s.un["log"][-6:]),fort={p:v for p,v in s.fort.items() if v},mine={p:v for p,v in s.mine.items() if v},
          dmg={f"{p}:{k}":round(v,2) for (p,k),v in s.dmg.items() if v>.1},sup=[{p:int(v*100) for p,v in x.items()} for x in s.sup],**ext.extra(s))
