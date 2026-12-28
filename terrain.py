import json,math,pathlib,concurrent.futures,urllib.request
from PIL import Image
world=json.load(open('world.json'))
g=next(f['geometry'] for f in world['features'] if f['properties']['ADM0_A3']=='IND')
rings=[p[0] for p in (g['coordinates'] if g['type']=='MultiPolygon' else [g['coordinates']])]
def inside(x,y,r):
 return sum(1 for (a,b),(c,d) in zip(r,r[1:]) if (b>y)!=(d>y) and x<(c-a)*(y-b)/(d-b)+a)%2
z=5;n=2**z; samples=[]
for j in range(84):
 y=6+j*.38
 for i in range(81):
  x=67+i*.38
  if any(inside(x,y,r) for r in rings):
   u=(x+180)/360*n*256
   v=(1-math.asinh(math.tan(math.radians(y)))/math.pi)*n*128
   samples.append((i,j,int(u),int(v)))
keys=sorted(set((u//256,v//256) for _,_,u,v in samples))
def tile(k):
 a,b=k
 fn=pathlib.Path(f'terrain-{a}-{b}.png')
 if not fn.exists():
  with urllib.request.urlopen(f'https://s3.amazonaws.com/elevation-tiles-prod/terrarium/{z}/{a}/{b}.png',timeout=18) as r:fn.write_bytes(r.read())
 return k,Image.open(fn).convert('RGB')
with concurrent.futures.ThreadPoolExecutor(8) as e: tiles=dict(e.map(tile,keys))
cells=[]
for i,j,u,v in samples:
 r,g,b=tiles[u//256,v//256].getpixel((u%256,v%256))
 cells.append([i,j,round(r*256+g+b/256-32768)])
open('atlas-terrain.js','w').write('const terrain='+json.dumps(cells,separators=(',',':'))+';\n')
print(len(cells),min(i[2] for i in cells),max(i[2] for i in cells))
