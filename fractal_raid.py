"""FRACTAL RAID 2.1.1 — protótipo arcade 3D procedural.
Python 3.10+, Tkinter e Pillow (python -m pip install pillow).
Executar: python fractal_raid.py [--fullscreen] [--seed 42]
Teste sem janela: python fractal_raid.py --self-test
Captura: python fractal_raid.py --preview imagem.png
"""
import argparse, math, random, time, tkinter as tk
from dataclasses import dataclass
from functools import lru_cache
from PIL import Image, ImageDraw, ImageFont, ImageTk

from biomes import BIOMES, style, key_at
from water import surface, waterfall, waterfall_side

W,H=960,600
F=670
TAU=math.tau

def clamp(v,a=0,b=1): return max(a,min(b,v))
def mix(a,b,t): return tuple(int(x+(y-x)*clamp(t)) for x,y in zip(a,b))
def smooth(t): t=clamp(t); return t*t*(3-2*t)
def hash2(x,z,s):
    n=(x*374761393+z*668265263+s*1442695041)&0xffffffff
    n=((n^(n>>13))*1274126177)&0xffffffff
    return (n^(n>>16))/4294967295

def noise(x,z,s):
    i,j=math.floor(x),math.floor(z); u,v=smooth(x-i),smooth(z-j)
    a=hash2(i,j,s)*(1-u)+hash2(i+1,j,s)*u
    b=hash2(i,j+1,s)*(1-u)+hash2(i+1,j+1,s)*u
    return a*(1-v)+b*v

def fbm(x,z,s):
    return sum(noise(x*2**i,z*2**i,s+i*31)*.5**i for i in range(4))/1.875

class World:
    def __init__(self,seed,biome=None): self.seed=seed; self.biome=biome
    def style(self,z): return style(int(z),self.biome)
    def center(self,z):
        p=self.seed%101*.027
        return 12*math.sin(z*.012+p)+7*math.sin(z*.023+1.4+p)+9*math.sin(z*.005-p)
    def width(self,z):
        narrow=smooth((math.sin(z*.009-.7)+.5)/1.5)
        difficulty=min(3,z/2500)
        return 22-9*narrow+2*math.sin(z*.019)-difficulty
    @lru_cache(maxsize=14000)
    def row(self,j):
        z=j*5; c=self.center(z); w=self.width(z); out=[]; env=self.style(z)
        # A malha segue a margem, portanto a água e a terra nunca se sobrepõem.
        for u in (-5.4,-4.4,-3.5,-2.8,-2.25,-1.8,-1.45,-1.18,-1,-.66,-.33,0,.33,.66,1,1.18,1.45,1.8,2.25,2.8,3.5,4.4,5.4):
            x=c+u*w; edge=abs(u)-1
            if edge<=0: y=0
            else:
                n=fbm(x*.035,z*.035,self.seed)
                ridge=(1-abs(2*noise(x*.07,z*.07,self.seed+92)-1))**2
                y=.5+env.height*(smooth(edge/1.15)*(3+16*n+9*ridge*env.ridge)+smooth(edge/3)*8)
            out.append((x,y,z))
        return tuple(out)

@dataclass
class Target:
    kind:str; z:float; offset:float=0; x:float=0; dead:bool=False; phase:float=0
    @property
    def y(self): return {'boat':1.4,'heli':5,'jet':5,'fuel':1.6,'bridge':2.6}[self.kind]

@dataclass
class Bullet:
    x:float; y:float; z:float; old:float

@dataclass
class Spark:
    x:float; y:float; z:float; vx:float; vy:float; vz:float; ttl:float; color:tuple

