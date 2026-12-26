"""Generate a portable, daylight campus model from the project's OSM snapshot.

Run python simulator/campus.py. Requires Pillow and NumPy for the light map.
Horizontal distances are local metres. Height, vegetation and materials are
illustrative. The output carries vertex colours and baked light for mobile GPUs.
"""
from pathlib import Path
from math import sin, cos, tau, hypot, sqrt, radians
from random import Random
import base64
import json
import struct

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "simulator" / "output"
import sys
if str(ROOT) not in sys.path:
    sys.path.insert(0,str(ROOT))
from services.campus_map.campus_geometry import CANOPIES, MATERIALS
from services.campus_map.campus_render import MATERIAL_COLORS

# Reuse the palette of the live map. Pink blossoms are sparse accents.
FOLIAGE = tuple(c for c in CANOPIES if c != "#ecc8cb")
LIBRARY_WALL, LIBRARY_ROOF, _ = MATERIALS["總圖書館"]
BRICK, BRICK_ROOF, _ = MATERIALS["工程一館"]

ORIGIN = (120.9951, 24.7939)
EAST = 111320 * cos(radians(ORIGIN[1]))
SOUTH = -110770


def local(point):
    lon, lat = point[:2]
    return (lon - ORIGIN[0]) * EAST, (lat - ORIGIN[1]) * SOUTH


def edges(ring):
    return zip(ring, ring[1:] + ring[:1])


def ring_of(feature):
    points = [local(p) for p in feature["geometry"]["coordinates"][0]]
    if points[0] == points[-1]:
        points.pop()
    return points


def contains(point, ring):
    x, z = point
    inside = False
    for (ax, az), (bx, bz) in edges(ring):
        if (az > z) != (bz > z) and x < ax + (z-az)*(bx-ax)/(bz-az):
            inside = not inside
    return inside


def distance(point, segment):
    (ax, az), (bx, bz) = segment
    dx, dz = bx-ax, bz-az
    x, z = point[0]-ax, point[1]-az
    t = max(0, min(1, (x*dx+z*dz) / max(1e-9, dx*dx+dz*dz)))
    return hypot(x-t*dx, z-t*dz)


def strips(ring):
    """Split a simple concave footprint into exact horizontal trapezoids."""
    levels = sorted({z for x, z in ring})
    for low, high in zip(levels, levels[1:]):
        mid = (low + high) / 2
        spans = []
        for (x, z), (u, v) in edges(ring):
            if (z > mid) != (v > mid):
                slope = (u - x) / (v - z)
                spans.append((x + slope*(low-z), x + slope*(high-z)))
        spans.sort(key=sum)
        for (a, b), (c, d) in zip(spans[::2], spans[1::2]):
            yield [(a, low), (c, low), (d, high), (b, high)]


def ellipse(x, z, rx, rz, count=12):
    return [(x+rx*cos(tau*i/count), z+rz*sin(tau*i/count)) for i in range(count)]


def tint(color, light):
    color = color.removeprefix("#")
    return tuple(min(255, round(int(color[i:i+2], 16)*light)) for i in (0, 2, 4))


