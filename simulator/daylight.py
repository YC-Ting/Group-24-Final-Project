"""Bake the campus ground in map coordinates for both preview renderers."""
from io import BytesIO
from math import hypot
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

SIZE = 2048
SCALE = 2.5


def pixel(x,z):
    return round(SIZE/2+x*SCALE),round(SIZE/2+z*SCALE)


def mask():
    return Image.new("L",(SIZE,SIZE))


def solid(image, ring, value):
    ImageDraw.Draw(image).polygon([pixel(*p) for p in ring], fill=value)


def light_map(mesh):
    """Project the solid triangles toward the SE and blur by caster height."""
    triangles=np.frombuffer(mesh.xyz,"<f4").reshape(-1,3,3)
    triangles=triangles[triangles[:,:,1].max(axis=1)>.05]
    shadow=mask()
    contact=mask()
    for target,sx,sz in [(shadow,.49,.32),(contact,0,0)]:
        draw=ImageDraw.Draw(target)
        plane=triangles[:,:,[0,2]]+triangles[:,:,1:2]*np.array([sx,sz])
        pixels=np.rint(plane*SCALE+SIZE/2).astype(np.int32)
        for triangle in pixels.reshape(-1,6).tolist():
            draw.polygon(triangle,fill=255)
    def blur(layer,r):
        return np.asarray(layer.filter(ImageFilter.GaussianBlur(r*SCALE)),dtype=np.float32)/255
    return .18*blur(shadow,.8)+.085*blur(shadow,3.2)+.13*blur(contact,2.6)


def grass(campus,random):
    # Continuous, low-contrast variation across the lawns.
    field=Image.new("RGB",(SIZE,SIZE),"#d6e5c5")
    for size,alpha in [(30,46),(95,18),(800,7)]:
        samples=random.integers(0,256,(size,size),dtype=np.uint8)
        noise=Image.fromarray(samples).resize(field.size,Image.Resampling.BICUBIC)
        patch=Image.new("RGB",field.size,"#b0cd9f")
        patch.paste("#f2efcf",(0,0,SIZE,SIZE),noise)
        field=Image.blend(field,patch,alpha/100)
    # Faint mowing stripes on the large lawn.
    lawn=mask()
    ImageDraw.Draw(lawn).ellipse((*pixel(-10,-221),*pixel(64,-110)),fill=60)
    stripes=field.copy()
    draw=ImageDraw.Draw(stripes)
    for x in range(-70,100,13):
        draw.line([pixel(x,-230),pixel(x-91,-100)],fill="#ecf1cf",width=16)
    field.paste(stripes,(0,0),lawn.filter(ImageFilter.GaussianBlur(10)))
    return field


def lake(field,campus,random):
    water=mask()
    solid(water,campus.water,255)
    for ring in campus.islands:
        solid(water,ring,0)
    # The distance to the bank controls the turquoise shallows.
    ink=ImageDraw.Draw(field)
    for ring in [campus.water,*campus.islands]:
        p=[pixel(*a) for a in ring+[ring[0]]]
        for width,color in [(13,"#bccda9"),(10,"#ede4cb"),(5,"#a7bba7")]:
            ink.line(p,color,width,joint="curve")
    shallow=Image.new("RGB",field.size,"#d1ede0")
    for radius,color in [(9,"#a4d4cc"),(38,"#95c7c6")]:
        depth=water.filter(ImageFilter.GaussianBlur(radius))
        depth=depth.point(lambda n:max(0,min(255,(n-127)*2)))
        shallow.paste(color,(0,0,SIZE,SIZE),depth)
    ripple=ImageDraw.Draw(shallow,"RGBA")
    for x,z in random.uniform([-63,-40],[166,160],(1650,2)):
        if water.getpixel(pixel(x,z)):
            width=random.uniform(.5,4)
            ripple.line([pixel(x,z),pixel(x+width,z-.32*width)],(244,255,250,int(random.integers(28,128))),1)
    field.paste(shallow,(0,0),water)


def streets(field,campus):
    draw=ImageDraw.Draw(field)
    for main,width,color in [(False,10,"#c9cdb5"),(False,7,"#f5ecda"),
                             (True,27,"#c3c8ba"),(True,24,"#fffaf0"),(True,18,"#dadbd2")]:
        for path,street in campus.roads:
            if street==main:
                points=[pixel(*p) for p in path]
                draw.line(points,fill=color,width=width,joint="curve")
                for x,z in (points[0],points[-1]):
                    r=width//2
                    draw.ellipse((x-r,z-r,x+r,z+r),fill=color)
    for path,street in campus.roads:
        if not street:
            continue
        for (x,z),(u,v) in zip(path,path[1:]):
            length=hypot(u-x,v-z)
            if length<12:
                continue
            dx,dz=(u-x)/length,(v-z)/length
            for t in range(3,int(length)-4,7):
                draw.line([pixel(x+dx*i,z+dz*i) for i in (t,t+3)],"#fffef6",2)
            if length>43 and abs(x)<210 and abs(z)<250:
                for t in range(6,12):
                    draw.line([pixel(x+dx*t-dz*i,z+dz*t+dx*i) for i in (-3,3)],"#fffef8",2)


def bake(campus):
    random=np.random.default_rng(42)
    field=grass(campus,random)
    lake(field,campus,random)
    streets(field,campus)
    field=field.filter(ImageFilter.GaussianBlur(.62))
    lighting=light_map(campus.mesh)
    rgb=np.asarray(field,dtype=np.float32)
    for channel,amount in enumerate((1.05,.91,.78)):
        rgb[:,:,channel]*=1-lighting*amount
    # A small colour table keeps the offline page light.
    image=Image.fromarray(rgb.astype(np.uint8)).quantize(220,dither=Image.Dither.NONE)
    out=BytesIO()
    image.save(out,format="PNG")
    return out.getvalue()
