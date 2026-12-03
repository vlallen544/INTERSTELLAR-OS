#!/usr/bin/env python3
"""Deterministically build Omarchy palettes and code-native vector assets."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PALETTES = {
 'gargantua': ['GARGANTUA','Event horizon / 01','#050608','#10131B','#151E2B','#D98A45','#F0B875','#50677D','#E7E5E0','#737C89','#34313A',16,6,12],
 'endurance': ['ENDURANCE','Orbital operations / 02','#0A1019','#121E2B','#1A2938','#537D9C','#8BAFC7','#D59B60','#DCE6EC','#8796A2','#34495B',3,5,10],
 'millers-planet': ["MILLER’S PLANET",'Surface expedition / 03','#071722','#123747','#194758','#27657A','#A8B9BC','#D1C6A6','#E3EBEA','#829BA4','#315564',14,7,14],
 'tesseract': ['TESSERACT','Beyond the dimensions / 04','#08080D','#171525','#242039','#51456F','#D5A36A','#BFA77C','#E9E0D4','#94889D','#40354E',6,6,12]
}
manifest = {}
for slug, vals in PALETTES.items():
    keys = ['name','tagline','background','background-alt','surface','primary','secondary','accent','foreground','muted','border','rounding','gaps-in','gaps-out']
    p = dict(zip(keys, vals))
    p['slug'], p['native'] = slug, 'interstellar-' + slug
    manifest[slug] = p
    d = ROOT/'themes'/p['native']
    d.mkdir(parents=True, exist_ok=True)
    bg, alt, surface, primary, secondary, accent, fg, muted, border = vals[2:11]
    # Semantic colors intentionally keep warnings/errors distinguishable.
    c = dict(mode='dark', background=bg, dark_background=bg, darker_background=bg,
        lighter_background=alt, foreground=fg, dark_foreground=muted,
        light_foreground=fg, bright_foreground=fg, accent=primary,
        selection=surface, muted=muted, red='#E59B91', yellow='#E6CA91', orange='#D98A45',
        green='#A0C3A1', cyan='#90C5CC', blue=secondary if slug=='endurance' else '#98B6D3',
        magenta='#C0AAC8', brown='#9F8370', hyprland_active_border=primary,
        hyprland_inactive_border=border)
    for k in ['red','yellow','green','cyan','blue','magenta']:
        c['bright_'+k] = c[k]
    (d/'colors.toml').write_text(''.join(f'{k} = "{v}"\n' for k,v in c.items()))
    rgba = lambda v, a='ff': 'rgba('+v[1:]+a+')'
    (d/'hyprland.lua').write_text(f'''-- Interstellar OS: appearance only. User bindings and layout are preserved.
local active = {{ colors = {{ "{rgba(primary)}", "{rgba(secondary,'cc')}" }}, angle = 45 }}
local inactive = "{rgba(border,'bb')}"
hl.config({{
  general = {{ gaps_in = {p['gaps-in']}, gaps_out = {p['gaps-out']}, border_size = 1,
    col = {{ active_border = active, inactive_border = inactive }} }},
  decoration = {{ rounding = {p['rounding']},
    shadow = {{ enabled = true, range = 12, render_power = 3, color = "{rgba(primary,'18')}" }},
    blur = {{ enabled = true, size = 3, passes = 1, vibrancy = 0.08 }} }},
  group = {{ col = {{ border_active = active, border_inactive = inactive }} }},
}})
-- Short fades use Omarchy's existing curves and honor its animations toggle.
hl.animation({{ leaf = "border", enabled = true, speed = 2, bezier = "easeOutQuint" }})
hl.animation({{ leaf = "fade", enabled = true, speed = 2, bezier = "quick" }})
''')
    # Copy the installed schema, substituting palette references, to keep all
    # surface roles aligned with the actual 4.5 shell rather than guessing keys.
    template = Path('/usr/share/omarchy/default/themed/shell.toml.tpl')
    text = template.read_text()
    import re
    replacements = {'background':bg,'foreground':fg,'red':c['red'],'accent':primary,
        'shell_gradient hyprland_active_border accent':rgba(primary),
        'shell_gradient hyprland_active_border foreground':rgba(secondary),
        'mix foreground background 34%':muted}
    text = re.sub(r'\{\{\s*(.*?)\s*\}\}', lambda m: replacements[m[1].strip()], text)
    # Fine-tune surface depth and selected rows per environment.
    text = text.replace('background-alpha = 1.0', 'background-alpha = 0.94')
    text = text.replace('background-alpha = 0.95', 'background-alpha = 0.96')
    text = text.replace('size-horizontal  = 26', 'size-horizontal  = '+str(30 if slug=='endurance' else 28))
    text = text.replace('selected-text             = "'+primary+'"', 'selected-text             = "'+secondary+'"')
    (d/'shell.toml').write_text(text)
    # Terminal files are provided explicitly as well as colors.toml, and never
    # include shell/command changes. Existing font selection is respected.
    normal = [bg,c['red'],c['green'],c['yellow'],c['blue'],c['magenta'],c['cyan'],fg]
    bright = [muted,c['red'],c['green'],c['yellow'],c['blue'],c['magenta'],c['cyan'],'#F5F2EE']
    (d/'kitty.conf').write_text(f'background {bg}\nforeground {fg}\ncursor {secondary}\ncursor_text_color {bg}\nselection_background {surface}\nselection_foreground {fg}\n'+''.join(f'color{i} {v}\n' for i,v in enumerate(normal+bright)))
    (d/'ghostty.conf').write_text(f'background = {bg}\nforeground = {fg}\ncursor-color = {secondary}\nselection-background = {surface}\nselection-foreground = {fg}\n'+''.join(f'palette = {i}={v}\n' for i,v in enumerate(normal+bright)))
    names=['black','red','green','yellow','blue','magenta','cyan','white']
    (d/'alacritty.toml').write_text(f'[colors.primary]\nbackground = "{bg}"\nforeground = "{fg}"\n[colors.cursor]\ntext = "{bg}"\ncursor = "{secondary}"\n[colors.selection]\nbackground = "{surface}"\ntext = "{fg}"\n[colors.normal]\n'+''.join(f'{k} = "{v}"\n' for k,v in zip(names,normal))+'[colors.bright]\n'+''.join(f'{k} = "{v}"\n' for k,v in zip(names,bright)))
    (d/'foot.ini').write_text(f'[colors]\nbackground={bg[1:]}\nforeground={fg[1:]}\nselection-background={surface[1:]}\nselection-foreground={fg[1:]}\n'+''.join(f'regular{i}={v[1:]}\n' for i,v in enumerate(normal))+''.join(f'bright{i}={v[1:]}\n' for i,v in enumerate(bright)))
    (d/'icons.theme').write_text('Interstellar-'+slug+'\n')
    (d/'chromium.theme').write_text(','.join(str(int(primary[i:i+2],16)) for i in (1,3,5))+'\n')
    gtk = f'''/* Interstellar OS — optional GTK 3/4 named-color overlay. */
@define-color accent_color {secondary};
@define-color accent_bg_color {primary};
@define-color accent_fg_color {fg};
@define-color window_bg_color {bg};
@define-color window_fg_color {fg};
@define-color view_bg_color {alt};
@define-color view_fg_color {fg};
@define-color headerbar_bg_color {alt};
@define-color headerbar_fg_color {fg};
@define-color popover_bg_color {surface};
@define-color popover_fg_color {fg};
@define-color card_bg_color {surface};
@define-color card_fg_color {fg};
@define-color sidebar_bg_color {alt};
@define-color sidebar_fg_color {fg};
'''
    (d/'gtk.css').write_text(gtk)
    # These are optional legacy resources, not auto-loaded on Omarchy 4.5.
    legacy = ROOT/'integrations'/'legacy'/slug
    legacy.mkdir(parents=True,exist_ok=True)
    radius=p['rounding']
    (legacy/'waybar.css').write_text(f'''* {{ font-family: "JetBrainsMono Nerd Font", monospace; font-size: 12px; min-height: 0; }}
window#waybar {{ background: alpha({bg}, 0.94); color: {fg}; border-bottom: 1px solid {border}; }}
#workspaces button {{ color: {muted}; padding: 0 9px; border: none; border-radius: {radius}px; }}
#workspaces button.active {{ color: {fg}; background: {primary}; }}
#workspaces button.urgent {{ background: {c['red']}; color: {bg}; }}
#clock {{ color: {secondary}; padding: 0 16px; }}
#cpu, #memory, #network, #battery, #wireplumber, #tray {{ padding: 0 9px; margin: 5px 2px; background: {alt}; border-radius: {radius}px; }}
#battery.warning {{ color: {c['yellow']}; }}
#battery.critical {{ color: {c['red']}; }}
''')
    bar={'layer':'top','position':'top','height':32,'spacing':3,'modules-left':['hyprland/workspaces'],
        'modules-center':['clock'],'modules-right':['cpu','memory','network','wireplumber','battery','tray'],
        'clock':{'format':'{:%H:%M  ·  %a %d %b}','tooltip-format':'{:%A, %d %B %Y}'},
        'cpu':{'format':'CPU {usage}%','interval':5},'memory':{'format':'RAM {}%','interval':5},
        'network':{'format-wifi':'{essid}  {signalStrength}%','format-ethernet':'LINK','format-disconnected':'OFFLINE','interval':10},
        'wireplumber':{'format':'VOL {volume}%','format-muted':'MUTE'},'battery':{'format':'BAT {capacity}%','interval':30},'tray':{'spacing':10}}
    (legacy/'waybar.jsonc').write_text(json.dumps(bar,indent=2)+'\n')
    (legacy/'mako.ini').write_text(f'background-color={bg}F0\ntext-color={fg}\nborder-color={primary}\nborder-size=1\nborder-radius={radius}\npadding=16\ndefault-timeout=5000\nfont=monospace 11\n')
    (legacy/'walker.css').write_text(f'@define-color window_bg_color {bg};\n@define-color accent_bg_color {primary};\n@define-color theme_fg_color {fg};\nwindow {{ color: {fg}; }}\n.box-wrapper {{ background: {bg}; border: 1px solid {primary}; border-radius: {radius}px; padding: 20px; }}\nentry {{ color: {fg}; background: {alt}; }}\nchild:selected {{ background: {surface}; color: {secondary}; }}\n')
    (legacy/'hyprlock.conf').write_text(f'''background {{
  monitor =
  path = ~/.local/state/omarchy/current/background
  blur_passes = 1
  blur_size = 3
}}
label {{
  monitor =
  text = cmd[update:1000] date +%H:%M
  color = rgb({fg[1:]})
  font_size = 88
  font_family = monospace
  position = 0, 150
  halign = center
  valign = center
}}
label {{
  monitor =
  text = cmd[update:60000] date '+%A, %d %B'
  color = rgb({secondary[1:]})
  font_size = 18
  position = 0, 60
  halign = center
  valign = center
}}
input-field {{
  monitor =
  size = 300, 52
  outline_thickness = 1
  outer_color = rgb({primary[1:]})
  inner_color = rgb({bg[1:]})
  font_color = rgb({fg[1:]})
  position = 0, -50
  halign = center
  valign = center
}}
''')
    # Original thin-line vector icons, with a complete inherited fallback.
    icons = ROOT/'assets'/'icons'/('Interstellar-'+slug)
    paths={
      'system-file-manager':'M3 7h7l2 3h17v18H3z M3 12h26',
      'web-browser':'M16 3a13 13 0 1 0 0 26 13 13 0 0 0 0-26 M3 16h26 M16 3c-8 8-8 18 0 26 M16 3c8 8 8 18 0 26',
      'utilities-terminal':'M3 5h26v22H3z M7 11l5 5-5 5 M16 22h9',
      'preferences-system':'M16 4v5 M16 23v5 M4 16h5 M23 16h5 M7 7l4 4 M21 21l4 4 M7 25l4-4 M21 11l4-4 M16 10a6 6 0 1 0 0 12 6 6 0 0 0 0-12',
      'folder-download':'M3 8h8l3 3h15v18H3z M16 13v11 M12 20l4 4 4-4',
      'folder-documents':'M3 8h8l3 3h15v18H3z M11 16h11 M11 20h11 M11 24h7',
      'folder':'M3 7h8l3 3h15v18H3z',
      'user-home':'M3 15L16 4l13 11 M6 13v15h20V13 M12 28v-9h8v9',
      'interstellar-os':'M16 5a11 11 0 1 0 0 22 11 11 0 0 0 0-22 M2 19l28-6 M16 11a5 5 0 1 0 0 10 5 5 0 0 0 0-10'}
    for category in ['apps','places']:
        (icons/'scalable'/category).mkdir(parents=True,exist_ok=True)
    for name,path in paths.items():
        category='places' if name.startswith(('folder','user-')) else 'apps'
        svg=f'<svg xmlns="http://www.w3.org/2000/svg" width="32" height="32" viewBox="0 0 32 32"><path d="{path}" fill="none" stroke="{secondary}" stroke-width="1.3" stroke-linecap="round" stroke-linejoin="round"/></svg>'
        (icons/'scalable'/category/(name+'.svg')).write_text(svg)
    for alias,original in {'org.gnome.Nautilus':'system-file-manager','Alacritty':'utilities-terminal','kitty':'utilities-terminal','com.mitchellh.ghostty':'utilities-terminal','org.gnome.Settings':'preferences-system','chromium':'web-browser'}.items():
        (icons/'scalable'/'apps'/(alias+'.svg')).write_text((icons/'scalable'/'apps'/(original+'.svg')).read_text())
    (icons/'index.theme').write_text(f'[Icon Theme]\nName=Interstellar {p["name"]}\nComment=Original orbital line icons with Adwaita fallback\nInherits=Adwaita,hicolor\nDirectories=scalable/apps,scalable/places\n[scalable/apps]\nSize=32\nType=Scalable\nMinSize=16\nMaxSize=512\nContext=Applications\n[scalable/places]\nSize=32\nType=Scalable\nMinSize=16\nMaxSize=512\nContext=Places\n')
    prompt = ROOT/'integrations'/'prompts'/slug
    prompt.mkdir(parents=True,exist_ok=True)
    (prompt/'starship.toml').write_text(f'format = "$directory$git_branch$character"\n[directory]\nstyle = "bold {secondary}"\n[git_branch]\nstyle = "{muted}"\n[character]\nsuccess_symbol = "[❯]({secondary})"\nerror_symbol = "[❯]({c["red"]})"\n')
(ROOT/'config'/'themes.json').write_text(json.dumps(manifest,indent=2)+'\n')
(ROOT/'config'/'wallpaper-settings.json').write_text(json.dumps({k:{'enabled':False,'interval':1800} for k in manifest},indent=2)+'\n')
print('Built four native Omarchy 4.5 themes, legacy integrations and original vector icons.')