class Mesh:
    def __init__(self):
        self.xyz = bytearray()
        self.rgb = bytearray()
        self.minimum = [float("inf")]*3
        self.maximum = [-float("inf")]*3

    def face(self, points, color, light=1):
        rgb = tint(color, light)
        for i in range(1, len(points)-1):
            for point in (points[0], points[i], points[i+1]):
                self.xyz.extend(struct.pack("<fff", *point))
                self.rgb.extend(bytes((*rgb, 255)))
                for k, value in enumerate(point):
                    self.minimum[k] = min(self.minimum[k], value)
                    self.maximum[k] = max(self.maximum[k], value)

    def flat(self, ring, y, color):
        for quad in strips(ring):
            self.face([(x, y, z) for x, z in quad], color)

    def disc(self, x, z, y, rx, rz, color, n=12):
        self.face([(u, y, v) for u, v in ellipse(x,z,rx,rz,n)], color)

    def band(self, ring, bottom, top, color, light=1):
        area = sum(x*v-u*z for (x,z),(u,v) in edges(ring))
        for (x,z),(u,v) in edges(ring):
            length = hypot(u-x,v-z)
            if length < .001:
                continue
            shade = .88 + .12 * ((u-x)*.38 - (v-z)*.92)/length * (1 if area>0 else -1)
            self.face([(x,bottom,z),(u,bottom,v),(u,top,v),(x,top,z)],color,light*shade)

    def line(self, a, b, width, y, color):
        x,z = a
        u,v = b
        factor = width / max(.001, 2*hypot(u-x,v-z))
        dx,dz = (v-z)*factor, (x-u)*factor
        self.face([(x+dx,y,z+dz),(u+dx,y,v+dz),
                   (u-dx,y,v-dz),(x-dx,y,z-dz)],color)

    def path(self, points, width, y, color):
        for a,b in zip(points, points[1:]):
            self.line(a,b,width,y,color)
        for x,z in points:
            self.disc(x,z,y,width/2,width/2,color,8)

    def export(self):
        """GLB 2.0 with separate aligned position and normalized RGBA streams."""
        count = len(self.xyz)//12
        binary = self.xyz+self.rgb
        doc = {
            "asset":{"version":"2.0","generator":"NTHU Friends",
                     "copyright":"Map data © OpenStreetMap contributors, ODbL"},
            "scene":0,"scenes":[{"nodes":[0]}],
            "nodes":[{"mesh":0,"extras":{"origin":ORIGIN}}],
            "extensionsUsed":["KHR_materials_unlit"],
            "materials":[{"doubleSided":True,"extensions":{"KHR_materials_unlit":{}}}],
            "meshes":[{"primitives":[{"attributes":{"POSITION":0,"COLOR_0":1},"material":0}]}],
            "buffers":[{"byteLength":len(binary)}],
            "bufferViews":[{"buffer":0,"byteLength":len(self.xyz),"target":34962},
                           {"buffer":0,"byteOffset":len(self.xyz),"byteLength":len(self.rgb),"target":34962}],
            "accessors":[{"bufferView":0,"componentType":5126,"count":count,"type":"VEC3",
                          "min":self.minimum,"max":self.maximum},
                         {"bufferView":1,"componentType":5121,"count":count,
                          "normalized":True,"type":"VEC4"}]
        }
        header = json.dumps(doc,separators=(",",":")).encode()
        header += b" "*(-len(header)%4)
        return (struct.pack("<4s4I",b"glTF",2,28+len(header)+len(binary),len(header),0x4e4f534a)
                +header+struct.pack("<II",len(binary),0x004e4942)+binary)


