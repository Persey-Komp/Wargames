"""Settings the web portal can read and change. API keys are write-only."""
import json,os,re,shutil,math,ext
FILES=("tuning","countries","pmcs","factions","music")
ENV=[f"AI{i}_{k}" for i in(1,2) for k in("PROVIDER","API_KEY","MODEL","BASE_URL")]
load=lambda n:json.load(open(f"data/{n}.json"))
num=lambda v:isinstance(v,(int,float)) and math.isfinite(v)
def get():
    env={k:("(set)" if os.getenv(k) else "") if k.endswith("KEY") else os.getenv(k,"") for k in ENV}
    return dict(files={n:load(n) for n in FILES},env=env,tracks=sorted(os.listdir("ost")))
def check(n,d):
    assert isinstance(d,dict) and d,"expected a non-empty object"
    if n=="tuning":assert set(d)==set(load(n)) and all(num(v) and v>=0 for v in d.values()) and d["rail_speed"]>=50,"keep the same keys, numbers >= 0, rail_speed >= 50"
    elif n=="countries":
        old=list(load(n).values());need=set.intersection(*map(set,old));ref=old[0]
        for c,v in d.items():assert need<=set(v) and all(num(v[k])==num(ref[k]) for k in need),c+": missing field or wrong type"
    elif n=="pmcs":assert all(isinstance(v,list) and len(v)==4 and isinstance(v[0],list) and type(v[1])==int and v[2] in("sof","inf","mech","arm") and num(v[3]) for v in d.values()),"[[clients],formations,type,cost]"
    elif n=="factions":assert all(isinstance(v,list) and len(v)==3 and isinstance(v[0],str) and num(v[1]) and num(v[2]) for v in d.values()),'["PARENT",1 or -1,longitude]'
    else:assert all(isinstance(v,str) for v in d.values()),"values are file paths"
def save(body):
    if "file" in body:
        n,d=body["file"],body["data"];assert n in FILES;check(n,d)
        shutil.copy(f"data/{n}.json",f"data/{n}.json.bak")
        with open(f"data/{n}.json","w") as f:json.dump(d,f,indent=1)
        if n in("countries","music"):shutil.copy(f"data/{n}.json",f"public/{n}.json")
        if n=="pmcs":ext.PMC.clear();ext.PMC.update(d)
    if "env" in body:
        new={k:str(v).strip() for k,v in body["env"].items() if k in ENV and v!="(set)"}
        assert not any(c in v for v in new.values() for c in "\n\r#"),"no # or line breaks"
        old=open(".env").read().splitlines() if os.path.exists(".env") else []
        keep=[l for l in old if l.split("=")[0].strip() not in new]
        with open(".env","w") as f:f.write("\n".join(keep+[f"{k}={v}" for k,v in new.items() if v])+"\n")
        os.chmod(".env",0o600)
        for k,v in new.items():
            if v:os.environ[k]=v
            else:os.environ.pop(k,None)
def upload(name,data):
    name=os.path.basename(name);assert re.fullmatch(r"[\w ()-]{1,80}\.(mp3|ogg|wav|m4a)",name),"mp3, ogg, wav or m4a with a simple name"
    for d in("ost","public/ost"):
        os.makedirs(d,exist_ok=True)
        with open(f"{d}/{name}","wb") as f:f.write(data)
