"""Integration tests isolate HOME and stub only external desktop APIs."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import urllib.request
import urllib.error

ROOT=Path(__file__).resolve().parents[1]
STUB='''#!/usr/bin/env python3
import json,os,pathlib,subprocess,sys
h=pathlib.Path.home(); state=h/'.local/state/omarchy'; state.mkdir(parents=True,exist_ok=True)
name=pathlib.Path(sys.argv[0]).name; a=sys.argv[1:]
with (h/'calls.log').open('a') as f: f.write(json.dumps([name,*a])+'\\n')
if name=='omarchy':
 if a==['version']: print('4.5.0-3')
 elif a[:2]==['theme','set']:
  if os.environ.get('FAIL_THEME')==a[2]: sys.exit(7)
  (state/'current').mkdir(exist_ok=True)
  (state/'current/theme.name').write_text(a[2])
  hook=h/'.config/omarchy/hooks/theme-set.d/80-interstellar'
  if hook.exists(): subprocess.run([str(hook),a[2]],check=True,timeout=4)
 elif a[:3]==['theme','bg','set']:
  link=state/'current/background'; link.unlink(missing_ok=True); link.symlink_to(a[3])
elif name=='systemctl':
 flag=h/'timer-active'
 if a[1:3]==['is-active','--quiet']: sys.exit(0 if flag.exists() else 3)
 if 'stop' in a: flag.unlink(missing_ok=True)
 if 'start' in a: flag.touch()
elif name=='gsettings' and a[0]=='get': print("'Adwaita'" if a[-1]!='cursor-size' else '24')
'''

class Lifecycle(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory(prefix='interstellar-test-')
  self.home=Path(self.tmp.name)
  (self.home/'bin').mkdir(); (self.home/'runtime').mkdir()
  for n in ('omarchy','systemctl','gsettings','hyprctl'):
   p=self.home/'bin'/n; p.write_text(STUB); p.chmod(0o755)
  self.env={**os.environ,'HOME':str(self.home),'PATH':str(self.home/'bin')+':'+os.environ['PATH'],'XDG_RUNTIME_DIR':str(self.home/'runtime')}
  current=self.home/'.local/state/omarchy/current'; current.mkdir(parents=True)
  (current/'theme.name').write_text('azure')
  old=self.home/'previous.jpg'; old.write_bytes(b'old wallpaper'); (current/'background').symlink_to(old)
  for version in ('3','4'):
   p=self.home/f'.config/gtk-{version}.0/gtk.css'; p.parent.mkdir(parents=True); p.write_text('/* existing user content */\n')
  self.cli=ROOT/'scripts/interstellar.py'
 def tearDown(self): self.tmp.cleanup()
 def call(self,*args,ok=True,env=None):
  r=subprocess.run([sys.executable,str(self.cli),*args],env=env or self.env,text=True,capture_output=True,timeout=15)
  if ok: self.assertEqual(r.returncode,0,r.stderr)
  else: self.assertNotEqual(r.returncode,0,r.stdout); return r
  return json.loads(r.stdout)
 def test_complete_lifecycle_and_synchronous_hook(self):
  original=(self.home/'.config/gtk-4.0/gtk.css').read_text()
  installed=self.call('install','--gtk-overlay')
  self.assertTrue(Path(installed['backup']).is_dir())
  for slug in ('gargantua','endurance','millers-planet','tesseract'):
   with self.subTest(theme=slug):
    result=self.call('theme',slug)
    self.assertEqual(result['theme'],slug)
    self.assertEqual(self.call('wallpaper',slug,'03')['wallpaper'],slug+'-03.jpg')
    random_choice=self.call('wallpaper',slug,'random')['wallpaper']
    self.assertNotEqual(random_choice,slug+'-03.jpg')
    self.call('rotation',slug,'on','900')
    self.assertTrue(self.call('status')['timerActive'])
    self.assertIn('OnActiveSec=900s',(self.home/'.config/systemd/user/interstellar-wallpaper.timer.d/interval.conf').read_text())
    self.call('tick')
    self.assertTrue(self.call('status')['wallpaper'].endswith('.jpg'))
  settings=self.call('status')['rotation']
  self.assertTrue(all(v['enabled'] for v in settings.values()))
  self.call('rotation','gargantua','off')
  self.assertFalse(self.call('status')['rotation']['gargantua']['enabled'])
  self.assertTrue(self.call('status')['rotation']['tesseract']['enabled'])
  self.call('wallpaper','gargantua','01',ok=False)
  self.call('rotation','tesseract','on','7',ok=False)
  self.call('wallpaper','tesseract','../../etc/passwd',ok=False)
  before=self.call('status')['nativeTheme']
  self.call('theme','gargantua',ok=False,env={**self.env,'FAIL_THEME':'interstellar-gargantua'})
  self.assertEqual(self.call('status')['nativeTheme'],before)
  self.call('install',ok=False)
  own=self.home/'.config/omarchy/themes/my-own-theme'; own.mkdir()
  (own/'keep.txt').write_text('keep me')
  result=self.call('uninstall')
  self.assertTrue(result['uninstalled'])
  self.assertEqual((self.home/'.config/gtk-4.0/gtk.css').read_text(),original)
  self.assertEqual((own/'keep.txt').read_text(),'keep me')
  self.assertFalse((self.home/'.local/share/interstellar-os').exists())
  self.assertEqual((self.home/'.local/state/omarchy/current/theme.name').read_text(),'azure')
  self.assertFalse((self.home/'timer-active').exists())
 def test_collision_is_non_destructive(self):
  p=self.home/'.config/omarchy/themes/interstellar-gargantua'; p.mkdir(parents=True)
  (p/'user-file').write_text('preserve')
  self.call('install',ok=False)
  self.assertEqual((p/'user-file').read_text(),'preserve')
  self.assertFalse((self.home/'.local/share/interstellar-os').exists())
 def test_backup_restore_exact_configs(self):
  self.call('install')
  folder=self.call('backup')['backup']
  css=self.home/'.config/gtk-3.0/gtk.css'; css.write_text('a later edit')
  self.call('restore',folder)
  self.assertEqual(css.read_text(),'a later edit')
  self.call('restore',folder,'--configs')
  self.assertEqual(css.read_text(),'/* existing user content */\n')
  self.call('restore','/etc',ok=False)
 def test_native_picker_hook_stops_rotation_on_exit(self):
  self.call('install'); self.call('theme','gargantua'); self.call('rotation','gargantua','on','1800')
  self.assertTrue(self.call('status')['timerActive'])
  subprocess.run(['omarchy','theme','set','azure'],env=self.env,check=True,capture_output=True,timeout=10)
  self.assertFalse(self.call('status')['timerActive'])
  self.assertTrue(self.call('tick')['skipped'])
 def test_gallery_api_security_and_real_commands(self):
  self.call('install')
  proc=subprocess.Popen([sys.executable,str(ROOT/'gallery/server.py')],env=self.env,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True)
  try:
   line=proc.stdout.readline().strip(); url=line.split(': ',1)[1]; base,token=url.split('/#token='); base+='/'
   def request(path,payload=None,auth=True,extra=None):
    headers={'Authorization':'Bearer '+token,'Content-Type':'application/json'} if auth else {}
    headers.update(extra or {})
    req=urllib.request.Request(base+path,data=None if payload is None else json.dumps(payload).encode(),headers=headers)
    try:
     with urllib.request.urlopen(req,timeout=15) as r: return r.status,r.read()
    except urllib.error.HTTPError as e:
     with e: return e.code,e.read()
   self.assertEqual(request('api/status',auth=False)[0],401)
   self.assertEqual(request('api/catalog',auth=False)[0],200)
   self.assertEqual(request('api/theme',{'theme':'gargantua'},extra={'Origin':'https://evil.invalid'})[0],403)
   self.assertEqual(request('api/theme',{'theme':'gargantua;touch /tmp/bad'})[0],400)
   self.assertEqual(request('api/rotation',{'theme':'gargantua','enabled':True,'interval':True})[0],400)
   result=request('api/theme',{'theme':'gargantua'})
   self.assertEqual(result[0],200,result[1])
   self.assertEqual(request('api/wallpaper',{'theme':'gargantua','wallpaper':'05'})[0],200)
   self.assertEqual(request('api/wallpaper',{'theme':'endurance','wallpaper':'01'})[0],400)
   self.assertEqual(request('assets/wallpapers/%2e%2e/%2e%2e/README.md')[0],403)
   self.assertEqual(request('api/status',extra={'Host':'evil.invalid'})[0],403)
  finally:
   proc.terminate(); proc.communicate(timeout=5)

class Assets(unittest.TestCase):
 def test_unique_catalog_and_palettes(self):
  catalog=json.loads((ROOT/'config/wallpapers.json').read_text())
  self.assertEqual(len(catalog),32)
  hashes=[]
  for entry in catalog:
   data=(ROOT/entry['image']).read_bytes()
   digest=hashlib.sha256(data).hexdigest(); hashes.append(digest)
   self.assertEqual(digest,entry['sha256'])
   self.assertTrue((ROOT/entry['thumbnail']).is_file())
   self.assertTrue((ROOT/entry['original']).is_file())
  self.assertEqual(len(set(hashes)),32)
  for slug in ('gargantua','endurance','millers-planet','tesseract'):
   self.assertEqual(sum(x['theme']==slug for x in catalog),8)

if __name__=='__main__': unittest.main()
