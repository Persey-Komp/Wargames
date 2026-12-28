#!/usr/bin/env python3
"""Bake data/world.json from Natural Earth (public domain): admin-1 provinces, cities, mountains/deserts.
Usage: python tools/build_map.py [simplify_tol]   (needs: pip install shapely numpy)"""
import json,urllib.request,math,sys,collections
import numpy as np
from shapely.geometry import shape,Point
from shapely.strtree import STRtree
from shapely.ops import unary_union
from shapely.prepared import prep
B="https://raw.githubusercontent.com/nvkelso/natural-earth-vector/master/geojson/"
get=lambda n:json.load(urllib.request.urlopen(B+n,timeout=900))["features"]
TOL=float(sys.argv[1]) if len(sys.argv)>1 else .05
ROSTER="GRC TUR ISR IRN SAU EGY RUS UKR POL FRA GBR DEU USA CHN TWN IND PAK PRK KOR JPN ARM AZE VNM DZA".split()
P=[];G=[]
for f in get("ne_10m_admin_1_states_provinces.geojson"):
    p=f["properties"];g=shape(f["geometry"])
    if g.is_empty or not g.is_valid and not g.buffer(0).is_valid: continue
    g=g if g.is_valid else g.buffer(0)
    P.append(dict(i=len(P),c=p["adm0_a3"],n=p.get("name") or p.get("name_en") or "?"));G.append(g)
try:
    import shapely;S=list(shapely.coverage_simplify(np.array(G,dtype=object),TOL));print("coverage simplify")
except Exception as e:
    print("plain simplify",e);S=[g.simplify(TOL,preserve_topology=True) for g in G]
G=[s if not s.is_empty else g for s,g in zip(S,G)]
def parts(g):
    ps=list(g.geoms) if g.geom_type=="MultiPolygon" else [g] if g.geom_type=="Polygon" else []
    ps=[q for q in ps if q.area>0]
    big=[q for q in ps if q.area>.004]
    return big or sorted(ps,key=lambda q:-q.area)[:1]
tree=STRtree(G)
for p,g in zip(P,G):
    q=parts(g)
    c=g.centroid;rp=g.representative_point();pt=c if g.contains(c) else rp
    p.update(x=round(pt.x,3),y=round(pt.y,3),a=int(g.area*111.3**2*math.cos(math.radians(pt.y))),pop=0,city="",ter="plain",co=0,pt=0,ab=0,rl=0,cap=0,
      g=[[int(round(v*100)) for xy in list(r.exterior.coords) for v in xy] for r in q])
caps={}
for f in get("ne_10m_populated_places_simple.geojson"):
    p=f["properties"];pt=Point(f["geometry"]["coordinates"]);hit=tree.query(pt,predicate="within")
    if not len(hit):
        n=tree.nearest(pt)
        if G[n].distance(pt)>.25: continue
        hit=[n]
    q=P[int(hit[0])];pm=(p.get("pop_max") or 0)/1000
    q["pop"]+=pm
    if pm>q.get("_top",0): q["_top"]=pm;q["city"]=p["name"]
    if p.get("featurecla")=="Admin-0 capital": caps[p["adm0_a3"]]=q["i"];q["cap"]=1
regs=[(f["properties"].get("featurecla"),shape(f["geometry"])) for f in get("ne_10m_geography_regions_polys.geojson")]
for cls in ("Range/mtn","Desert"):
    u=unary_union([g for c,g in regs if c==cls]);pu=prep(u);print(cls,len(regs))
    for p,g in zip(P,G):
        if not pu.intersects(g): continue
        f=g.intersection(u).area/g.area
        if cls=="Range/mtn": p["ter"]="mountain" if f>.3 else "hills" if f>.1 else p["ter"]
        elif f>.4 and p["ter"]=="plain": p["ter"]="desert"
land=prep(unary_union([g.buffer(0) for g in G]))
for p,g in zip(P,G):
    p["co"]=0 if land.contains(g.buffer(.08)) else 1
    p["pop"]=int(p["pop"]);big=p["pop"]
    p["pt"]=int(p["co"] and big>=120);p["ab"]=int(big>=150 or p["cap"]);p["rl"]=int(big>=250 or p["cap"])
    p.pop("_top",None)
    if p["ter"]=="plain" and p["y"]>52 and p["c"] in("RUS",): p["ter"]="forest"
bg=[g.buffer(.03) for g in G];L=set();uf=list(range(len(P)))
def find(a):
    while uf[a]!=a: uf[a]=uf[uf[a]];a=uf[a]
    return a
for i,g in enumerate(bg):
    for j in tree.query(g,predicate="intersects"):
        j=int(j)
        if j>i and bg[j].intersects(g): L.add((i,j,"l"));uf[find(i)]=find(j)
xy=np.array([[p["x"],p["y"]] for p in P]);comp=np.array([find(i) for i in range(len(P))])
co=np.array([p["co"] for p in P],bool);idx=np.where(co)[0]
for i in map(int,idx):
    d=111.3*np.hypot(((xy[idx,0]-xy[i,0]+180)%360-180)*math.cos(math.radians(xy[i,1])),xy[idx,1]-xy[i,1])
    d[comp[idx]==comp[i]]=1e9
    for k in np.argsort(d)[:3]:
        if d[k]<520:
            j=int(idx[k]);L.add((min(i,j),max(i,j),"s"))
C={c:dict(cap=caps.get(c)) for c in ROSTER}
json.dump(dict(P=P,L=sorted(L),C=C),open("data/world.json","w"),separators=(",",":"))
import os;print(len(P),"provinces",len(L),"links",os.path.getsize("data/world.json")//1024,"KB",{c:len([p for p in P if p["c"]==c]) for c in ROSTER})
