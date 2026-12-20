"""Render preview stills without a GPU. Requires NumPy and Pillow.

This small orthographic renderer consumes the same GLB as the browser. It
allows checking the framing on systems without WebGL or a graphical session.
"""
from dataclasses import dataclass
from math import cos, sin
from pathlib import Path
import argparse
import json
import struct

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from campus import OUT, write_page


def read_model(path):
    binary = path.read_bytes()
    magic, version, size, length, chunk_type = struct.unpack_from("<4s4I", binary)
    if magic != b"glTF" or version != 2 or size != len(binary) or chunk_type != 0x4e4f534a:
        raise ValueError("Invalid glTF 2.0 container")
    description = json.loads(binary[20:20+length])
    payload_size, kind = struct.unpack_from("<II",binary,20+length)
    offset = length+28
    if kind != 0x004e4942 or payload_size+offset != size:
        raise ValueError("Incomplete binary mesh")
    positions, colors = description["accessors"]
    count = positions["count"]
    if count % 3 or colors["count"] != count or payload_size != 16*count:
        raise ValueError("Expected non-indexed campus triangles with RGBA colours")
    xyz = np.frombuffer(binary, "<f4", count*3, offset).reshape(-1,3)
    rgba = np.frombuffer(binary, np.uint8, count*4, offset+12*count).reshape(-1,3,4)
    if not np.isfinite(xyz).all():
        raise ValueError("Invalid coordinate")
    return xyz, rgba[:,0,:3]


@dataclass(frozen=True)
class View:
    x: float
    z: float
    width: float
    angle: float
    pitch: float = .78

    def project(self, points, width, height):
        """Use exactly the same axes as the mobile map camera."""
        x = points[:,0]-self.x
        y = points[:,1]
        z = points[:,2]-self.z
        scale = width/self.width
        ahead = x*sin(self.angle)+z*cos(self.angle)
        across = x*cos(self.angle)-z*sin(self.angle)
        row = ahead*sin(self.pitch)-y*cos(self.pitch)
        depth = ahead*cos(self.pitch)+y*sin(self.pitch)
        return np.column_stack((width/2+across*scale,height/2+row*scale,depth))


VIEWS = {
    "lake": View(31,41,280,.35),
    "library": View(-46,-165,149,-.28,.48),
    "campus": View(0,0,328,.2),
    "pavilion": View(-8,47,68,.23,.48)
}


def rasterize(points, colors, width, height):
    """Depth-test triangle fragments in bounded batches of screen pixels.

    Sort by bounding box area to keep the temporary fragment arrays small
    even when one triangle spans the entire screen.
    """
    triangles = points.reshape(-1,3,3)
    xy = triangles[:,:,:2]
    lower = np.maximum(0,np.floor(xy.min(axis=1))).astype(int)
    upper = np.minimum([width,height],np.ceil(xy.max(axis=1))).astype(int)
    extent = np.maximum(0,upper-lower)
    area = extent[:,0]*extent[:,1]
    order = np.argsort(area)
    order = order[area[order]>0]
    pixels = np.empty((width*height,3),dtype=np.uint8)
    pixels[:] = (206,227,188)
    depth = np.full(width*height,-np.inf,dtype=np.float32)
    cumulative = np.cumsum(area[order])
    start = 0
    while start<len(order):
        limit = (cumulative[start-1] if start else 0)+220000
        end = max(start+1,int(np.searchsorted(cumulative,limit,side="right")))
        batch = order[start:end]
        start = end
        # Generate integer pixel addresses separately for each rectangle.
        lengths = area[batch]
        indices = np.repeat(batch,lengths)
        relative = np.arange(len(indices))-np.repeat(np.cumsum(lengths)-lengths,lengths)
        cols = relative%extent[indices,0]+lower[indices,0]
        rows = relative//extent[indices,0]+lower[indices,1]
        a,b,c = triangles[indices].transpose(1,0,2)
        ab = b-a
        ac = c-a
        dx = cols+.5-a[:,0]
        dy = rows+.5-a[:,1]
        determinant = ab[:,0]*ac[:,1]-ab[:,1]*ac[:,0]
        valid = np.abs(determinant)>1e-7
        determinant[~valid] = 1
        u = (dx*ac[:,1]-dy*ac[:,0])/determinant
        v = (dy*ab[:,0]-dx*ab[:,1])/determinant
        valid &= (u>=-1e-6)&(v>=-1e-6)&(u+v<=1.000001)
        address = (rows*width+cols)[valid]
        values = (a[:,2]+u*ab[:,2]+v*ac[:,2])[valid].astype(np.float32)
        np.maximum.at(depth,address,values)
        visible = values>=depth[address]
        pixels[address[visible]] = colors[indices[valid][visible]]
    return pixels.reshape(height,width,3), depth.reshape(height,width)