class Game:
    def __init__(self,seed=42,biome=None):
        self.seed=seed; self.world=World(seed,biome); self.rng=random.Random(seed); self.reset()
    def reset(self):
        self.rng.seed(self.seed); self.z=0.; self.x=self.world.center(0); self.speed=32.; self.bank=0.; self.t=0.; self.fuel=100.; self.score=0; self.lives=3; self.inv=0.; self.cooldown=0.; self.targets=[]; self.bullets=[]; self.sparks=[]; self.next_spawn=65.; self.next_bridge=280.; self.count=0; self.bridges=0; self.message='MISSION START'; self.msg_t=2.5; self.over=False; self.paused=False; self.camx=self.x; self.camera_roll=0.; self.muzzle=0.; self.shots=0; self.hits=0; self.auto=False; self.god=False; self.spawn()
    def spawn(self):
        while self.next_spawn<self.z+420:
            z=self.next_spawn; self.count+=1
            if z>=self.next_bridge-20:
                z=self.next_bridge; kind='bridge'; self.next_bridge+=280
            elif self.count%5==0: kind='fuel'
            else: kind=('boat','heli','boat','jet')[(self.count-1)%4]
            offset=0 if kind=='bridge' else self.rng.uniform(-.57,.57)
            # Primeiro alvo na linha de tiro, para tornar o feedback imediato.
            if self.count==1: offset=0
            obj=Target(kind,z,offset,phase=self.rng.random()*TAU); self.locate(obj); self.targets.append(obj)
            self.next_spawn=z+(43 if kind=='bridge' else self.rng.uniform(34,48))
    def locate(self,o):
        w=self.world.width(o.z); wiggle=0
        if o.kind in ('heli','jet'): wiggle=math.sin(self.t*(1.2 if o.kind=='heli' else 2.1)+o.phase)*.24
        o.x=self.world.center(o.z)+clamp(o.offset+wiggle,-.75,.75)*w
    def notify(self,msg): self.message=msg; self.msg_t=2.0
    def burst(self,x,y,z,color,n=23):
        for _ in range(n):
            self.sparks.append(Spark(x,y,z,self.rng.uniform(-13,13),self.rng.uniform(2,15),self.rng.uniform(-10,10),self.rng.uniform(.3,.85),color))
    def damage(self,msg):
        if self.god:
            if msg=='RIVER BANK HIT':self.x=self.world.center(self.z)
            return
        if self.inv or self.over:return
        self.lives-=1; self.inv=2.4; self.burst(self.x,4,self.z,(255,145,62)); self.notify(msg)
        if self.lives<=0: self.over=True
        else: self.x=self.world.center(self.z); self.fuel=max(self.fuel,40)
    def fire(self):
        if self.cooldown>0:return
        self.cooldown=.145; self.muzzle=.085; self.shots+=1
        self.bullets.append(Bullet(self.x,4.1,self.z+3,self.z+3))
    def update(self,dt,keys):
        if self.over or self.paused:return
        dt=min(dt,.05); self.t+=dt; self.inv=max(0,self.inv-dt); self.msg_t=max(0,self.msg_t-dt); self.cooldown=max(0,self.cooldown-dt); self.muzzle=max(0,self.muzzle-dt)
        lr=int(bool(keys&{'right','d'}))-int(bool(keys&{'left','a'}))
        fast=bool(keys&{'up','w'}); slow=bool(keys&{'down','s'})
        target_speed=48 if fast else 20 if slow else 32+min(12,self.z/350)
        self.speed+=(target_speed-self.speed)*min(1,dt*3.5)
        oldz=self.z; oldx=self.x; self.z+=self.speed*dt
        if self.auto and not lr:
            goal=self.world.center(self.z+14)
            lr=clamp((goal-self.x)*.20,-1,1)
        self.x+=lr*24*dt
        self.bank+=(lr*.43-self.bank)*min(1,dt*8)
        self.camx+=(self.x-self.camx)*min(1,dt*5)
        self.camera_roll+=(lr*.018-self.camera_roll)*min(1,dt*4)
        self.fuel=100. if self.god else max(0,self.fuel-dt*(2.15 if fast else 1.15 if slow else 1.65))
        if keys&{'space','z','control_l','control_r'}:self.fire()
        self.spawn()
        for o in self.targets:
            if o.dead:continue
            self.locate(o)
        # Colisões varridas: evita que tiros rápidos atravessem alvos entre frames.
        for b in self.bullets:
            b.old=b.z; b.z+=175*dt
            candidates=[]
            for o in self.targets:
                if o.dead:continue
                radius=4 if o.kind=='bridge' else 2.6 if o.kind=='boat' else 2.2
                if b.old-radius<=o.z<=b.z+radius and (o.kind=='bridge' or abs(b.x-o.x)<radius): candidates.append(o)
            if candidates:
                o=min(candidates,key=lambda v:v.z); o.dead=True; b.z=-999; self.hits+=1
                points={'boat':100,'heli':150,'jet':200,'bridge':500,'fuel':0}[o.kind]; self.score+=points
                if o.kind=='bridge': self.bridges+=1
                self.notify('FUEL DESTROYED' if o.kind=='fuel' else f'{o.kind.upper()}  +{points}')
                self.burst(b.x if o.kind=='bridge' else o.x,o.y,o.z,(255,180,65),42 if o.kind=='bridge' else 23)
        self.bullets=[b for b in self.bullets if self.z-8<b.z<self.z+270]
        for o in self.targets:
            if o.dead:continue
            if oldz-2<=o.z<=self.z+2:
                if o.kind=='bridge':self.damage('BRIDGE COLLISION'); o.dead=True
                elif abs(self.x-o.x)<(4.0 if o.kind=='fuel' else 3.2):
                    o.dead=True
                    if o.kind=='fuel':self.fuel=min(100,self.fuel+38);self.score+=50;self.notify('REFUEL +38%');self.burst(o.x,2,o.z,(89,255,175),12)
                    else:self.damage('ENEMY COLLISION')
        if abs(self.x-self.world.center(self.z))>self.world.width(self.z)-1.6:self.damage('RIVER BANK HIT')
        if self.fuel<=0:self.damage('OUT OF FUEL')
        self.targets=[o for o in self.targets if o.z>self.z-45 and not o.dead]
        for p in self.sparks:p.x+=p.vx*dt;p.y+=p.vy*dt;p.z+=p.vz*dt;p.vy-=24*dt;p.ttl-=dt
        self.sparks=[p for p in self.sparks if p.ttl>0]

