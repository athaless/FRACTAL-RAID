"""Deterministic environment profiles for FRACTAL RAID 2.0."""
from dataclasses import dataclass
from functools import lru_cache

BIOME_LENGTH = 800
TRANSITION = 100

@dataclass(frozen=True)
class Biome:
    name: str
    sky: tuple
    horizon: tuple
    fog: tuple
    water: tuple
    glint: tuple
    rock_low: tuple
    rock_high: tuple
    bank_low: tuple
    bank_high: tuple
    shore: tuple
    sun: tuple
    height: float
    ridge: float
    snow: float

BIOMES = {
    'forest': Biome('FOREST VALLEY', (18,42,57),(141,179,165),(117,155,149),(21,88,104),(47,143,139),(28,62,49),(102,132,85),(42,78,46),(123,156,78),(112,188,135),(255,216,145),.82,.75,0),
    'desert': Biome('DESERT CANYON',(42,46,74),(225,150,104),(191,133,104),(31,103,123),(68,164,166),(112,59,42),(219,151,91),(119,83,48),(227,183,119),(220,179,120),(255,214,128),1.12,1.45,0),
    'snow': Biome('FROZEN PEAKS',(29,55,86),(172,205,224),(158,184,204),(25,82,119),(77,160,198),(56,79,108),(153,177,197),(83,116,139),(213,232,239),(185,225,239),(255,237,205),1.22,1.1,1),
    'industrial': Biome('INDUSTRIAL BASE',(36,40,55),(152,138,121),(121,120,123),(31,74,91),(63,114,127),(49,55,65),(117,121,124),(68,76,77),(135,141,134),(174,172,137),(255,187,117),.48,.55,0),
}
ORDER = tuple(BIOMES)

def blend(a,b,t):
    if isinstance(a,tuple): return tuple(round(x+(y-x)*t) for x,y in zip(a,b))
    return a+(b-a)*t

@lru_cache(maxsize=2048)
def style(z, locked=None):
    """Blend across boundaries; coordinates remain independent of frame timing."""
    if locked: return BIOMES[locked]
    z=max(0,z); sector=int(z//BIOME_LENGTH); pos=z%BIOME_LENGTH
    a=BIOMES[ORDER[sector%len(ORDER)]]
    if pos<BIOME_LENGTH-TRANSITION: return a
    b=BIOMES[ORDER[(sector+1)%len(ORDER)]]
    t=(pos-(BIOME_LENGTH-TRANSITION))/TRANSITION; t=t*t*(3-2*t)
    vals=[blend(getattr(a,k),getattr(b,k),t) for k in Biome.__dataclass_fields__ if k!='name']
    return Biome(a.name if t<.5 else b.name,*vals)

def key_at(z,locked=None):
    if locked:return locked
    return ORDER[int((max(0,z)+TRANSITION/2)//BIOME_LENGTH)%len(ORDER)]