def render(model, view, width, height, samples=1):
    points, colors = model
    coords = view.project(points,width*samples,height*samples)
    pixels,depth = rasterize(coords,colors,width*samples,height*samples)
    # Undo the orthographic camera projection to sample the same atlas as WebGL.
    ground=np.asarray(Image.open(OUT/"ground.png").convert("RGB"))
    rows,cols=np.indices(depth.shape,dtype=np.float32)
    units=view.width/(width*samples)
    across=(cols+.5-width*samples/2)*units
    row=(rows+.5-height*samples/2)*units
    elevation=depth*sin(view.pitch)-row*cos(view.pitch)
    visible=(elevation<-.35)&np.isfinite(depth)
    ahead=row[visible]*sin(view.pitch)+depth[visible]*cos(view.pitch)
    x=view.x+across[visible]*cos(view.angle)+ahead*sin(view.angle)
    z=view.z-across[visible]*sin(view.angle)+ahead*cos(view.angle)
    def index(v):
        return np.clip((v*2.5+1024).astype(int),0,2047)
    weight=np.clip((409.6-np.maximum(np.abs(x),np.abs(z)))/25.6,0,1)[:,None]
    # Bilinear filtering mirrors the mobile sampler at close range.
    xx=x*2.5+1023.5
    zz=z*2.5+1023.5
    i=np.clip(np.floor(xx).astype(int),0,2046)
    j=np.clip(np.floor(zz).astype(int),0,2046)
    fx=np.clip(xx-i,0,1)[:,None]
    fz=np.clip(zz-j,0,1)[:,None]
    a=ground[j,i]*(1-fx)+ground[j,i+1]*fx
    b=ground[j+1,i]*(1-fx)+ground[j+1,i+1]*fx
    pixels[visible]=(a*(1-fz)+b*fz)*weight+pixels[visible]*(1-weight)
    image=Image.fromarray(pixels)
    if samples>1:
        image = image.resize((width,height),Image.Resampling.LANCZOS)
    return image


def comparison(images, font_path):
    """Pair portrait renders with simple captions for design review."""
    margin = 32
    w,h = images[0].size
    sheet = Image.new("RGB",((w+margin)*len(images)+margin,h+146),"#f2f6ef")
    draw = ImageDraw.Draw(sheet)
    font = ImageFont.truetype(str(font_path),24)
    label = ImageFont.truetype(str(font_path),16)
    draw.text((margin,18),"NTHU Friends    /    校園漫遊",fill="#12483c",font=font)
    for index,(image,title) in enumerate(zip(images,["成功湖","旺宏館","校園全景","湖心亭"])):
        left = margin+index*(w+margin)
        mask = Image.new("L",image.size)
        ImageDraw.Draw(mask).rounded_rectangle((0,0,w-1,h-1),26,fill=255)
        sheet.paste(image,(left,70),mask)
        draw.text((left,82+h),title,font=label,fill="#12483c")
    draw.text((margin,h+112),"© OpenStreetMap contributors   ·   3D 模型示意",font=label,fill="#50786a")
    return sheet


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--width",type=int,default=390)
    parser.add_argument("--height",type=int,default=844)
    parser.add_argument("--samples",type=int,choices=(1,2,3),default=1)
    parser.add_argument("--font",type=Path,default=Path("C:/Windows/Fonts/msjhbd.ttc"))
    args = parser.parse_args()
    model = read_model(OUT/"campus.glb")
    pictures = []
    for name,view in VIEWS.items():
        picture = render(model,view,args.width,args.height,args.samples)
        picture.save(OUT/(name+".png"))
        pictures.append(picture)
    if args.font.exists():
        comparison(pictures,args.font).save(OUT/"preview.png")
    write_page((OUT/"campus.glb").read_bytes(),[OUT/(key+".png") for key in VIEWS])


if __name__ == "__main__":
    main()