SKY=(16,20,43); FOG=(104,96,132); WATER=(22,89,112); LIGHT=(103,237,239); INK=(8,17,29)

class Renderer:
    def __init__(self): self.fonts={}; self.wire=False; self.hud=True
    def font(self,size,bold=False):
        key=(size,bold)
        if key not in self.fonts:
            for name in (('DejaVuSansMono-Bold.ttf','consolab.ttf') if bold else ('DejaVuSansMono.ttf','consola.ttf')):
                try:self.fonts[key]=ImageFont.truetype(name,size);break
                except OSError:pass
            else:self.fonts[key]=ImageFont.load_default()
        return self.fonts[key]
    def text(self,x,y,s,size=14,color=(215,242,244),anchor='la',bold=False):self.d.text((x,y),s,font=self.font(size,bold),fill=color,anchor=anchor)
    def setup(self,g):
        self.g=g; self.env=g.world.style(g.z); self.img=Image.new('RGB',(W,H),self.env.sky); self.d=ImageDraw.Draw(self.img); self.cz=g.z-33; self.cx=g.camx; self.cy=24; self.pitch=.32; self.cp=math.cos(self.pitch); self.sp=math.sin(self.pitch); self.roll=g.camera_roll
    def project(self,x,y,z):
        xx=x-self.cx; yy=y-self.cy; zz=z-self.cz
        depth=zz*self.cp-yy*self.sp
        if depth<1:return None
        up=yy*self.cp+zz*self.sp; sx=F*xx/depth; sy=-F*up/depth
        return (W/2+sx-sy*self.roll,H*.53+sy+sx*self.roll)
    def poly(self,pts,col,outline=None):
        if any(p is None for p in pts):return
        self.d.polygon(pts,fill=col,outline=outline)
    def worldpoly(self,pts,col,outline=None): self.poly([self.project(*p) for p in pts],col,outline)
    def line(self,pts,col,width=1):
        if not any(p is None for p in pts):self.d.line(pts,fill=col,width=width)
    def sky(self):
        for y in range(0,H,3):self.d.rectangle((0,y,W,y+2),fill=mix(self.env.sky,self.env.horizon,min(1,y/230)))
        sunx=750; suny=78; radius=46
        for y in range(-radius,radius+1):
            if y>0 and y%10>6:continue
            dx=math.sqrt(max(0,radius*radius-y*y)); self.d.line((sunx-dx,suny+y,sunx+dx,suny+y),fill=mix(self.env.sun,mix(self.env.sun,self.env.horizon,.55),(y+radius)/(radius*2)))
        for i in range(9):
            x=(i*153+50-self.g.x*.65)%1100-70; y=20+(i*37)%80
            self.d.line((x,y,x+50+(i%3)*25,y),fill=mix(self.env.sky,self.env.horizon,.55),width=2)
    def terrain(self):
        g=self.g; start=math.ceil((self.cz+3)/5); end=math.floor((g.z+410)/5)
        # Draw objects with their terrain strip, back to front. The near-edge
        # bias avoids painting an object's own footprint over its model.
        buckets={}
        for o in sorted(g.targets,key=lambda o:o.z,reverse=True):
            if g.z-4<o.z<g.z+340:
                band=math.floor((o.z-5)/5)
                buckets.setdefault(band,[]).append(o)
        far=None
        for j in range(end,start-1,-1):
            row=g.world.row(j); proj=[self.project(*p) for p in row]
            if far:
                fr,fp=far; dist=row[0][2]-g.z; fog=clamp((dist-55)/380)*.9; env=g.world.style(row[0][2]); fogcol=self.env.fog
                for i in range(len(row)-1):
                    p=[proj[i],proj[i+1],fp[i+1],fp[i]]
                    if any(v is None for v in p):continue
                    water=8<=i<14
                    if water:
                        surface(self,row,fr,i,p,j,env,fog)
                    else:
                        a,b,c,d=row[i],row[i+1],fr[i+1],fr[i]
                        slope=(b[1]-a[1])/max(1,b[0]-a[0]); dz=(d[1]-a[1])/5
                        light=clamp(.51-slope*.28+dz*.19,.12,.92)
                        low=env.rock_low; high=env.rock_high
                        if i in (7,14):low=env.bank_low;high=env.bank_high
                        col=mix(low,high,light)
                        snowline=clamp((sum(v[1] for v in (a,b,c,d))/4-11)/10)
                        col=mix(col,(222,237,245),snowline*env.snow)
                        # triangulação dá leitura low-poly sem texturas externas
                        self.poly(p[:3],mix(col,fogcol,fog));self.poly([p[0],p[2],p[3]],mix(mix(col,env.rock_high,.07),fogcol,fog))
                        if self.wire:self.line(p+[p[0]],mix(env.shore,fogcol,fog),1)
                for i in (8,14):self.line([proj[i],fp[i]],mix(env.shore,fogcol,fog),2 if dist<75 else 1)
                if -12<dist<260:
                    self.scenery(row,j,env,fog)
                    waterfall(self,row,fr,j,env,fog)
            for o in buckets.get(j,()):self.entity(o)
            far=(row,proj)
    def scenery(self,row,j,env,fog):
        # Decorative geometry stays outside the river; it cannot affect collision or fuel.
        kind=key_at(j*5,self.g.world.biome); seed=self.g.seed
        if kind not in ('forest','industrial'): return
        for side,idx in enumerate((6,16)):
            chance=hash2(j,side,seed+713)
            if chance>(.43 if kind=='forest' else .15):continue
            x,y,z=row[idx]; scale=.8+hash2(j,side,seed+92)*.9
            if kind=='forest':
                h=5*scale; r=1.7*scale
                trunk=mix((91,68,45),self.env.fog,fog); dark=mix((21,69,45),self.env.fog,fog); light=mix((66,130,72),self.env.fog,fog)
                self.line([self.project(x,y,z),self.project(x,y+h*.7,z)],trunk,2)
                for base,top,rad in ((.15,.76,1),(.43,1,.73)):
                    tip=(x,y+h*top,z); a=(x-r*rad,y+h*base,z); b=(x+r*rad,y+h*base,z); c=(x,y+h*base,z-r*rad)
                    self.worldpoly([tip,a,c],dark);self.worldpoly([tip,c,b],light)
            else:
                col=mix((126,137,139),self.env.fog,fog)
                self.box(x,y+2.5*scale,z,4*scale,5*scale,4*scale,col)
                self.box(x,y+5.7*scale,z,3.2*scale,1.4*scale,3.2*scale,mix((174,107,72),self.env.fog,fog))
                if chance<.055:self.box(x+2*scale,y+5*scale,z,1.2*scale,10*scale,1.2*scale,col)
    def model(self,vertices,faces,x,y,z,scale=1,bank=0,yaw=0):
        cb,sb=math.cos(bank),math.sin(bank); ca,sa=math.cos(yaw),math.sin(yaw)
        v=[]
        for a,b,c in vertices:
            a,b=a*cb-b*sb,a*sb+b*cb; a,c=a*ca+c*sa,c*ca-a*sa
            v.append((x+a*scale,y+b*scale,z+c*scale))
        for ids,col in sorted(faces,key=lambda f:sum((v[i][2]-self.cz)*self.cp-(v[i][1]-self.cy)*self.sp for i in f[0])/len(f[0]),reverse=True):
            self.worldpoly([v[i] for i in ids],col,(32,47,58))
    def box(self,x,y,z,sx,sy,sz,col):
        v=[(a*sx/2,b*sy/2,c*sz/2) for c in (-1,1) for b in (-1,1) for a in (-1,1)]
        f=[((0,1,3,2),mix(col,(0,0,0),.35)),((4,5,7,6),col),((0,4,6,2),mix(col,(0,0,0),.2)),((1,5,7,3),mix(col,(255,255,255),.12)),((2,3,7,6),mix(col,(255,255,255),.3)),((0,1,5,4),col)]
        self.model(v,f,x,y,z)
    def shadow(self,x,z,sx,sz): self.worldpoly([(x-sx,0.04,z),(x,0.04,z+sz),(x+sx,0.04,z),(x,0.04,z-sz)],(14,53,75))
    def ship(self,x,y,z,bank=0,enemy=False):
        col=(233,112,80) if enemy else (199,225,232); side=mix(col,(30,48,75),.47); dark=(61,87,112); glass=(36,175,209) if not enemy else (255,196,100)
        v=[(0,0,4.4),(-.75,0,1.2),(.75,0,1.2),(-.93,0,-3),(.93,0,-3),(0,.85,-.5),(0,-.45,-1),(-4.6,-.08,-2.5),(4.6,-.08,-2.5),(-1.0,-.08,.8),(1.0,-.08,.8),(-2.2,.05,-3.5),(2.2,.05,-3.5),(-.65,1.75,-2.8),(.65,1.75,-2.8),(0,.66,1.9),(0,1.03,.05)]
        f=[((0,1,5),col),((0,5,2),col),((1,3,5),side),((2,5,4),col),((3,4,5),dark),((0,2,6,1),side),((1,6,3),side),((2,4,6),side),((9,7,3),col),((10,4,8),mix(col,(255,255,255),.18)),((3,11,1),side),((4,2,12),col),((3,13,5),side),((4,5,14),col),((15,1,16),glass),((15,16,2),glass)]
        self.model(v,f,x,y,z,.82 if not enemy else .72,bank)
        if not enemy:
            for off in (-.48,.48):
                a=self.project(x+off*.82,y-.05,z-2.45); b=self.project(x+off*.82,y-.12,z-4.5-math.sin(self.g.t*48)*.7)
                self.line([a,b],(255,133,54),5);self.line([a,b],(255,236,156),2)
    def entity(self,o):
        x,z=o.x,o.z; kind=o.kind; p=self.project(x,o.y+2,z)
        if kind=='bridge':
            w=self.g.world.width(z)+2; self.box(x,2,z,w*2,1.7,5,(130,139,158))
            for a in (-.9,-.42,.42,.9): self.box(x+a*w,1,z,1.2,2.5,2,(112,124,143))
            for a in (-.65,0,.65):self.box(x+a*w,3,z,1.5,.35,5,(242,167,68))
        elif kind=='boat':
            self.shadow(x,z,2.0,3.2);self.worldpoly([(x-1.9,.6,z-3),(x+1.9,.6,z-3),(x+1.7,.6,z+1.4),(x,1,z+3.7),(x-1.7,.6,z+1.4)],(220,120,72),(70,51,54));self.box(x,1.2,z,2.7,1.4,4,(179,103,67));self.box(x,2.2,z-.3,1.6,1.1,1.8,(227,202,148));self.box(x,2.9,z-.5,.25,.75,.25,(249,224,155))
        elif kind=='heli':
            self.shadow(x,z,2.8,2);self.box(x,5,z,2.3,1.8,4,(221,119,71));self.box(x,5.3,z-2, .55,.65,4,(170,84,68));self.box(x,5.6,z+1.2,1.8,.8,1.5,(90,203,220));a=self.g.t*21+o.phase;self.line([self.project(x+math.cos(a)*4,6.5,z+math.sin(a)*4),self.project(x-math.cos(a)*4,6.5,z-math.sin(a)*4)],(236,230,207),2)
        elif kind=='jet':self.shadow(x,z,3,2);self.ship(x,5,z,math.sin(self.g.t+o.phase)*.3,True)
        elif kind=='fuel':
            self.shadow(x,z,3,3);self.box(x,1.25,z,5,2.5,5,(54,181,127));self.box(x,2.7,z,4,.4,4,(160,250,170));q=self.project(x,3.15,z)
            if q:self.text(*q,'F',max(9,min(24,int(650/max(25,z-self.cz)))),(9,45,44),'mm',True)
        if p and 0<p[0]<W and 65<p[1]<H-90 and z>self.g.z+8 and z<self.g.z+175:
            label={'boat':'BOAT','heli':'HELI','jet':'JET','fuel':'FUEL','bridge':'BRIDGE'}[kind]; c=(115,255,177) if kind=='fuel' else (255,206,121)
            self.text(p[0],p[1]-12,label,10,c,'ms',True)
    def bullets(self):
        for b in self.g.bullets:
            a=self.project(b.x,b.y,b.z); q=self.project(b.x,b.y,max(b.old-5,self.g.z+2));self.line([q,a],(255,102,61),7);self.line([q,a],(255,239,145),3)
            if a:self.d.ellipse((a[0]-2,a[1]-2,a[0]+2,a[1]+2),fill=(255,255,225))
    def effects(self):
        for p in self.g.sparks:
            q=self.project(p.x,max(0,p.y),p.z)
            if q:
                r=max(1,min(5,160/max(15,p.z-self.cz)*p.ttl));self.d.ellipse((q[0]-r,q[1]-r,q[0]+r,q[1]+r),fill=mix((255,248,184),p.color,.65))
    def hud_draw(self):
        g=self.g; d=self.d; cyan=(133,235,237); white=(228,243,246); muted=(140,171,185)
        d.rectangle((0,0,W,56),fill=INK);d.line((0,56,W,56),fill=(49,107,127),width=1)
        self.text(20,8,'FRACTAL RAID',22,cyan,bold=True);self.text(21,35,self.env.name,10,muted)
        self.text(320,11,'SCORE',11,muted,'ma');self.text(320,25,f'{g.score:06}',23,white,'ma',True)
        self.text(475,11,'DISTANCE',11,muted,'ma');self.text(475,28,f'{g.z/100:.1f} km',19,white,'ma',True)
        self.text(620,11,'SPEED',11,muted,'ma');self.text(620,28,f'{int(g.speed*12):03} KT',19,white,'ma',True)
        self.text(780,11,'LIVES',11,muted,'ma');self.text(780,28,'  '.join('▲' for _ in range(g.lives)) or '-',19,cyan,'ma',True)
        self.text(940,12,'V2.1.1',12,muted,'ra');self.text(940,32,f'BR {g.bridges:02}',12,white,'ra')
        d.rectangle((0,H-69,W,H),fill=INK);d.line((0,H-69,W,H-69),fill=(49,107,127))
        self.text(20,H-58,'FUEL',12,muted,bold=True);self.text(317,H-58,f'{int(g.fuel):02}%',14,white,'ra',True)
        for i in range(20):
            color=(95,231,179) if g.fuel>25 else (255,143,75); x=20+i*15
            d.rectangle((x,H-38,x+11,H-16),fill=color if (i+.5)*5<=g.fuel else (34,55,67))
        self.text(350,H-53,'← → STEER   ↑ ↓ SPEED',13,white);self.text(350,H-30,'Z / SPACE FIRE   P PAUSE   R RESET',12,muted)
        self.text(937,H-53,('GOD + AUTO' if g.auto else 'GOD MODE') if g.god else ('AUTO' if g.auto else 'MANUAL'),12,cyan,'ra',True);self.text(937,H-30,'G GOD / T AUTO / M GRID',11,muted,'ra')
        if g.msg_t>0:
            self.text(W/2,76,g.message,17,(255,221,146),'ma',True)
        if g.fuel<25 and int(g.t*3)%2==0:self.text(W/2,100,'LOW FUEL',18,(255,105,82),'ma',True)
        # Mira mostra a trajetória real do tiro à frente, sem encobrir o avião.
        aim=self.project(g.x,4.1,g.z+60)
        if aim and 65<aim[1]<H-90:
            x,y=aim; c=(175,243,234);self.line([(x-12,y),(x-5,y)],c);self.line([(x+5,y),(x+12,y)],c);self.line([(x,y-12),(x,y-5)],c);self.line([(x,y+5),(x,y+12)],c)
    def render(self,g):
        self.setup(g);self.sky();self.terrain()
        self.bullets();self.effects();self.shadow(g.x,g.z,4,5)
        if not g.inv or int(g.t*10)%2==0:self.ship(g.x,4.1,g.z,g.bank)
        if g.muzzle:
            p=self.project(g.x,4.1,g.z+3.6)
            if p:self.d.ellipse((p[0]-5,p[1]-5,p[0]+5,p[1]+5),fill=(255,239,145))
        if self.hud:self.hud_draw()
        if g.paused or g.over:
            self.d.rectangle((W/2-225,H/2-70,W/2+225,H/2+70),fill=INK,outline=(105,224,225),width=2)
            self.text(W/2,H/2-36,'GAME OVER' if g.over else 'PAUSED',32,(234,244,245),'mm',True)
            self.text(W/2,H/2+13,f'SCORE {g.score:06}   /   R TO RESTART' if g.over else 'PRESS P TO RESUME',15,LIGHT,'mm')
        return self.img

