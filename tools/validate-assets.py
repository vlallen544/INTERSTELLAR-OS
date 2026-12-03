#!/usr/bin/env python3
"""Validate image decoding, native TOML, Lua syntax and Xcursor chunk bounds."""
import hashlib
import json
from pathlib import Path
import struct
import subprocess
import tomllib

ROOT=Path(__file__).resolve().parents[1]
catalog=json.loads((ROOT/'config/wallpapers.json').read_text())
assert len(catalog)==32
assert len({w['sha256'] for w in catalog})==32
for w in catalog:
    p=ROOT/w['image']
    assert hashlib.sha256(p.read_bytes()).hexdigest()==w['sha256']
    dimensions=subprocess.check_output(['magick','identify','-format','%wx%h',str(p)],text=True)
    assert dimensions=='x'.join(map(str,w['size'])),(p,dimensions)
    assert p.read_bytes()==(ROOT/w['original']).read_bytes(), 'Original movie frame must be unaltered'
    subprocess.run(['magick',str(p),'null:'],check=True)
for p in (ROOT/'themes').rglob('*.toml'):
    tomllib.loads(p.read_text())
for p in (ROOT/'themes').rglob('*.lua'):
    subprocess.run(['luac','-p',str(p)],check=True)
for p in (ROOT/'scripts').glob('*.sh'):
    subprocess.run(['bash','-n',str(p)],check=True)
for p in (ROOT/'assets/cursors').rglob('cursors/*'):
    b=p.read_bytes(); magic,header,version,count=struct.unpack_from('<4I',b)
    assert magic==0x72756358 and header==16 and count==3
    for i in range(count):
        typ,size,pos=struct.unpack_from('<3I',b,16+12*i)
        length,t,s,v,w,h,x,y,delay=struct.unpack_from('<9I',b,pos)
        assert typ==t==0xfffd0002 and size==s==w==h and length==36
        assert x<w and y<h and pos+36+4*w*h<=len(b)
print('PASS: 32 unique decoded original movie frames, unchanged archive JPEGs; all theme TOML, Lua, shell and Xcursor files valid.')
