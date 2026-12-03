#!/usr/bin/env python3
"""Explicit live desktop QA; selects themes then restores the view. No screenshots."""
import argparse
import json
from pathlib import Path
import subprocess
import time

ROOT=Path(__file__).resolve().parents[1]
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('--confirm-desktop',action='store_true',required=True)
args=parser.parse_args()
def run(args):
    p=subprocess.run(list(map(str,args)),capture_output=True,text=True,timeout=100)
    if p.returncode: raise RuntimeError(f'{args}: {p.stderr or p.stdout}')
    return p.stdout.strip()
state=Path.home()/'.local/state/omarchy/current'
before={'theme':(state/'theme.name').read_text().strip(),'wallpaper':str((state/'background').resolve()),
    'workspace':json.loads(run(['hyprctl','-j','activeworkspace']))['name']}
monitor=json.loads(run(['hyprctl','-j','activeworkspace']))['monitor']
def focus(workspace):
    return run(['hyprctl','eval','hl.dispatch(hl.dsp.focus({ workspace = '+json.dumps(str(workspace))+' }))'])
palette=json.loads((ROOT/'config/themes.json').read_text())
results=[]
try:
    occupied=json.loads(run(['hyprctl','-j','clients']))
    occupied_names={str(c.get('workspace',{}).get('name')) for c in occupied}
    empty=next((str(n) for n in range(1,6) if str(n) not in occupied_names),None)
    if empty is None: raise RuntimeError('No empty standard workspace; refusing to capture application content.')
    focus(empty)
    for slug in ('gargantua','endurance','millers-planet','tesseract'):
        switched=json.loads(run([ROOT/'scripts/switch-theme.sh',slug]))
        run([ROOT/'scripts/switch-wallpaper.sh',slug,'01'])
        run(['hyprctl','reload'])
        time.sleep(0.8)
        errors=run(['hyprctl','configerrors'])
        if errors.strip(): raise RuntimeError(f'{slug} compositor errors: {errors}')
        actual=json.loads(run(['hyprctl','-j','getoption','decoration:rounding']))['int']
        if actual!=palette[slug]['rounding']: raise RuntimeError(f'{slug} rounding {actual} != {palette[slug]["rounding"]}')
        if (state/'theme.name').read_text().strip()!='interstellar-'+slug: raise RuntimeError('Native theme name mismatch')
        if not (state/'background').resolve().name.startswith(slug+'-'): raise RuntimeError('Wallpaper collection mismatch')
        if run(['omarchy-shell','shell','ping'])!='ok': raise RuntimeError('Native shell not responding')
        results.append({'theme':slug,'configErrors':errors,'rounding':actual,'shell':'ok','wallpaper':(state/'background').resolve().name})
        print('PASS live theme: '+slug,flush=True)
    # Exercise the real oneshot service without waiting fifteen minutes.
    run([ROOT/'scripts/wallpaper-rotate.sh','tesseract','on','900'])
    timer=run(['systemctl','--user','is-active','interstellar-wallpaper.timer'])
    if timer!='active': raise RuntimeError('Rotation timer did not start')
    old=str((state/'background').resolve())
    run(['systemctl','--user','start','interstellar-wallpaper.service'])
    new=str((state/'background').resolve())
    if old==new: raise RuntimeError('Real rotation service did not choose another wallpaper')
    run([ROOT/'scripts/wallpaper-rotate.sh','tesseract','off'])
    status=json.loads(run(['python3',ROOT/'scripts/interstellar.py','status']))
    if status['timerActive']: raise RuntimeError('Rotation timer did not stop')
    report={'checkedAt':time.strftime('%Y-%m-%d %H:%M:%S'),'themes':results,
        'rotation':{'timerStarted':True,'oneshotChangedWallpaper':True,'timerStopped':True,'wallpaperBefore':Path(old).name,'wallpaperAfter':Path(new).name},
        'lockAuthenticationTested':False,'optionalLegacyAppsTested':False}
    (ROOT/'docs/live-validation.json').write_text(json.dumps(report,indent=2)+'\n')
finally:
    try:
        run(['omarchy','theme','set',before['theme']])
        if Path(before['wallpaper']).is_file(): run(['omarchy','theme','bg','set',before['wallpaper']])
        run(['hyprctl','reload'])
    finally:
        focus(before['workspace'])