class Campus:
    def __init__(self):
        self.mesh = Mesh()
        self.random = Random(24)
        data = json.loads((ROOT/"static/campus_map_data.json").read_text("utf8"))
        lake = json.loads((ROOT/"data/cheng_kung_lake.geojson").read_text("utf8"))
        self.water, *self.islands = [[local(p) for p in r[:-1]]
                                    for r in lake["geometry"]["coordinates"]]
        self.blocks = []
        for feature in data["buildings"]["features"]:
            ring = ring_of(feature)
            if any(abs(x)<330 and abs(z)<380 for x,z in ring):
                self.blocks.append((ring,feature["properties"]))
        self.roads = []
        for feature in data["roads"]["features"]:
            points = [local(p) for p in feature["geometry"]["coordinates"]]
            if any(abs(x)<360 and abs(z)<410 for x,z in points):
                self.roads.append((points,feature["properties"]["class"]=="street"))
        self.trees = [local(p) for p in data["trees"]]

    def in_lake(self, p):
        return contains(p,self.water) and not any(contains(p,r) for r in self.islands)

    def landscape(self):
        m = self.mesh
        m.flat([(-900,-900),(900,-900),(900,900),(-900,900)],-1,MATERIAL_COLORS["grass"])
        for _ in range(180):
            x,z = self.random.uniform(-360,360),self.random.uniform(-400,400)
            m.disc(x,z,-.98,self.random.uniform(9,37),self.random.uniform(7,27),
                   self.random.choice(["cbdcbd",MATERIAL_COLORS["open"],"d8e6cb"]))
        m.flat(self.water,-.75,MATERIAL_COLORS["water"])
        for ring in [self.water,*self.islands]:
            for w,y,c in [(12,-.71,"bfddd7"),(6,-.69,"cce4db"),(2,-.67,"e8e1cf")]:
                m.path(ring+[ring[0]],w,y,c)
        for ring in self.islands:
            m.flat(ring,-.65,MATERIAL_COLORS["wood"])
        for _ in range(320):
            x,z = self.random.uniform(-62,166),self.random.uniform(-38,159)
            if self.in_lake((x,z)):
                m.disc(x,z,-.61,self.random.uniform(.7,3.9),.18,
                       self.random.choice(["d9ede6","cce7df","e3f4ee"]),6)
        for points,street in self.roads:
            if street:
                m.path(points,10,-.45,"d6d4c6")
                m.path(points,7,-.4,"f8f6ef")
            else:
                m.path(points,2.8,-.5,"efe7d6")

    def library(self):
        """NTHU Learning Resource Center, campus tour entry 187049.

        Orient the open book on the two long back walls of the OSM footprint.
        Both wings share a corner. The lower reading hall has its own envelope.
        """
        m = self.mesh
        def xy(u,v):
            return -54+.81*u-.586*v, -237+.586*u+.81*v
        def box(u,v,w,d):
            return [xy(u,v),xy(u+w,v),xy(u+w,v+d),xy(u,v+d)]
        def volume(ring,bottom,top,wall,roof):
            m.band(ring,bottom,top,wall)
            m.flat(ring,top,roof)

        book = [xy(u,v) for u,v in [(0,0),(71,0),(71,23),(28,23),
                                     (23,28),(23,76),(0,76)]]
        self.building(book,{"name":"書翼","height":29})
        # Terracotta end walls and paired slim openings.
        for flip in (False,True):
            def face(u,v,y):
                x,z=xy(v,u) if flip else xy(u,v)
                return x,y,z
            end = 76 if flip else 71
            for i in (0,16):
                start = i if i else -.2
                m.face([face(end+.3,start,0),face(end+.3,i+7,0),
                        face(end+.3,i+7,30),face(end+.3,start,30)],"d6b6a5")
            for col in range(6):
                u=30+col*6.6
                for side in (u,u+1.2):
                    m.face([face(side,23.3,1),face(side,24.3,1),
                            face(side,24.3,29),face(side,23.3,29)],"b99988")
            # Smaller rooftop service cores, set back from each parapet.
            roof = [xy(v,u) if flip else xy(u,v) for u,v in [(6,5),(39,5),(39,14),(6,14)]]
            volume(roof,29.4,31.4,"c9c3b7","e5e5dc")
            for j in range(3):
                x,z=xy(9,12+j*7) if flip else xy(12+j*7,9)
                m.disc(x,z,31.48,2,2,"c1cdca")
                m.disc(x,z,31.55,1.45,1.45,"9aaead")
        volume(box(23,23,18,19),4,16,"a9c3c4","e0e7e0")
        for y in (4,8,12,16):
            volume(box(22,22,20,21),y,y+.42,"f4eadc","f9f4ea")
        def oval(scale):
            return [xy(58+26*scale*cos(t),58+22*scale*sin(t))
                    for t in (tau*i/56 for i in range(56))]
        def point(p,y):
            return p[0],y,p[1]
        outer = oval(1)

        volume(oval(.91),-.5,4.8,"99b4b5","dcc7b7")
        # Four floors, with a glazed ground floor under the projecting drum.
        for y in (4.8,9.2,13.6):
            volume(outer,y,y+4.4,LIBRARY_WALL,"d8a487")
            m.band(oval(1.004),y+.6,y+3.78,"8fb0b6")
            m.band(oval(1.007),y+3.42,y+3.81,"728e92")
            m.band(oval(1.013),y+3.81,y+4.05,"f3e1c8")
        for i,(a,b) in enumerate(edges(oval(1.018))):
            def between(t):
                return (a[0]+(b[0]-a[0])*t,a[1]+(b[1]-a[1])*t)
            end = between(.68 if i%7==0 else .34)
            m.face([point(a,4.8),point(end,4.8),point(end,18),point(a,18)],BRICK)
            m.face([point(end,4.8),point(between(.05),4.8),point(between(.05),5.0),point(end,5.0)],"bba495")
            if i%7==0:
                ledge=oval(1.065)[i]
                m.face([point(a,4.8),point(ledge,4.8),point(ledge,18.2),point(a,18.2)],"c4a393")
            if i%3==0:
                m.band(ellipse(*a,.43,.43,6),-.4,4.9,"e1d9c6")
        volume(oval(1.027),18,18.7,"eee4cd","e2e4df")
        volume(oval(.90),18.71,18.9,"b5bdb5",LIBRARY_ROOF)
        for offset in range(-16,17,4):
            width=23*sqrt(1-(offset/19.8)**2)
            m.line(xy(58-width,58+offset),xy(58+width,58+offset),.14,18.95,"97adae")
        # Broad entrance canopy with a suspended glass edge.
        volume(box(42,75,30,8),4.54,4.98,"7a9998","b5d1ce")
        for i in range(43,73,4):
            m.line(xy(i,75),xy(i,83),.22,5,"fafaf0")
        for step in range(4):
            m.flat(box(43,79+step,29,1.1),.31-.12*step,"dfddcc" if step%2 else "efeadd")

    def auditorium(self, ring):
        """Long solid auditorium and a low, columned entrance foyer."""
        m = self.mesh
        foyer = ring[:7]+[ring[0]]
        hall = ring[6:]+[ring[0]]

        m.band(hall,-1,16,"edece4")
        m.flat(hall,16,"e8ebe6")
        m.band(foyer,-1,8,"89a6a6")
        m.flat(foyer,8,"faf9ec")
        for a,b in list(edges(foyer))[1:4]:
            length=hypot(a[0]-b[0],a[1]-b[1])
            count=max(2,round(length/3.4))
            for i in range(count):
                x,z = (a[k]+(b[k]-a[k])*i/count for k in (0,1))
                m.band(ellipse(x,z,.52,.52,6),-.5,8,"f9f5e8")
            m.line(a,b,3.4,8.1,"f7f5ed")
        for i in range(1,10):
            t=i/10
            a,b,c,d=hall
            m.line(tuple(a[k]*(1-t)+d[k]*t for k in (0,1)),
                   tuple(b[k]*(1-t)+c[k]*t for k in (0,1)),.36,16.08,"d1d9d6")

    def building(self, ring, props):
        m = self.mesh
        name = props["name"]
        if name=="總圖書館":
            return self.library()
        if name=="大禮堂":
            return self.auditorium(ring)
        library = name=="書翼"
        brick = name in ("化學館","化工館","工程一館","書翼")
        dining = name=="風雲樓"
        wall = LIBRARY_WALL if library else BRICK if brick else "e0cbb5" if dining else "f3efe5"
        levels = {"書翼":7,"工程一館":9,"化學館":6,"化工館":6,"第一綜合大樓: 行政大樓":3,
                  "教育館":3,"第四綜合大樓":3,"風雲樓":4,"水木生活中心":2}
        floors = levels.get(name,max(2,round(min(30,props["height"]*1.35)/4.2)))
        height = floors*4.2
        step = height/floors
        m.flat(ring,height,BRICK_ROOF if brick else "f7f5ed")
        m.band(ring,-1,height,wall)
        # Offset small facade elements along the outward normal of each wall.
        area = sum(x*v-u*z for (x,z),(u,v) in edges(ring))
        for (x,z),(u,v) in edges(ring):
            length = hypot(u-x,v-z)
            if length < 1:
                continue
            dx,dz = (u-x)/length,(v-z)/length
            side = 1 if area>0 else -1
            def at(t,y,out):
                return (x+t*dx+out*dz*side,y,z+t*dz-out*dx*side)
            exposure=.9-.10*side*(dz*.8-dx*.6)
            def panel(a,b,low,high,out,color):
                m.face([at(a,low,out),at(b,low,out),at(b,high,out),at(a,high,out)],color,exposure)
            # Set back the roof surface behind a raised coping and base course.
            panel(0,length,-.7,.65,.16,"b4b1a6")
            m.face([at(0,height+.7,-.65),at(length,height+.7,-.65),
                    at(length,height+.7,.2),at(0,height+.7,.2)],"fff9ea")
            panel(0,length,height-.46,height-.12,.1,"bcb7ab")
            bays = max(1,round(length/(3.8 if library else 5)))
            pitch = length/bays
            for level in range(floors):
                base = step*level
                sill = base+(.45 if library else 1)
                lintel = base+step-.6
                panel(.18,length-.18,sill,lintel,.07,
                      "8fa9ac" if brick else "90a5a3" if dining else "a3b9b8")
                panel(.18,length-.18,lintel-.52,lintel,.09,"69858a")
                if length>8:
                    m.face([at(0,sill,0),at(length,sill,0),at(length,sill,.48),at(0,sill,.48)],"fff9ed")
                    if library or dining:
                        panel(0,length,sill+.57,sill+.71,.1,"e6e6d7")
                        for i in range(bays):
                            start=(i+.55)*pitch
                            panel(start,start+.13,sill,lintel,.15,"e8ede6")
                for i in range(bays):
                    start = i*pitch
                    panel(start,start+pitch*(.09 if library else .23),sill,lintel,.12,
                          wall if brick or dining else "eae7d7")
            if library:
                for i in range(bays):
                    t = pitch*i
                    m.face([at(t,0,.13),at(t,0,.95),at(t,height,.95),at(t,height,.13)],"c8ae9c")
                panel(0,length,height-1,height+.2,.24,"fff5df")
            if dining or name=="第一綜合大樓: 行政大樓":
                for i in range(1,floors+1):
                    y=i*step
                    m.face([at(0,y,0),at(length,y,0),at(length,y,1.25),at(0,y,1.25)],"fff9e8")
                    panel(0,length,y-.54,y,1.25,"f8f2df")
        if library:
            # Roof-mounted louvres on the taller book stacks.
            for flip in (False,True):
                def point(u,v):
                    if flip:
                        u,v=v,u
                    return -54+.81*u-.586*v,-237+.586*u+.81*v
                for i in range(8):
                    u=44+i*2.9
                    m.line(point(u,6),point(u,17),2.5,height+.24,"91a8a9")
                    m.line(point(u,11),point(u,11.3),2.5,height+.28,"d2ded9")
        m.band(ring,height,height+.65,"d2b6a8" if brick else "e1dfd2")
        if name=="教育館":
            for i in range(-4,5):
                x,z=-127+i*1.8,-203+i*1.32
                m.line((x-6,z+8),(x+6,z-8),2.04,height+.4,"96b9bc")
        elif not library:
            self.rooftops(ring,height)

    def rooftops(self, ring, height):
        """Fit small utility rooms and roof lights inside the setback line."""
        m = self.mesh
        x0 = float("inf")
        z0 = float("inf")
        x1 = -float("inf")
        z1 = -float("inf")
        for p in ring:
            x0 = min(x0, p[0])
            z0 = min(z0, p[1])
            x1 = max(x1, p[0])
            z1 = max(z1, p[1])
        candidates = []
        for a,b in edges(ring):
            length = hypot(b[0]-a[0],b[1]-a[1])
            if length>8:
                candidates.append((length,(b[0]-a[0])/length,(b[1]-a[1])/length))
        if not candidates:
            return
        _,dx,dz = max(candidates)
        for cx,cz in [(.5,.32),(.4,.58),(.62,.51),(.48,.7)]:
            x = x0+(x1-x0)*cx
            z = z0+(z1-z0)*cz
            def rect(w,d):
                return [(x+u*dx-v*dz,z+u*dz+v*dx)
                        for u,v in [(-w,-d),(w,-d),(w,d),(-w,d)]]
            if not all(contains(p,ring) for p in rect(9,6)+[(x,z)]):
                continue
            pad = rect(7,4)
            m.flat([(u+1.5,v+1.1) for u,v in pad],height+.05,"deded1")
            m.band(pad,height,height+2.1,"e5e5d7")
            m.flat(pad,height+2.1,"f6f3e8")
            for i in (-4,0,4):
                u,v = x+i*dx,z+i*dz
                m.line((u-dz*2,v+dx*2),(u+dz*2,v-dx*2),2.8,height+2.15,"b4ceca")
            break

    def tree(self, x, z, radius):
        m,rng = self.mesh,self.random
        height = radius*rng.uniform(1.5,2.05)
        m.band(ellipse(x,z,.55,.55,5),-1,height*.72,"947b60")
        color = "#ecc8cb" if rng.random()<.035 else rng.choice(FOLIAGE)
        phase = rng.random()*tau
        # Local randomness keeps the previously approved planting layout fixed.
        detail = Random(round(x*301+z*107))
        def crown(cx,cz,cy,r,h,n,brightness):
            def layer(scale,y,angle):
                band=[]
                for i in range(n):
                    t=angle+i*tau/n
                    reach=r*scale*detail.uniform(.86,1.09)
                    band.append((cx+reach*cos(t),cy+h*(y+detail.uniform(-.09,.09)),cz+reach*sin(t)))
                return band
            rings=[layer(.47,-.69,phase),layer(1,-.13,phase+.28),
                   layer(.82,.52,phase),layer(.37,.91,phase+.26)]
            for level,(lo,hi) in enumerate(zip(rings,rings[1:])):
                for i in range(n):
                    j=(i+1)%n
                    angle=phase+tau*(i+.5)/n
                    shade=.76+.128*level-.115*cos(angle-.45)
                    m.face([lo[i],lo[j],hi[j]],color,shade*brightness)
                    m.face([lo[i],hi[j],hi[i]],color,(shade+.043)*brightness)
            m.face(rings[-1],color,1.115*brightness)
        crown(x,z,height*.72,radius*.89,height*.46,8,1)
        for i in range(3):
            t=phase+tau*i/3
            crown(x+radius*.56*cos(t),z+radius*.56*sin(t),height*detail.uniform(.50,.72),
                  radius*detail.uniform(.36,.49),height*.28,5,.93+.06*i)

    def lakeside(self):
        """Deck along the surveyed footbridge, plus illustrative lakeside planting."""
        m=self.mesh
        x,z=local((120.9948653,24.7934226))
        u,v=local((120.9950781,24.793557))
        length=hypot(u-x,v-z)
        dx,dz=(u-x)/length,(v-z)/length
        def along(t,offset):
            return x+dx*t-dz*offset,z+dz*t+dx*offset
        deck=[along(0,-1.65),along(length,-1.65),along(length,1.65),along(0,1.65)]
        m.band(deck,.42,1.04,"98836f")
        m.flat(deck,1.05,"e5c7a4")
        for i in range(round(length*2)):
            m.line(along(i/2,-1.6),along(i/2,1.6),.06,1.08,"b99e81")
        for side in (-1.5,1.5):
            for i in range(13):
                t=i*length/12
                m.band(ellipse(*along(t,side),.12,.12,5),.8,2.26,"795e4e")
                if i%4==0:
                    m.band(ellipse(*along(t,side),.32,.32,6),-.8,.6,"887e6c")
            for h in (1.58,2.22):
                rail=[along(t,side+k) for t,k in [(0,-.09),(length,-.09),(length,.09),(0,.09)]]
                m.band(rail,h-.12,h,"816452")
                m.flat(rail,h,"e3c198")
        # Ji-Mei pavilion. Keep its square platform parallel to the footbridge.
        origin=length+3.8
        def square(r,y):
            return [(a,y,b) for a,b in [along(origin+i,j) for i,j in
                    [(-r,-r),(r,-r),(r,r),(-r,r)]]]
        def frustum(low,high,colors):
            for j,k in enumerate((1,2,3,0)):
                m.face([low[j],low[k],high[k],high[j]],colors[j])
        deck=[(a,b) for a,_,b in square(4.1,0)]
        m.band(deck,-.7,1,"ab9277")
        m.flat(deck,1.1,"dec8a6")
        for a,_,b in square(3.18,1):
            pillar=ellipse(a,b,.27,.27,8)
            m.band(pillar,1,4.88,"7d4f36")
            m.band(ellipse(a,b,.41,.41,8),1,1.49,"aea18e")
        for y,r in [(1.55,3.35),(4.42,3.55)]:
            corners=square(r,y)
            for j,k in [(0,1),(1,2),(2,3),(3,0)]:
                if j==3 and y<2:
                    continue
                a,_,b=corners[j]
                c,_,d=corners[k]
                m.line((a,b),(c,d),.61,y,"98674a")
                m.face([(a,y,b),(a,y-.32,b),(c,y-.32,d),(c,y,d)],"724a3a")
        frustum(square(4.98,4.42),square(5.04,4.88),["9e754f","896043","755339","936d48"])
        for j in range(8):
            r=5.04*(1-j/8)
            h=4.88+3.55*(j/8)**1.28
            top=4.88+3.55*((j+1)/8)**1.28
            frustum(square(r,h),square(max(.04,r-.68),top),
                    ["d6b67f","bc935c","ac8559","e5c68e"])
            frustum(square(r,h-.08),square(r,h),["b79662","957349","916940","c6a670"])
        m.band(ellipse(*along(origin,0),.17,.17,6),8.29,8.95,"80644c")
        # Clusters of stones, reeds and shrubs follow the bank, with gaps
        # around the two bridge heads. Keep the open water free of clutter.
        rng=Random(311)
        for ring in [self.water,*self.islands]:
            for a,b in edges(ring):
                if rng.random()<.47:
                    continue
                for i in range(5):
                    f=rng.random()
                    cx=a[0]+(b[0]-a[0])*f+rng.uniform(-1.2,1.2)
                    cz=a[1]+(b[1]-a[1])*f+rng.uniform(-1.2,1.2)
                    if distance((cx,cz),((x,z),(u,v)))<3 or hypot(cx-u,cz-v)<7:
                        continue
                    r=rng.uniform(.55,1.8)
                    color=rng.choice(["a1b890","829f80","bfd09d","c8c2aa"])
                    base=ellipse(cx,cz,r,r*.81,6)
                    top=ellipse(cx-.18,cz-.16,r*.55,r*.48,6)
                    for j in range(6):
                        k=(j+1)%6
                        m.face([(base[j][0],-.8,base[j][1]),(base[k][0],-.8,base[k][1]),
                                (top[k][0],r*.46,top[k][1]),(top[j][0],r*.46,top[j][1])],
                               color,.87-.11*cos(tau*j/6))
                    m.flat(top,r*.46,color)

    def lamps(self):
        """Small pools of detail along the roads without hiding the route."""
        m=self.mesh
        used=[]
        for path,street in self.roads:
            if not street:
                continue
            for (x,z),(u,v) in zip(path,path[1:]):
                length=hypot(u-x,v-z)
                if length<24:
                    continue
                dx,dz=(u-x)/length,(v-z)/length
                for t in range(12,int(length)-6,31):
                    a,b=x+dx*t-4.55*dz,z+dz*t+4.55*dx
                    if abs(a)>190 or abs(b)>235 or self.in_lake((a,b)):
                        continue
                    if any(hypot(a-i,b-j)<21 for i,j in used):
                        continue
                    if any(contains((a,b),ring) for ring,_ in self.blocks):
                        continue
                    used.append((a,b))
                    m.band(ellipse(a,b,.14,.14,5),-.55,4.65,"637575")
                    m.band(ellipse(a,b,.34,.34,6),4.65,5.34,"fff2c7")
                    m.disc(a,b,5.36,.44,.44,"586a69",6)

    def plant(self):
        # Spatial bins keep the collision tests local to a small part of the map.
        bins = {}
        for path,street in self.roads:
            for a,b in zip(path,path[1:]):
                x,z = a
                u,v = b
                for i in range(int(min(x,u)//20)-1,int(max(x,u)//20)+2):
                    for j in range(int(min(z,v)//20)-1,int(max(z,v)//20)+2):
                        bins.setdefault((i,j),[]).append(((a,b),6 if street else 2))
        # Keep a setback for crowns, not just for tree trunks. The library
        # also has a drop-off plaza immediately in front of the curved wall.
        for ring,_ in self.blocks:
            for a,b in edges(ring):
                x,z=a
                u,v=b
                for i in range(int(min(x,u)//20)-1,int(max(x,u)//20)+2):
                    for j in range(int(min(z,v)//20)-1,int(max(z,v)//20)+2):
                        bins.setdefault((i,j),[]).append(((a,b),1.5))
        occupied = {}
        rng = self.random
        candidates = self.trees+[(rng.uniform(-320,320),rng.uniform(-400,400)) for _ in range(1850)]
        self.canopies = []
        for x,z in candidates:
            if abs(x)>320 or abs(z)>400 or self.in_lake((x,z)):
                continue
            if ((x-28)/40)**2+((z+165)/61)**2<1 or hypot(x+43,z+154)<31:
                continue
            if any(contains((x,z),r) for r,_ in self.blocks):
                continue
            i,j = x//20,z//20
            radius = rng.uniform(5.6,8.7)
            for seg,margin in bins.get((i,j),[]):
                limit = distance((x,z),seg)
                if limit<margin:
                    radius=0
                    break
                radius=min(radius,limit-margin+(.4 if margin==1.5 else 3.5))
            if radius<3.9:
                continue
            for u in (i-1,i,i+1):
                for v in (j-1,j,j+1):
                    for a,b,r in occupied.get((u,v),[]):
                        radius=min(radius,hypot(x-a,z-b)-r-2.5)
            if radius<3.9:
                continue
            occupied.setdefault((i,j),[]).append((x,z,radius))
            self.canopies.append((x,z,radius))
            self.tree(x,z,radius)

    def generate(self):
        self.landscape()
        for ring,props in self.blocks:
            self.building(ring,props)
        self.lakeside()
        self.lamps()
        self.plant()
        return self.mesh.export()


def write_page(model, stills=None):
    template = Path(__file__).with_name("preview.html").read_text("utf8")
    urls = ["data:image/png;base64,"+base64.b64encode(p.read_bytes()).decode()
            for p in (stills or [])]
    page = template.replace("MODEL_DATA",base64.b64encode(model).decode())
    page = page.replace("GROUND_PNG",base64.b64encode((OUT/"ground.png").read_bytes()).decode())
    page = page.replace("/*STILLS*/",",".join(map(json.dumps,urls)))
    (OUT/"index.html").write_text(page,"utf8")


if __name__ == "__main__":
    OUT.mkdir(parents=True,exist_ok=True)
    from daylight import bake
    campus = Campus()
    model = campus.generate()
    (OUT/"ground.png").write_bytes(bake(campus))
    (OUT/"campus.glb").write_bytes(model)
    write_page(model)
    print(OUT, len(model))
