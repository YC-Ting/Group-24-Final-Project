"""Verify the campus preview and estimate the course Python share locally.

This estimate uses the code extensions present in this repository. GitHub
Linguist on the default branch remains authoritative. The check includes
new untracked source files so it can run before staging a change.
"""
import base64
from collections import Counter
import json
import math
from pathlib import Path
import re
import struct
import subprocess

from campus import ROOT, OUT, Campus, contains, strips, edges


def git(*args):
    return subprocess.check_output(["git",*args],cwd=ROOT)


def language_totals():
    extensions = {
        ".js":"JavaScript", ".mjs":"JavaScript", ".jsx":"JavaScript",
        ".ts":"TypeScript", ".tsx":"TypeScript", ".css":"CSS",
        ".py":"Python", ".html":"HTML", ".sh":"Shell", ".ps1":"PowerShell"
    }
    sizes = Counter()
    files = git("ls-files","--cached","--others","--exclude-standard","-z")
    attrs = subprocess.check_output(
        ["git","check-attr","-z","--stdin","linguist-vendored","linguist-generated"],
        cwd=ROOT,input=files
    ).split(b"\0")
    excluded = {p for p,_,value in zip(attrs[::3],attrs[1::3],attrs[2::3])
                if value in (b"set",b"true")}
    for name in set(files.split(b"\0"))-excluded:
        if not name:
            continue
        path = ROOT/name.decode("utf8")
        language = "Dockerfile" if path.name=="Dockerfile" else extensions.get(path.suffix)
        if language and path.is_file():
            sizes[language] += len(path.read_bytes().replace(b"\r\n",b"\n"))
    return sizes


def verify_geography():
    campus = Campus()
    assert len(campus.islands)==2
    assert campus.in_lake((27,50))
    assert any(p["name"]=="總圖書館" for _,p in campus.blocks)
    for ring in [campus.water,*campus.islands]+[r for r,_ in campus.blocks]:
        area = abs(sum(x*v-z*u for (x,z),(u,v) in edges(ring)))/2
        measured = 0
        for quad in strips(ring):
            measured += abs(sum(x*v-z*u for (x,z),(u,v) in edges(quad)))/2
        assert math.isclose(area,measured,abs_tol=.01), (area,measured)
    for island in campus.islands:
        assert contains(island[0],campus.water)
    # Landscape consumes the same seeded random stream as the tree pass.
    campus.landscape()
    campus.plant()
    radii = [radius for _,_,radius in campus.canopies]
    assert sum(radii)/len(radii)>5.4, "Mean canopy should exceed the original maximum"
    for index,(x,z,radius) in enumerate(campus.canopies):
        for u,v,other in campus.canopies[:index]:
            assert math.hypot(x-u,z-v)>=radius+other+2.5-1e-6, "Crowns need breathing room"
    for x,z,radius in campus.canopies:
        assert not campus.in_lake((x,z))
        assert not any(contains((x,z),ring) for ring,_ in campus.blocks)
        assert math.hypot(x+43,z+154)>=31, "Keep the library entrance clear"
    print(f"Trees: {len(radii)}, mean crown radius: {sum(radii)/len(radii):.2f} m")


def verify_export():
    glb = (OUT/"campus.glb").read_bytes()
    magic,version,size,header,kind = struct.unpack_from("<4s4I",glb)
    assert magic==b"glTF" and version==2 and kind==0x4e4f534a
    assert size==len(glb) and header%4==0
    meta = json.loads(glb[20:20+header])
    length,chunk = struct.unpack_from("<II",glb,20+header)
    assert chunk==0x004e4942 and length+28+header==len(glb)
    vertices,colors = meta["accessors"]
    assert vertices["count"]==colors["count"]==length//16
    assert vertices["count"]%3==0
    assert colors["normalized"] and colors["type"]=="VEC4"
    assert meta["bufferViews"][1]["byteOffset"]==vertices["count"]*12
    html = (OUT/"index.html").read_text("utf8")
    payload = re.search(r'atob\("([^"]+)"\)',html)
    assert payload and base64.b64decode(payload[1])==glb
    script = html.split("<script>")[1].split("</script>")[0]
    subprocess.run(["node","--check","-"],input=script.encode(),check=True)
    print("Triangles:",vertices["count"]//3,"Static views:",html.count("data:image/png;base64,"))


if __name__=="__main__":
    verify_export()
    verify_geography()
    totals = language_totals()
    print(dict(totals))
    share = totals["Python"]/sum(totals.values())
    print(f"Estimated Python share: {share:.3%}")
    if share<=.5:
        raise SystemExit("Python share must exceed 50%")

