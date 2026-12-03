#!/usr/bin/env python3
"""Interstellar OS. Thin, reversible integration with Omarchy's own manager."""
import argparse
import contextlib
import fcntl
import json
import os
from pathlib import Path
import random
import shutil
import subprocess
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parents[1]
HOME = Path.home()
# Omarchy 4.5 itself uses these HOME-relative locations.
CONFIG = HOME/'.config'
OM_STATE = HOME/'.local/state/omarchy'
DATA = HOME/'.local/share/interstellar-os'
STATE = HOME/'.local/state/interstellar-os'
OWNER = 'interstellar-os-v1'
SLUGS = ('gargantua','endurance','millers-planet','tesseract')
INTERVALS = (900,1800,3600,21600,86400)

class SuiteError(Exception):
    pass

def run(args, **kwargs):
    result = subprocess.run([str(x) for x in args], text=True, capture_output=True, **kwargs)
    if result.returncode:
        raise SuiteError(f'{args[0]} failed ({result.returncode}): {(result.stderr or result.stdout).strip()[:1500]}')
    if result.stderr.strip():
        print(result.stderr.strip(),file=sys.stderr)
    return result.stdout.strip()

def atomic_json(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, name = tempfile.mkstemp(dir=path.parent, prefix='.'+path.name)
    try:
        with os.fdopen(fd,'w') as f:
            json.dump(value,f,indent=2)
            f.write('\n')
            f.flush()
            os.fsync(f.fileno())
        os.replace(name,path)
    finally:
        if os.path.exists(name): os.unlink(name)

def read_json(path, default=None):
    try:
        return json.loads(Path(path).read_text())
    except FileNotFoundError:
        return default
    except (ValueError, OSError) as e:
        raise SuiteError(f'Cannot read {path}: {e}. Preserve this file and restore its backup.') from e

@contextlib.contextmanager
def locked(blocking=True):
    STATE.mkdir(parents=True, exist_ok=True)
    with (STATE/'suite.lock').open('a') as f:
        try:
            fcntl.flock(f,fcntl.LOCK_EX | (0 if blocking else fcntl.LOCK_NB))
        except BlockingIOError:
            yield False
            return
        yield True

def slug_check(slug):
    if slug not in SLUGS: raise SuiteError('Unknown environment. Choose: '+', '.join(SLUGS))
    return slug

def native(slug):
    return 'interstellar-'+slug_check(slug)

def current_native():
    try: return (OM_STATE/'current/theme.name').read_text().strip()
    except FileNotFoundError: return ''

def current_slug():
    n = current_native()
    return n[13:] if n.startswith('interstellar-') and n[13:] in SLUGS else None

def current_background():
    p = OM_STATE/'current/background'
    return str(p.resolve()) if p.is_file() else None

def options():
    value = read_json(STATE/'wallpaper-settings.json',read_json(ROOT/'config/wallpaper-settings.json'))
    if not isinstance(value,dict): raise SuiteError('Invalid wallpaper settings object.')
    for s in SLUGS:
        opt=value.get(s,{})
        if not isinstance(opt.get('enabled'),bool) or opt.get('interval') not in INTERVALS:
            raise SuiteError(f'Invalid rotation settings for {s}.')
    return value

def wallpaper_files(slug):
    slug_check(slug)
    files=sorted((ROOT/'assets/wallpapers'/slug).glob(slug+'-??.jpg'))
    return [p for p in files if p.is_file()]

def owned(path):
    return (Path(path)/'.interstellar-owned').is_file() and (Path(path)/'.interstellar-owned').read_text().strip()==OWNER

def require_installed():
    if not owned(DATA): raise SuiteError('Install first: ./scripts/install.sh')
    if not shutil.which('omarchy'): raise SuiteError('Omarchy CLI is unavailable.')

def backup(reason='manual'):
    STATE.mkdir(parents=True,exist_ok=True)
    dest=STATE/'backups'/time.strftime('%Y%m%d-%H%M%S')
    dest=dest.with_name(dest.name+'-'+str(time.time_ns()%1000000))
    dest.mkdir(parents=True)
    cfg=['hypr','alacritty','kitty','ghostty','foot','gtk-3.0','gtk-4.0','btop','helix',
         'omarchy/shell.json','omarchy/shell.toml','starship.toml']
    for rel in cfg:
        src=CONFIG/rel
        if not src.exists() and not src.is_symlink(): continue
        target=dest/'config'/rel
        target.parent.mkdir(parents=True,exist_ok=True)
        if src.is_dir(): shutil.copytree(src,target,symlinks=True)
        else: shutil.copy2(src,target,follow_symlinks=False)
    # Preserve the old theme's data as well as its name: a later theme update
    # cannot make the installation recovery point disappear.
    if (OM_STATE/'current').exists():
        shutil.copytree(OM_STATE/'current',dest/'omarchy-current',symlinks=True)
    settings={}
    if shutil.which('gsettings'):
        for key in ('color-scheme','gtk-theme','icon-theme','cursor-theme','cursor-size'):
            try: settings[key]=run(['gsettings','get','org.gnome.desktop.interface',key])
            except SuiteError: pass
    atomic_json(dest/'manifest.json',{'schema':1,'reason':reason,'theme':current_native(),
        'wallpaper':current_background(),'settings':settings,'created':time.time()})
    return dest

def set_wallpaper(slug, selection='random'):
    # Serialize against Omarchy's own picker too, not just our entry points.
    lock=Path(os.environ.get('XDG_RUNTIME_DIR','/tmp'))/'omarchy-theme-set.lock'
    with lock.open('a') as f:
        fcntl.flock(f,fcntl.LOCK_EX)
        return _set_wallpaper(slug,selection)

def _set_wallpaper(slug, selection='random'):
    require_installed()
    slug_check(slug)
    if current_slug()!=slug:
        raise SuiteError(f'{slug} is not active. Switch themes first; collections are never mixed.')
    files=wallpaper_files(slug)
    if not files: raise SuiteError(f'No wallpaper images found for {slug}. Run tools/prepare-movie-wallpapers.py in the source package.')
    if selection=='random':
        candidates=[p for p in files if str(p.resolve())!=current_background()] or files
        chosen=random.choice(candidates)
    else:
        if not selection.isdecimal() or not 1<=int(selection)<=99:
            raise SuiteError('Wallpaper must be a two-digit number or random.')
        chosen=ROOT/'assets/wallpapers'/slug/f'{slug}-{int(selection):02}.jpg'
        if chosen not in files: raise SuiteError(f'Wallpaper {selection} does not exist in {slug}.')
    # The native API updates both the background symlink and running shell.
    run(['omarchy','theme','bg','set',chosen])
    (OM_STATE/'theme-backgrounds').mkdir(parents=True,exist_ok=True)
    (OM_STATE/'theme-backgrounds'/native(slug)).write_text(str(chosen.resolve())+'\n')
    history=read_json(STATE/'history.json',{})
    history[slug]={'wallpaper':chosen.name,'changed':time.time()}
    atomic_json(STATE/'history.json',history)
    return {'theme':slug,'wallpaper':chosen.name}

def sync_timer():
    """One sleeping systemd timer. No wallpaper daemon or metric polling."""
    timer='interstellar-wallpaper.timer'
    if not shutil.which('systemctl'): return {'timer':'unavailable'}
    active=current_slug()
    selected=options().get(active,{}) if active else {}
    # Do not fail theme application on an unavailable user service manager.
    try:
        run(['systemctl','--user','stop',timer])
    except SuiteError as e:
        print(f'Rotation service unavailable: {e}',file=sys.stderr)
        return {'timer':'unavailable'}
    if not selected.get('enabled'): return {'timer':'disabled'}
    directory=CONFIG/'systemd/user/interstellar-wallpaper.timer.d'
    directory.mkdir(parents=True,exist_ok=True)
    (directory/'interval.conf').write_text('[Timer]\nOnActiveSec=\nOnUnitActiveSec=\nOnActiveSec='+str(selected['interval'])+'s\nOnUnitActiveSec='+str(selected['interval'])+'s\n')
    run(['systemctl','--user','daemon-reload'])
    run(['systemctl','--user','start',timer])
    return {'timer':'enabled','theme':active,'interval':selected['interval']}

def hook():
    require_installed()
    # Query actual current theme: Omarchy may invoke hooks asynchronously.
    active=current_slug()
    marker=STATE/'gtk-overlay-enabled'
    if marker.exists():
        target=DATA/'gtk-active.css'
        target.write_text((ROOT/'themes'/native(active)/'gtk.css').read_text() if active else '/* Interstellar inactive. */\n')
    return sync_timer()

def switch_theme(slug):
    require_installed()
    name=native(slug)
    if not owned(CONFIG/'omarchy/themes'/name):
        raise SuiteError(f'Theme is not installed or is unowned: {name}')
    recovery=backup('switch-to-'+slug)
    previous=current_native()
    if previous==name:
        return {'theme':slug,'backup':str(recovery),'unchanged':True,**hook()}
    try:
        run(['omarchy','theme','set',name])
        if current_native()!=name: raise SuiteError('Omarchy did not activate the requested theme.')
        # The native command invokes the hook asynchronously. Do not wait for
        # the hook while holding suite.lock; synchronize here and let it rerun.
        result=hook()
    except Exception:
        if previous:
            try: run(['omarchy','theme','set',previous])
            except SuiteError as e: print(f'Rollback needs attention: {e}',file=sys.stderr)
        raise
    return {'theme':slug,'backup':str(recovery),**result}

def rotation(slug, enabled, interval=None):
    require_installed()
    slug_check(slug)
    if interval is not None and interval not in INTERVALS:
        raise SuiteError('Allowed intervals in seconds: '+', '.join(map(str,INTERVALS)))
    opts=options()
    opts[slug]['enabled']=bool(enabled)
    if interval is not None: opts[slug]['interval']=interval
    atomic_json(STATE/'wallpaper-settings.json',opts)
    result=sync_timer()
    return {'settings':opts[slug],**result}

def tick():
    active=current_slug()
    if active and options()[active]['enabled']:
        # Recheck immediately before apply; both suite entry points serialize
        # via flock. Omarchy's own picker is serialized by its native lock.
        return set_wallpaper(active,'random')
    return {'skipped':True}

def install(gtk_overlay=False):
    if DATA==ROOT: raise SuiteError('Already running from the installed package.')
    if not shutil.which('omarchy'): raise SuiteError('Omarchy is required. No packages are installed automatically.')
    os_release=Path('/etc/os-release').read_text()
    if not any(x in os_release for x in ('ID=omarchy','ID=arch','ID_LIKE=arch','ID_LIKE="arch"')):
        raise SuiteError('This package targets Omarchy on Arch Linux.')
    version=run(['omarchy','version'])
    if not version.startswith('4.'):
        raise SuiteError(f'Omarchy {version} is not validated. This edition targets the Lua/Quickshell architecture in Omarchy 4.x.')
    paths=[DATA,CONFIG/'omarchy/hooks/theme-set.d/80-interstellar',
        CONFIG/'omarchy/hooks/post-boot.d/80-interstellar',
        CONFIG/'systemd/user/interstellar-wallpaper.service',CONFIG/'systemd/user/interstellar-wallpaper.timer',
        HOME/'.local/share/applications/interstellar-os.desktop']
    paths += [CONFIG/'omarchy/themes'/native(s) for s in SLUGS]
    paths += [HOME/'.local/share/icons'/('Interstellar-'+s) for s in SLUGS]
    paths += [HOME/'.local/share/icons'/('Interstellar-Cursor-'+s) for s in SLUGS]
    for path in paths:
        if path.exists() or path.is_symlink():
            raise SuiteError(f'Installation would overwrite {path}. Uninstall the existing suite or move this file first.')
    for s in SLUGS:
        if len(wallpaper_files(s))<8: raise SuiteError(f'{s} needs 8 real wallpapers before installation.')
    recovery=backup('before-install')
    installed=[]
    try:
        DATA.parent.mkdir(parents=True,exist_ok=True)
        DATA.mkdir()
        installed.append(DATA)
        (DATA/'.interstellar-owned').write_text(OWNER+'\n')
        for rel in ['assets','themes','scripts','config','gallery','integrations','docs','previews']:
            if (ROOT/rel).exists(): shutil.copytree(ROOT/rel,DATA/rel,symlinks=True)
        shutil.copy2(ROOT/'README.md',DATA/'README.md')
        shutil.copy2(ROOT/'LICENSE',DATA/'LICENSE')
        for s in SLUGS:
            dest=CONFIG/'omarchy/themes'/native(s)
            dest.parent.mkdir(parents=True,exist_ok=True)
            shutil.copytree(DATA/'themes'/native(s),dest,symlinks=True)
            installed.append(dest)
            (dest/'.interstellar-owned').write_text(OWNER+'\n')
            background=dest/'backgrounds'
            if background.is_symlink(): background.unlink()
            elif background.exists(): raise SuiteError(f'Unexpected backgrounds directory: {background}')
            background.symlink_to(DATA/'assets/wallpapers'/s,target_is_directory=True)
            for category,name in [('icons','Interstellar-'+s),('cursors','Interstellar-Cursor-'+s)]:
                src=DATA/'assets'/category/name
                if src.exists():
                    target=HOME/'.local/share/icons'/name
                    shutil.copytree(src,target,symlinks=True)
                    (target/'.interstellar-owned').write_text(OWNER+'\n')
                    installed.append(target)
        # Fixed suite-owned hooks coexist with all existing user hooks.
        for rel in ['theme-set.d/80-interstellar','post-boot.d/80-interstellar']:
            target=CONFIG/'omarchy/hooks'/rel
            target.parent.mkdir(parents=True,exist_ok=True)
            target.write_text('#!/bin/bash\n# '+OWNER+'\nexec python3 '+sh_quote(str(DATA/'scripts/interstellar.py'))+' hook\n')
            target.chmod(0o755)
            installed.append(target)
        units=CONFIG/'systemd/user'
        units.mkdir(parents=True,exist_ok=True)
        service=units/'interstellar-wallpaper.service'
        # systemd ExecStart is not a shell command. Quote as systemd syntax.
        service.write_text('# '+OWNER+'\n[Unit]\nDescription=Interstellar OS wallpaper rotation (native Omarchy API)\nAfter=graphical-session.target\n[Service]\nType=oneshot\nExecStart=/usr/bin/python3 "'+str(DATA/'scripts/interstellar.py').replace('%','%%').replace('"','\\"')+'" tick\n')
        timer=units/'interstellar-wallpaper.timer'
        timer.write_text('# '+OWNER+'\n[Unit]\nDescription=Interstellar OS wallpaper rotation\nPartOf=graphical-session.target\n[Timer]\nOnActiveSec=30min\nOnUnitActiveSec=30min\nAccuracySec=1s\nUnit=interstellar-wallpaper.service\n')
        installed.extend([service,timer])
        launcher=HOME/'.local/share/applications/interstellar-os.desktop'
        launcher.parent.mkdir(parents=True,exist_ok=True)
        launcher.write_text('# '+OWNER+'\n[Desktop Entry]\nType=Application\nName=Interstellar OS\nComment=Explore four cinematic environments\nExec=/usr/bin/python3 "'+str(DATA/'gallery/server.py').replace('%','%%').replace('"','\\"')+'" --open\nIcon='+str(DATA/'assets/icons/Interstellar-gargantua/scalable/apps/interstellar-os.svg')+'\nTerminal=false\nCategories=Utility;Settings;\n')
        installed.append(launcher)
        if gtk_overlay:
            # Explicit opt-in only. Append named colors rather than replacing
            # existing user CSS; remove precisely the owned import on uninstall.
            (DATA/'gtk-active.css').write_text('/* Interstellar inactive. */\n')
            for v in ('3','4'):
                css=CONFIG/('gtk-'+v+'.0')/'gtk.css'
                css.parent.mkdir(parents=True,exist_ok=True)
                with css.open('a') as f: f.write('\n/* '+OWNER+' */\n@import url("'+(DATA/'gtk-active.css').as_uri()+'");\n')
            (STATE/'gtk-overlay-enabled').touch()
        atomic_json(STATE/'installation.json',{'schema':1,'owner':OWNER,'root':str(DATA),
            'version':version,'backup':str(recovery),'paths':[str(p) for p in installed],'gtkOverlay':gtk_overlay})
        atomic_json(STATE/'wallpaper-settings.json',read_json(ROOT/'config/wallpaper-settings.json'))
        if shutil.which('systemctl'):
            try: run(['systemctl','--user','daemon-reload'])
            except SuiteError as e: print(f'Rotation not available in this session: {e}',file=sys.stderr)
    except Exception:
        # Keep recovery data for failures, clean only paths created by this run.
        for p in reversed(installed):
            if p.is_dir() and not p.is_symlink(): shutil.rmtree(p)
            elif p.exists() or p.is_symlink(): p.unlink()
        if gtk_overlay: remove_gtk_imports()
        raise
    return {'installed':str(DATA),'version':version,'backup':str(recovery),
        'next':'./scripts/switch-theme.sh gargantua'}

def sh_quote(value):
    import shlex
    return shlex.quote(value)

def remove_gtk_imports():
    for v in ('3','4'):
        css=CONFIG/('gtk-'+v+'.0')/'gtk.css'
        if css.is_file():
            block='\n/* '+OWNER+' */\n@import url("'+(DATA/'gtk-active.css').as_uri()+'");\n'
            css.write_text(css.read_text().replace(block,''))
    (STATE/'gtk-overlay-enabled').unlink(missing_ok=True)

def restore(path=None, configs=False):
    install_info=read_json(STATE/'installation.json',{})
    if path is None: path=install_info.get('backup')
    if not path: raise SuiteError('No recovery point. Supply the backup directory.')
    folder=Path(path).expanduser().resolve()
    allowed=(STATE/'backups').resolve()
    if allowed not in folder.parents: raise SuiteError('Restore point must be inside the suite backups directory.')
    meta=read_json(folder/'manifest.json')
    if not meta or meta.get('schema')!=1: raise SuiteError('Invalid recovery point.')
    # Keep a second checkpoint before any requested restore.
    recovery=backup('before-restore')
    theme=meta.get('theme')
    if not theme: raise SuiteError('Recovery point has no previous theme name.')
    run(['omarchy','theme','set',theme])
    old_wall=meta.get('wallpaper')
    saved_background=folder/'omarchy-current/theme/backgrounds'
    if old_wall and not Path(old_wall).is_file():
        candidate=saved_background/Path(old_wall).name
        if candidate.is_file(): old_wall=str(candidate)
    if old_wall and Path(old_wall).is_file(): run(['omarchy','theme','bg','set',old_wall])
    # Default restore uses native theme application. Exact config replacement
    # is a separate explicit opt-in; it never discards intervening edits silently.
    if configs:
        source=folder/'config'
        for p in source.rglob('*'):
            target=CONFIG/p.relative_to(source)
            if p.is_symlink():
                if target.exists() or target.is_symlink(): target.unlink()
                target.parent.mkdir(parents=True,exist_ok=True)
                target.symlink_to(os.readlink(p))
            elif p.is_dir(): target.mkdir(parents=True,exist_ok=True)
            else:
                target.parent.mkdir(parents=True,exist_ok=True)
                shutil.copy2(p,target)
        if shutil.which('hyprctl'): run(['hyprctl','reload'])
    for key,val in meta.get('settings',{}).items():
        if key in ('color-scheme','gtk-theme','icon-theme','cursor-theme','cursor-size'):
            try: run(['gsettings','set','org.gnome.desktop.interface',key,val])
            except SuiteError as e: print(e,file=sys.stderr)
    # Never resurrect a wallpaper timer after restoring an unrelated theme.
    if owned(DATA): hook()
    return {'restored':theme,'backup':str(recovery),'configs':configs}

def uninstall():
    require_installed()
    meta=read_json(STATE/'installation.json')
    if not meta or meta.get('owner')!=OWNER or meta.get('root')!=str(DATA):
        raise SuiteError('Missing or invalid installation manifest. Nothing removed.')
    recovery=backup('before-uninstall')
    if current_slug(): restore(meta['backup'])
    # Do not delete a running theme if the native restore did not succeed.
    if current_slug(): raise SuiteError('Switch to a non-Interstellar theme before uninstalling.')
    if shutil.which('systemctl'):
        for unit in ('interstellar-wallpaper.timer','interstellar-wallpaper.service'):
            subprocess.run(['systemctl','--user','stop',unit],capture_output=True)
    remove_gtk_imports()
    fixed={DATA, CONFIG/'omarchy/hooks/theme-set.d/80-interstellar',CONFIG/'omarchy/hooks/post-boot.d/80-interstellar',
        CONFIG/'systemd/user/interstellar-wallpaper.service',CONFIG/'systemd/user/interstellar-wallpaper.timer',
        HOME/'.local/share/applications/interstellar-os.desktop'}
    fixed|={CONFIG/'omarchy/themes'/native(s) for s in SLUGS}
    fixed|={HOME/'.local/share/icons'/(prefix+s) for s in SLUGS for prefix in ('Interstellar-','Interstellar-Cursor-')}
    for raw in reversed(meta['paths']):
        p=Path(raw)
        if p not in fixed: raise SuiteError(f'Unexpected manifest path: {p}')
        if p.is_dir():
            if not owned(p): raise SuiteError(f'Ownership marker missing: {p}. Kept for inspection.')
            shutil.rmtree(p)
        elif p.is_file():
            text=p.read_text()
            if OWNER not in text:
                raise SuiteError(f'Unrecognized file kept: {p}')
            p.unlink()
    override=CONFIG/'systemd/user/interstellar-wallpaper.timer.d/interval.conf'
    override.unlink(missing_ok=True)
    if shutil.which('systemctl'):
        subprocess.run(['systemctl','--user','daemon-reload'],capture_output=True)
    (STATE/'installation.json').unlink(missing_ok=True)
    return {'uninstalled':True,'backupsRetained':str(STATE/'backups'),'checkpoint':str(recovery)}

def status():
    opts=options()
    active=current_slug()
    timer=False
    if shutil.which('systemctl'):
        timer=subprocess.run(['systemctl','--user','is-active','--quiet','interstellar-wallpaper.timer'],capture_output=True).returncode==0
    return {'theme':active,'nativeTheme':current_native(),'wallpaper':current_background(),
        'rotation':opts,'timerActive':timer,'installed':owned(DATA),'history':read_json(STATE/'history.json',{})}

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    sub=parser.add_subparsers(dest='command',required=True)
    p=sub.add_parser('install'); p.add_argument('--gtk-overlay',action='store_true')
    p=sub.add_parser('theme'); p.add_argument('slug',choices=SLUGS)
    p=sub.add_parser('wallpaper'); p.add_argument('slug',choices=SLUGS); p.add_argument('selection',nargs='?',default='random')
    p=sub.add_parser('rotation'); p.add_argument('slug',choices=SLUGS); p.add_argument('mode',choices=['on','off']); p.add_argument('interval',type=int,nargs='?')
    for name in ('hook','tick','backup','status','uninstall'): sub.add_parser(name)
    p=sub.add_parser('restore'); p.add_argument('path',nargs='?'); p.add_argument('--configs',action='store_true')
    args=parser.parse_args()
    try:
        # A synchronous native theme command may invoke this hook while the
        # parent suite process owns the lock. It synchronizes explicitly after
        # returning, so this hook must defer rather than block its own parent.
        with locked(blocking=args.command!='hook') as acquired:
            if not acquired:
                print(json.dumps({'deferred':True}))
                return 0
            c=args.command
            if c=='install': result=install(args.gtk_overlay)
            elif c=='theme': result=switch_theme(args.slug)
            elif c=='wallpaper': result=set_wallpaper(args.slug,args.selection)
            elif c=='rotation': result=rotation(args.slug,args.mode=='on',args.interval)
            elif c=='hook': result=hook()
            elif c=='tick': result=tick()
            elif c=='status': result=status()
            elif c=='backup': result={'backup':str(backup())}
            elif c=='restore': result=restore(args.path,args.configs)
            elif c=='uninstall': result=uninstall()
            print(json.dumps(result,indent=2))
    except (SuiteError,OSError,ValueError) as e:
        print(f'Interstellar OS: {e}',file=sys.stderr)
        return 1
    return 0

if __name__=='__main__': sys.exit(main())
