#!/usr/bin/env python3
"""Acquire the user's requested genuine movie frames, retaining native images.

The studio owns these frames. Downloading does not grant redistribution rights.
No AI generation, retouching, recoloring or artificial 4K upscaling is applied.
"""
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import urllib.request

ROOT=Path(__file__).resolve().parents[1]
ARCHIVE=ROOT.parent/'INTERSTELLAR-OS-rejected-ai-study'
SCENE='https://www.scenestill.com/films/157336'
CAP='https://www.cap-that.com/interstellar/'
def still(n,title,description):
    return dict(sourceUrl=f'https://www.scenestill.com/storage/film-stills/full/Interstellar_screencap_{n:03}_full.jpg',
        sourcePage=SCENE+f'?still={6902+n}',source='Scene Still',title=title,description=description)
def frame(n,title,description):
    return dict(sourceUrl=f'https://s3.us-west-1.wasabisys.com/cap-that.com/movies/interstellar/images/interstellar%282014%29_{n:05}.jpg',
        sourcePage=CAP+f'?page={(n-1)//100+1}&image=interstellar%282014%29_{n:05}.jpg',source='cap-that.com',title=title,description=description)
selection={
 'gargantua':[
    still(74,'Gargantua','The glowing accretion disk and gravitational lensing around Gargantua.'),
    still(40,'The water world’s star','Miller’s Planet silhouetted against Gargantua’s luminous disk.'),
    still(73,'The slingshot','Endurance and the Rangers silhouetted before Gargantua.'),
    still(75,'Across the accretion disk','A dark planetary limb beside the turbulent black-hole disk.'),
    still(76,'Into the light','A Ranger above Gargantua’s glowing accretion disk.'),
    frame(9550,'Beyond the ring','Ranger and Endurance in the approach to Gargantua.'),
    frame(9600,'The gravity assist','Cooper and Brand in the cockpit with Gargantua through the window.'),
    frame(9825,'Separation','The spacecraft close to the intensely illuminated black-hole disk.')],
 'endurance':[
    still(26,'Endurance','The original Endurance spacecraft with its ring of habitat modules.'),
    still(25,'Docking approach','A close view of the Ranger docking with Endurance.'),
    still(27,'Leaving Earth','The spacecraft leaves Earth’s blue atmospheric limb behind.'),
    still(32,'Saturn','Endurance crosses the dark limb and rings of Saturn.'),
    still(35,'Beyond the wormhole','Endurance and its bright engines during deep-space flight.'),
    still(70,'No time for caution','The damaged Endurance rotating above the icy planet.'),
    still(71,'Docking','The Ranger maneuvers toward Endurance above the planet’s horizon.'),
    frame(9300,'Orbital architecture','The Ranger and Endurance’s original modular structure from close range.')],
 'millers-planet':[
    dict(sourceUrl='https://img.extmovie.com/files/attach/images/174/284/734/005/f655a5c06e43298f08d09aaae4b8872b.jpg',
        sourcePage='https://extmovie.com/movietalk/5734284',source='Extreme Movie / original 2014 IMAX still',title='Those aren’t mountains',description='The original Ranger spacecraft dwarfed by the immense wave on Miller’s Planet.'),
    still(41,'Surface expedition','An astronaut standing in shallow water next to the landed Ranger.'),
    still(43,'The approaching wave','The immense wave rises across the alien ocean horizon.'),
    still(44,'Across the shallows','An astronaut and the Ranger on the boundless ocean planet.'),
    frame(4800,'The endless ocean','An aerial view of the alien ocean during the descent to Miller’s Planet.'),
    frame(4900,'Final descent','The Ranger skims over the water with the wave’s immense shadow ahead.'),
    frame(4975,'On the surface','An astronaut walking through the ocean’s shallow water.'),
    frame(5125,'The rising water','An overhead view of the immense turbulent wave surrounding the landing site.')],
 'tesseract':[
    still(79,'The fifth dimension','The original Tesseract’s intersecting bookshelf corridors and timelines.'),
    still(80,'Across time','Warm bookshelf structures stretching through the Tesseract.'),
    still(81,'The bookshelf','Cooper peers through the bookshelves from inside the Tesseract.'),
    still(82,'Make them stay','Cooper suspended among the repeating dimensional bookshelf structures.'),
    still(83,'Infinite perspectives','Cooper and the luminous repeating geometry of the Tesseract.'),
    frame(10100,'Falling through time','Cooper falls through the layered architecture of the Tesseract.'),
    frame(10300,'A moment repeated','Cooper suspended between the Tesseract’s repeated geometric shelves.'),
    frame(11000,'Every moment','Cooper near the warm strands of light inside the Tesseract.')]
}