class App:
    def __init__(self,root,seed,fullscreen,biome=None):
        self.root=root;self.game=Game(seed,biome);self.renderer=Renderer();self.keys=set();self.fullscreen=fullscreen;self.last=time.perf_counter();self.acc=0
        root.title('FRACTAL RAID — River campaign 2.1.1');root.geometry('1152x720');root.minsize(640,400);root.configure(bg='#08111d');root.attributes('-fullscreen',fullscreen)
        self.canvas=tk.Canvas(root,bg='#08111d',highlightthickness=0);self.canvas.pack(fill='both',expand=True);self.item=self.canvas.create_image(0,0,anchor='center');self.photo=None
        root.bind('<KeyPress>',self.down);root.bind('<KeyRelease>',self.up);root.bind('<FocusOut>',lambda e:self.keys.clear());root.after(50,self.loop)
    def down(self,e):
        k=e.keysym.lower(); first=k not in self.keys;self.keys.add(k)
        if not first:return
        if k=='escape':self.root.destroy()
        elif k=='f11':self.fullscreen=not self.fullscreen;self.root.attributes('-fullscreen',self.fullscreen)
        elif k=='p':self.game.paused=not self.game.paused
        elif k=='r':self.game.reset()
        elif k=='t':self.game.auto=not self.game.auto;self.game.notify('AUTO PILOT' if self.game.auto else 'MANUAL FLIGHT')
        elif k=='g':
            if not self.game.over:
                self.game.god=not self.game.god
                if self.game.god:self.game.fuel=100.;self.game.inv=0.
                self.game.notify('GOD MODE ON' if self.game.god else 'GOD MODE OFF')
        elif k=='m':self.renderer.wire=not self.renderer.wire
        elif k=='h':self.renderer.hud=not self.renderer.hud
    def up(self,e):self.keys.discard(e.keysym.lower())
    def loop(self):
        now=time.perf_counter();self.acc+=min(.12,now-self.last);self.last=now
        while self.acc>=1/60:self.game.update(1/60,self.keys);self.acc-=1/60
        img=self.renderer.render(self.game); cw,ch=self.canvas.winfo_width(),self.canvas.winfo_height(); scale=min(cw/W,ch/H); size=(max(1,int(W*scale)),max(1,int(H*scale)))
        if size!=(W,H):img=img.resize(size,Image.Resampling.BILINEAR)
        self.photo=ImageTk.PhotoImage(img);self.canvas.coords(self.item,cw/2,ch/2);self.canvas.itemconfigure(self.item,image=self.photo);self.root.after(16,self.loop)

