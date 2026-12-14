"""Procedural, purely visual river effects. No changes to collision geometry."""
import math
from biomes import key_at


def mix(a,b,t):
    t=max(0.,min(1.,t))
    return tuple(round(x+(y-x)*t) for x,y in zip(a,b))


def hash01(i,j,seed):
    n=(i*374761393+j*668265263+seed*1442695041)&0xffffffff
    n=((n^(n>>13))*1274126177)&0xffffffff
    return (n^(n>>16))/4294967295


def waterfall_side(j,world):
    # Two consecutive strips, deterministic placement, no falls in dry regions.
    if j<0 or j%36 not in (12,13):return 0
    kind=key_at(j*5,world.biome)
    if kind=='desert':return 0
    return -1 if hash01(j//36,17,world.seed)<.5 else 1


def point(row,far,i,u,v):
    a,b=row[i],row[i+1]; c,d=far[i],far[i+1]
    return tuple((a[k]*(1-u)+b[k]*u)*(1-v)+(c[k]*(1-u)+d[k]*u)*v for k in range(3))


def surface(r,row,far,i,p,j,env,fog):
    g=r.g; z=j*5; t=g.t; dist=z-g.z
    x=(row[i][0]+row[i+1][0])/2
    # Broken reflection follows the sun's horizontal screen direction; the
    # river clips it naturally. Broad bank reflections stay near the edges.
    depth=max(1,z-r.cz)
    sun_x=r.cx+depth*.39
    band=math.exp(-((x-sun_x)/max(3.,depth*.075))**2)
    ripple=.5+.5*math.sin(z*.24+t*5+i*1.8)
    edge=abs(i-10.5)/2.5
    col=mix(env.water,env.glint,.08+.20*ripple)
    col=mix(col,env.rock_low,.22*edge**3)
    col=mix(col,env.sun,band*(.12+.29*ripple))
    narrow=max(0.,min(1.,(18-g.world.width(z))/6))
    rapid=narrow*(.5+.5*math.sin(z*.065+1.8))
    falls=waterfall_side(j,g.world)
    foam=(.42 if falls and i==(8 if falls<0 else 13) else 0)+rapid*.38
    col=mix(col,env.glint,foam*.30)
    r.poly(p,mix(col,r.env.fog,fog))
    if dist>285 or dist< -23:return
    # World-space flowing streaks, contained in the water quad.
    count=2 if rapid>.35 or foam>.3 else 1
    for n in range(count):
        h=hash01(j,i*3+n,g.seed+54)
        if h>.68 and count==1:continue
        v=(h+t*(.32+rapid*.75))%1
        u=.1+.22*hash01(j,i*3+n,g.seed+71)
        length=.25+.45*h
        color=mix(env.glint,env.sun,band*.82)
        color=mix(color,(218,245,242),min(.9,foam*1.7))
        strength=.3+.35*ripple+.25*foam
        color=mix(col,color,strength)
        a=r.project(*point(row,far,i,u,v)); b=r.project(*point(row,far,i,min(.94,u+length),v))
        r.line([a,b],mix(color,r.env.fog,fog),2 if dist<70 and foam>.18 else 1)
        if rapid>.37 and h<.56:
            a=r.project(*point(row,far,i,u,v)); b=r.project(*point(row,far,i,min(.95,u+.14),min(.98,v+.19)))
            r.line([a,b],mix((177,225,229),r.env.fog,fog),1)


def waterfall(r,row,far,j,env,fog):
    side=waterfall_side(j,r.g.world)
    if not side:return
    indices=(5,6,7,8) if side<0 else (17,16,15,14)
    # Draped ribbons follow the actual terrain mesh, a little above the rock.
    def vertex(idx,v,lift=.30):
        a,b=row[idx],far[idx]
        return (a[0]+(b[0]-a[0])*v,a[1]+(b[1]-a[1])*v+lift,a[2]+(b[2]-a[2])*v)
    base=mix(env.glint,(194,229,239),.65)
    for a,b in zip(indices,indices[1:]):
        r.worldpoly([vertex(a,.15),vertex(a,.85),vertex(b,.85),vertex(b,.15)],mix(base,r.env.fog,fog))
        for k in range(4):
            v=.22+k*.18; phase=(r.g.t*2.3+k*.27+j*.11)%1
            top=vertex(a,v,.38); bottom=vertex(b,v,.38)
            start=tuple(x+(y-x)*phase for x,y in zip(top,bottom))
            end=tuple(x+(y-x)*min(1,phase+.48) for x,y in zip(top,bottom))
            r.line([r.project(*start),r.project(*end)],mix((237,248,251),r.env.fog,fog),1 if j*5-r.g.z>85 else 2)
    edge=indices[-1]; inner=edge+1 if side<0 else edge-1
    a,b=row[edge],row[inner]
    for k in range(5):
        phase=(r.g.t*.9+k*.19)%1
        x=a[0]+(b[0]-a[0])*(.12+.7*phase); z=a[2]+.5+k*.8
        radius=.2+phase*.65
        p=r.project(x,.12,z); q=r.project(x+side*radius,.12,z+.4)
        r.line([p,q],mix((220,241,239),r.env.fog,fog),2)