def archive_rejected():
    existing=ROOT/'config/wallpapers.json'
    if not existing.exists(): return
    catalog=json.loads(existing.read_text())
    if not any(w.get('generator') for w in catalog): return
    ARCHIVE.mkdir(exist_ok=True)
    for rel in ('assets/originals','assets/wallpapers','assets/thumbnails','config/wallpapers.json','docs/artwork-provenance.json','previews/wallpaper-contact-sheet.jpg','tools/prepare-artwork.py'):
        src=ROOT/rel; target=ARCHIVE/rel
        if src.exists():
            target.parent.mkdir(parents=True,exist_ok=True)
            if target.exists(): raise RuntimeError(f'Archive collision: {target}')
            shutil.move(str(src),str(target))
    for p in (ROOT/'tools').glob('artwork-*.json'):
        target=ARCHIVE/'tools'/p.name
        shutil.move(str(p),str(target))

def acquire(item):
    slug,n,r=item
    stem=f'{slug}-{n:02}'
    master=ROOT/'assets/originals'/slug/(stem+'.jpg')
    master.parent.mkdir(parents=True,exist_ok=True)
    if not master.exists():
        req=urllib.request.Request(r['sourceUrl'],headers={'User-Agent':'Mozilla/5.0'})
        with urllib.request.urlopen(req,timeout=45) as response:
            data=response.read(25000000)
        temp=master.with_suffix('.download.jpg'); temp.write_bytes(data)
        subprocess.run(['magick',str(temp),'null:'],check=True)
        temp.rename(master)
    image=ROOT/'assets/wallpapers'/slug/(stem+'.jpg')
    image.parent.mkdir(parents=True,exist_ok=True)
    shutil.copy2(master,image)
    thumbnail=ROOT/'assets/thumbnails'/slug/(stem+'.jpg')
    thumbnail.parent.mkdir(parents=True,exist_ok=True)
    subprocess.run(['magick',str(master),'-thumbnail','640x360','-background','#050608','-gravity','center','-extent','640x360','-quality','88',str(thumbnail)],check=True)
    size=list(map(int,subprocess.check_output(['magick','identify','-format','%w %h',str(master)],text=True).split()))
    return {**r,'theme':slug,'id':f'{n:02}','image':str(image.relative_to(ROOT)),
        'original':str(master.relative_to(ROOT)),'thumbnail':str(thumbnail.relative_to(ROOT)),
        'size':size,'nativeSize':size,'processing':'Original archive JPEG copied byte-for-byte. Only thumbnail resized. No AI or upscale.',
        'rights':'Copyright remains with the film rights holders. No redistribution license verified. Private local collection requested by the user.',
        'sha256':hashlib.sha256(image.read_bytes()).hexdigest()}

if __name__=='__main__':
    archive_rejected()
    jobs=[(slug,n,r) for slug,items in selection.items() for n,r in enumerate(items,1)]
    with ThreadPoolExecutor(max_workers=3) as pool: catalog=list(pool.map(acquire,jobs))
    assert len(catalog)==len({w['sha256'] for w in catalog})==32
    (ROOT/'config/wallpapers.json').write_text(json.dumps(catalog,indent=2)+'\n')
    (ROOT/'docs/artwork-provenance.json').write_text(json.dumps(catalog,indent=2)+'\n')
    print('Replaced the active collections with 32 genuine movie frames; native resolutions preserved.')