def self_test():
    g=Game(42);g.targets=[Target('boat',35,x=g.x)];g.next_spawn=9999;g.locate=lambda o:None
    for _ in range(40):g.update(1/60,{'z'})
    assert g.score==100 and g.hits==1 and g.shots>1,(g.score,g.hits,g.shots)
    g=Game(42);g.targets=[Target('fuel',1,x=g.x)];g.next_spawn=9999;g.locate=lambda o:None;g.fuel=40;g.update(1/60,set());assert g.fuel>77 and g.score==50
    g=Game(42);g.targets=[Target('bridge',30,x=g.x)];g.next_spawn=9999;g.locate=lambda o:None
    for _ in range(30):g.update(1/60,{'space'})
    assert g.bridges==1 and g.score==500
    g=Game(42);g.x+=100;g.update(1/60,set());assert g.lives==2
    g=Game(42);g.fuel=.001;g.update(1/60,set());assert g.lives==2 and g.fuel>=40
    g.reset();assert g.lives==3 and g.fuel==100 and g.score==0
    g=Game(42);g.god=True;g.fuel=0;g.x+=100;g.update(1/60,set());assert g.lives==3 and g.fuel==100 and abs(g.x-g.world.center(g.z))<1
    for msg in ('ENEMY COLLISION','BRIDGE COLLISION','OUT OF FUEL'):g.damage(msg)
    assert g.lives==3 and not g.over
    g.god=False;g.damage('ENEMY COLLISION');assert g.lives==2
    g.god=True;g.reset();assert not g.god
    g.god=True;g.auto=True
    for _ in range(5400):g.update(1/60,{'w','z'})
    assert g.z>4000 and g.lives==3 and g.fuel==100 and not g.over
    print('PASS: GOD MODE, full campaign traversal, disable and reset')
    for name in BIOMES:
        demo=Game(42,name); assert demo.world.row(10)==World(42,name).row(10)
        assert all(p[1]==0 for p in demo.world.row(10)[8:15])
        assert Renderer().render(demo).size==(W,H)
    for boundary in (800,1600,2400,3200):
        a=World(42).row(boundary//5-1); b=World(42).row(boundary//5)
        assert max(abs(x[1]-y[1]) for x,y in zip(a,b))<15
    print('PASS: four biomes, deterministic terrain, river clearance and boundary continuity')
    for name in BIOMES:
        demo=Game(42,name); r=Renderer(); demo.t=0
        a=r.render(demo).tobytes(); assert a==r.render(demo).tobytes()
        demo.t=.37; assert a!=r.render(demo).tobytes()
        assert demo.world.row(12)[11][1]==0
        assert (waterfall_side(12,demo.world)!=0)==(name!='desert')
        assert waterfall_side(12,demo.world)==waterfall_side(13,demo.world)
    print('PASS: deterministic water, animation, waterfalls and unchanged river surface')
    r=Renderer();start=time.perf_counter()
    for _ in range(20):g.update(1/30,{'z'});r.render(g)
    print(f'PASS: Z/SPACE, acerto, ponte, combustível, margem, reset; render médio {1000*(time.perf_counter()-start)/20:.1f} ms')

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--seed',type=int,default=42);p.add_argument('--fullscreen',action='store_true');p.add_argument('--self-test',action='store_true');p.add_argument('--preview');p.add_argument('--biome',choices=['auto',*BIOMES],default='auto');args=p.parse_args(); biome=None if args.biome=='auto' else args.biome
    if args.self_test:self_test();return
    if args.preview:
        g=Game(args.seed,biome);g.auto=True
        for _ in range(135):g.update(1/60,{'z'} if _>112 else set())
        Renderer().render(g).save(args.preview);return
    root=tk.Tk();App(root,args.seed,args.fullscreen,biome);root.mainloop()
if __name__=='__main__':main()
