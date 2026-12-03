#!/usr/bin/env python3
"""Generate shell entry points and original, multi-size Xcursor collections."""
import json
from pathlib import Path
import struct
import subprocess

ROOT=Path(__file__).resolve().parents[1]
commands={'install':'install','uninstall':'uninstall','backup':'backup','restore':'restore',
 'switch-theme':'theme','switch-wallpaper':'wallpaper','wallpaper-rotate':'rotation'}
for filename,command in commands.items():
    p=ROOT/'scripts'/(filename+'.sh')
    p.write_text('#!/usr/bin/env bash\nset -euo pipefail\nSUITE_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"\nexec python3 "$SUITE_DIR/scripts/interstellar.py" '+command+' "$@"\n')
    p.chmod(0o755)
(ROOT/'scripts/gallery.sh').write_text('#!/usr/bin/env bash\nset -euo pipefail\nSUITE_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"\nexec python3 "$SUITE_DIR/gallery/server.py" --open "$@"\n')
(ROOT/'scripts/gallery.sh').chmod(0o755)
palettes=json.loads((ROOT/'config/themes.json').read_text())
for slug,p in palettes.items():
    folder=ROOT/'assets/cursors'/('Interstellar-Cursor-'+slug)
    (folder/'cursors').mkdir(parents=True,exist_ok=True)
    color=p['secondary']
    shapes={
     'left_ptr':('M5 3L5 26L11 21L16 30L20 28L15 19L23 19Z',(5,3)),
     'crosshair':('M16 3V12 M16 20V29 M3 16H12 M20 16H29 M16 13V19 M13 16H19',(16,16)),
     'xterm':('M12 4H20 M16 4V28 M12 28H20',(16,16)),
     'hand2':('M12 17V5Q12 2 15 3Q17 3 17 6V14 M17 12Q21 10 21 15 M21 13Q25 12 25 17 M25 16Q28 16 28 20L25 29H13L5 20Q4 17 7 17L12 21Z',(14,4)),
     'watch':('M16 3A13 13 0 1 0 29 16 M16 8V17L23 20',(16,16)),
     'not-allowed':('M7 7L25 25 M16 3A13 13 0 1 0 16 29A13 13 0 1 0 16 3',(16,16)),
     'ew-resize':('M3 16H29 M3 16L9 10 M3 16L9 22 M29 16L23 10 M29 16L23 22',(16,16)),
     'ns-resize':('M16 3V29 M16 3L10 9 M16 3L22 9 M16 29L10 23 M16 29L22 23',(16,16)),
     'nwse-resize':('M5 5L27 27 M5 5V13 M5 5H13 M27 27H19 M27 27V19',(16,16)),
     'nesw-resize':('M27 5L5 27 M27 5V13 M27 5H19 M5 27H13 M5 27V19',(16,16)),
     'fleur':('M3 16H29 M16 3V29 M3 16L7 12 M3 16L7 20 M29 16L25 12 M29 16L25 20 M16 3L12 7 M16 3L20 7 M16 29L12 25 M16 29L20 25',(16,16))}
    for name,(shape,hot) in shapes.items():
        chunks=[]
        for size in (24,32,48):
            # Native vector construction; this does not alter the AI artwork.
            svg=f'<svg xmlns="http://www.w3.org/2000/svg" width="{size}" height="{size}" viewBox="0 0 32 32"><path d="{shape}" fill="'+('#080a0dcc' if name in ('left_ptr','hand2') else 'none')+f'" stroke="#050608" stroke-width="4" stroke-linejoin="round" stroke-linecap="round"/><path d="{shape}" fill="'+('#080a0dcc' if name in ('left_ptr','hand2') else 'none')+f'" stroke="{color}" stroke-width="1.5" stroke-linejoin="round" stroke-linecap="round"/></svg>'
            raw=subprocess.run(['magick','svg:-','-background','none','-depth','8','BGRA:-'],input=svg.encode(),capture_output=True,check=True).stdout
            # Xcursor pixels are premultiplied ARGB32, little endian = BGRA.
            pixels=bytearray(raw)
            for i in range(0,len(pixels),4):
                alpha=pixels[i+3]
                for ch in range(3): pixels[i+ch]=pixels[i+ch]*alpha//255
            chunks.append((size,struct.pack('<9I',36,0xfffd0002,size,1,size,size,int(hot[0]*size/32),int(hot[1]*size/32),100)+pixels))
        header=struct.pack('<4I',0x72756358,16,0x10000,len(chunks))
        offset=16+12*len(chunks)
        toc=b''
        for size,chunk in chunks:
            toc+=struct.pack('<3I',0xfffd0002,size,offset)
            offset+=len(chunk)
        (folder/'cursors'/name).write_bytes(header+toc+b''.join(chunk for _,chunk in chunks))
    aliases={'default':'left_ptr','arrow':'left_ptr','pointer':'hand2','hand1':'hand2','text':'xterm','ibeam':'xterm',
        'cross':'crosshair','wait':'watch','progress':'watch','left_ptr_watch':'watch','forbidden':'not-allowed','crossed_circle':'not-allowed',
        'size_hor':'ew-resize','sb_h_double_arrow':'ew-resize','col-resize':'ew-resize','size_ver':'ns-resize','sb_v_double_arrow':'ns-resize','row-resize':'ns-resize',
        'size_fdiag':'nwse-resize','size_bdiag':'nesw-resize','move':'fleur','all-scroll':'fleur','grab':'hand2','grabbing':'hand2',
        'top_left_corner':'nwse-resize','bottom_right_corner':'nwse-resize','top_right_corner':'nesw-resize','bottom_left_corner':'nesw-resize'}
    for alias,target in aliases.items():
        dest=folder/'cursors'/alias
        if not dest.exists(): dest.symlink_to(target)
    (folder/'index.theme').write_text('[Icon Theme]\nName=Interstellar Cursor '+p['name']+'\nComment=Original subtle orbital cursors at 24, 32, 48px\nInherits=Adwaita\n')
print('Built shell launchers and four multi-size Xcursor collections.')
