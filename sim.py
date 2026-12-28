#!/usr/bin/env python3
"""python sim.py --a GRC --b TUR [--turns 150] [--seed 1]      headless, writes public/replay.json
   python sim.py --serve                                      lobby + live viewer at http://127.0.0.1:8000"""
import argparse,json,os,shutil,threading,time,http.server,functools
from engine import World,War
import webcfg,urllib.parse
from ai import options,decide,vis
def env():
    if os.path.exists(".env"):
        for l in open(".env"):
            if "=" in l and l.strip()[0]!="#":k,v=l.strip().split("=",1);os.environ.setdefault(k,v.split("#")[0].strip().strip("\"'"))
def run(W,R,a,b,seed=1,limit=150,llm=(0,0),delay=0,stop=None,status=None,extra=((),()),opt=None):
    w=War(W.split(json.load(open("data/factions.json")),(a,b)),R,a,b,seed,limit,extra);w.opt=opt or {};rep=dict(rail=sorted(w.rails),a=a,b=b,seed=seed,limit=limit,th=sorted(w.th),frames=[w.frame()],result=None,llm=list(llm))
    def save():
        json.dump(rep,open("public/replay.tmp","w"),separators=(",",":"));os.replace("public/replay.tmp","public/replay.json")
    save()
    while rep["result"] is None and not(stop and stop.is_set()):
        pl=[];th=[]
        for i in(0,1):
            o,m,y=decide(w,i,options(w,i),llm[i]);pl.append(o);th.append(dict(meta=m,why=y))
        rep["result"]=w.step(pl);f=w.frame();f["think"]=th;f["vis"]=[sorted(vis(w,0)),sorted(vis(w,1))];rep["frames"].append(f)
        if status is not None:status["day"]=w.day
        if delay:save();time.sleep(delay)
    save();return rep
class H(http.server.SimpleHTTPRequestHandler):
    st=dict(running=False,day=0);stop=None;W=None;R=None
    def local(s):
        h=s.headers.get("host","")
        return h.split(":")[0] in("127.0.0.1","localhost") and s.headers.get("origin") in(None,"http://"+h)
    def reply(s,code,obj):
        s.send_response(code);s.send_header("content-type","application/json");s.end_headers();s.wfile.write(json.dumps(obj).encode())
    def do_GET(s):
        if s.path=="/favicon.ico":s.send_response(204);s.end_headers();return
        if s.path=="/api/config":return s.reply(200,webcfg.get()) if s.local() else s.send_error(403)
        if s.path.startswith("/api/status"):
            s.send_response(200);s.send_header("content-type","application/json");s.end_headers();s.wfile.write(json.dumps(H.st).encode())
        else:super().do_GET()
    def do_POST(s):
        h=s.headers.get("host","")
        if h.split(":")[0] not in("127.0.0.1","localhost") or s.headers.get("origin") not in(None,"http://"+h):return s.send_error(403)
        n=int(s.headers["content-length"]);u=urllib.parse.urlparse(s.path)
        if n>50_000_000:return s.send_error(413)
        raw=s.rfile.read(n)
        if u.path in("/api/config","/api/ost"):
            try:
                if u.path=="/api/ost":webcfg.upload(urllib.parse.parse_qs(u.query)["name"][0],raw)
                else:webcfg.save(json.loads(raw))
            except Exception as err:return s.reply(400,dict(error=str(err) or "rejected"))
            return s.reply(200,{})
        d=json.loads(raw)
        if H.stop:H.stop.set();time.sleep(.3)
        H.stop=threading.Event();H.st.update(running=True,day=0)
        def go():
            try:run(H.W,json.load(open("data/countries.json")),d["a"],d["b"],int(d.get("seed",1)),int(d.get("turns",150)),(d.get("ai1")=="llm",d.get("ai2")=="llm"),float(d.get("delay",.6)),H.stop,H.st,(d.get("ea",[]),d.get("eb",[])),dict(wex=d.get("wex",True),nuke=d.get("nuke",False)))
            finally:H.st["running"]=False
        threading.Thread(target=go,daemon=True).start();s.send_response(200);s.end_headers();s.wfile.write(b"{}")
    def log_message(s,*a):pass
def main():
    ap=argparse.ArgumentParser();ap.add_argument("--a",default="GRC");ap.add_argument("--b",default="TUR");ap.add_argument("--turns",type=int,default=150);ap.add_argument("--seed",type=int,default=1)
    ap.add_argument("--ea",default="",help="extra allies of A, e.g. JPN,KOR");ap.add_argument("--eb",default="");ap.add_argument("--serve",action="store_true");ap.add_argument("--port",type=int,default=8000);ap.add_argument("--llm",action="store_true",help="use AI1_/AI2_ settings from .env");ap.add_argument("--no-armistice",action="store_true",help="turn off world exhaustion");ap.add_argument("--nukes",action="store_true");x=ap.parse_args();env()
    os.makedirs("public",exist_ok=True);shutil.copy("viewer.html","public/index.html");shutil.copy("data/world.json","public/world.json");shutil.copy("data/countries.json","public/countries.json")
    shutil.copy("data/music.json","public/music.json");shutil.copytree("ost","public/ost",dirs_exist_ok=True)
    W=World();R=json.load(open("data/countries.json"))
    if x.serve:
        H.W,H.R=W,R;srv=http.server.ThreadingHTTPServer(("127.0.0.1",x.port),functools.partial(H,directory="public"));print(f"Lobby: http://127.0.0.1:{x.port}  (pick two nations, press DECLARE WAR)");srv.serve_forever()
    else:
        r=run(W,R,x.a,x.b,x.seed,x.turns,(x.llm,x.llm),extra=(x.ea.split(",") if x.ea else [],x.eb.split(",") if x.eb else []),opt=dict(wex=not x.no_armistice,nuke=x.nukes));print(r["frames"][-1]["d"],"days:",json.dumps(r["result"]))
if __name__=="__main__":main()
