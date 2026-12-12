"""Render native-size RetroArch help from a card profile or the core's default keypad."""
from functools import lru_cache
import json
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

WIDTH, HEIGHT = 640, 480
FONT = Path('/usr/share/fonts/truetype/dejavu')
ORDER = 'Up Down Left Right A B X Y L1 R1 L2 R2 Select Start'.split()
DIRECTIONS = {'Up':'↑','Down':'↓','Left':'←','Right':'→'}
GUEST = {'up':'↑','down':'↓','left':'←','right':'→','star':'*','hash':'#','x':'OK',
         'lsoft':'Soft L','rsoft':'Soft R','clear':'Clear','layer':'—'}
# buttons.json follows libretro's joypad IDs. ORDER above is for presenting them on the SP.
RETROPAD_ORDER = 'B Y Select Start Up Down Left Right A X L1 R1 L2 R2'.split()

@lru_cache(maxsize=24)
def font(size,bold=False):
    family = 'DejaVuSans-Bold.ttf' if bold else 'DejaVuSans.ttf'
    try:
        path=str(FONT/family)
        face=ImageFont.truetype(path,size)
    except OSError:
        path='segoeuib.ttf' if bold else 'segoeui.ttf'
        face=ImageFont.truetype(path,size)
    points=size
    while points>10:
        _,top,_,bottom=face.getbbox('Ag')
        if bottom-top<=size+1:
            break
        points-=1
        face=ImageFont.truetype(path,points)
    return face

def button(name):
    return ' + '.join(DIRECTIONS.get(part,part) for part in name.split('+'))

def default_rows(source, digit_layer=True):
    values = json.loads(source.read_text(encoding='utf-8-sig'))
    if not isinstance(values, list) or len(values) < len(RETROPAD_ORDER):
        raise ValueError('Invalid default keypad')
    keys = dict(zip(RETROPAD_ORDER, values))
    if not all(isinstance(key, str) for key in keys.values()):
        raise ValueError('Invalid default key')
    # read_card_keys() fixes the two soft keys after loading buttons.json.
    keys.update(Select='lsoft', Start='rsoft')
    names = {**GUEST, 'x':'Nokia OK (center)', 'star':'Star (*)', 'hash':'Hash (#)',
             'lsoft':'Left soft key', 'rsoft':'Right soft key'}
    rows = []
    if all(keys[sp] == sp.lower() for sp in DIRECTIONS):
        rows.append(('D-pad', 'Phone D-pad'))
    else:
        rows.extend((arrow, names.get(keys[sp], keys[sp])) for sp, arrow in DIRECTIONS.items())
    for group in [('A','B'), ('X',), ('Y',), ('L1','R1'), ('L2','R2')]:
        phone_keys = [names.get(keys[sp], keys[sp]) for sp in group]
        label = ' / '.join(group)
        if digit_layer and group == ('L2','R2'):
            label += ' (tap)'
        rows.append((label, ' / '.join(phone_keys)))
    if digit_layer:
        rows.extend([('R2 + ↑ / ↓', '2 / 8'), ('R2 + ← / →', '4 / 6'), ('L2 + R2', '0')])
    rows.append(('Select / Start', 'Left soft key / Right soft key'))
    return rows

def rows_for(profile):
    records={}
    for line in profile.read_text(encoding='utf-8-sig').splitlines():
        if line.strip() and not line.lstrip().startswith('#'):
            physical,guest,action=line.split(maxsplit=2)
            records[physical]=(guest,action.strip())
    main=[]
    consumed=set()
    natural=all(k in records and records[k][0]==k.lower() for k in DIRECTIONS)
    if natural:
        descriptions=[records[k][1] for k in DIRECTIONS]
        if all(d==k for d,k in zip(descriptions,DIRECTIONS)):
            main.append(('D-pad','D-pad','Direction / menus'))
        elif len(set(descriptions))==1:
            main.append(('D-pad','D-pad',descriptions[0]))
        elif descriptions==['Move forward','Move back','Move left','Move right']:
            main.append(('D-pad','D-pad','Move forward, back or sideways'))
        else:
            natural=False
    def pair(a,b,nokia,action):
        main.append((button(a)+' / '+button(b),nokia,action))
        consumed.update((a,b))
    if not natural:
        for a,b,labels,action in [
                ('Up','Down',('Up','Down'),'Navigate menus'),
                ('Up','Down',('Menu up','Menu down'),'Navigate menus'),
                ('Left','Right',('Steer left','Steer right'),'Steer'),
                ('Left','Right',('Turn left','Turn right'),'Turn'),
                ('Left','Right',('Left','Right'),'Move left / right')]:
            if a in records and b in records and (records[a],records[b])==((a.lower(),labels[0]),(b.lower(),labels[1])):
                pair(a,b,DIRECTIONS[a]+' / '+DIRECTIONS[b],action)
    unique={}
    shoulder_pairs={'L1':('R1',{('Gear down','Gear up'):'Gear down / up',
                                ('Turn left','Turn right'):'Turn left / right',
                                ('Use skill 1','Use skill 2'):'Use skill 1 / 2'}),
                    'L2':('R2',{('Previous weapon','Next weapon'):'Previous / next weapon'})}
    for k in [*ORDER,*(k for k in records if '+' in k)]:
        if k in consumed or k not in records or (natural and k in DIRECTIONS):
            continue
        guest,action=records[k]
        if k in shoulder_pairs:
            partner,labels=shoulder_pairs[k]
            if partner in records:
                other,other_action=records[partner]
                shared=labels.get((action,other_action))
                if shared:
                    unique[(GUEST.get(guest,guest)+' / '+GUEST.get(other,other),shared,False)]=[k,partner]
                    consumed.add(partner)
                    continue
        if guest=='layer':
            continue  # The full chords appear on the same sheet.
        if k in DIRECTIONS and action==k and guest==k.lower():
            action='Menu '+k.lower()
        if action.startswith('Nokia ') and (guest!='x' or '+' not in k):
            # Spare digits with no documented game action stay in RetroArch Controls.
            continue
        if k in ('Select','Start') and records.get('Select',())[1:]==('Left soft key',) and records.get('Start',())[1:]==('Right soft key',):
            if k=='Select':
                unique[('L / R soft','Screen keys',False)]=['Select','Start']
            continue
        group=(guest,action,'+' in k)
        unique.setdefault(group,[]).append(button(k))
    for (guest,action,_),keys in unique.items():
        main.append((' / '.join(keys),GUEST.get(guest,guest),action))
    return main

def wrapped(text,face,limit):
    lines=[]
    for word in text.split():
        candidate=(lines[-1]+' '+word) if lines else word
        if lines and face.getlength(candidate)>limit:
            lines.append(word)
        elif lines:
            lines[-1]=candidate
        else:
            lines.append(candidate)
    return lines

def make_pages(profile,folder,title=None,digit_layer=True):
    is_default = profile.suffix == '.json'
    if is_default:
        rows=default_rows(profile,digit_layer)
        columns=[('SP',28,195,font(19,True),'#ffcd8b'),('NOKIA KEY',244,362,font(21),'#f6f1e4')]
    else:
        rows=rows_for(profile)
        columns=[('SP',28,139,font(19,True),'#ffcd8b'),('NOKIA',177,99,font(19),'#a5d6c9'),
                 ('ACTION',291,332,font(21),'#f6f1e4')]
    if not rows:
        raise ValueError('Empty controls profile')
    title=title or profile.stem
    lines=[]
    for row in rows:
        cols=[wrapped(s,face,width) for s,(_,_,width,face,_) in zip(row,columns)]
        height=max(32,max(map(len,cols))*24+6)
        lines.append((cols,height))
    pages=[[]]
    taken=0
    for cols,height in lines:
        if taken+height>335:
            pages.append([])
            taken=0
        pages[-1].append((cols,height))
        taken+=height
    cfg=['overlays = '+str(len(pages))]
    for i,chunk in enumerate(pages):
        im=Image.new('RGB',(WIDTH,HEIGHT),'#111b24')
        d=ImageDraw.Draw(im)
        d.rectangle((0,0,639,5),fill='#e87649')
        d.text((23,17),'DEFAULT CONTROLS' if is_default else 'CONTROLS',font=font(15,True),fill='#9cc6bc')
        if len(pages)>1:
            d.text((220 if is_default else 145,17),f'{i+1} / {len(pages)}',font=font(15,True),fill='#e2e8e2')
        title_size=30
        while title_size>18 and font(title_size,True).getlength(title)>525:
            title_size-=1
        d.text((22,40),title,font=font(title_size,True),fill='#fff5df')
        for label,x,_,_,_ in columns:
            d.text((x,83),label,font=font(15,True),fill='#9cc6bc')
        y=105
        available=335-sum(h for _,h in chunk)
        extra=min(8,available//len(chunk))
        for j,(cols,height) in enumerate(chunk):
            height+=extra
            d.rectangle((16,y,623,y+height-2),fill='#20313c' if j%2==0 else '#192732')
            for col,(_,x,_,face,color) in zip(cols,columns):
                ty=y+(height-len(col)*24)//2
                for s in col:
                    d.text((x,ty+12),s,font=face,fill=color,anchor='lm')
                    ty+=24
            y+=height
        d.line((19,446,620,446),fill='#45616b')
        d.text((23,462),'M + Start  /  B   Resume',font=font(16,True),fill='#ffcd8b',anchor='lm')
        if len(pages)>1:
            d.text((617,462),'←  →   Pages',font=font(16,True),fill='#c4d9d4',anchor='rm')
        name=f'keys-{i}.png'
        im.save(folder/name,compress_level=2)
        cfg.extend([f'overlay{i}_overlay = "{name}"',f'overlay{i}_full_screen = true',
                    f'overlay{i}_aspect_ratio = "1.333333333"',f'overlay{i}_descs = 0'])
    (folder/'keys.cfg').write_text('\n'.join(cfg)+'\n')
    return len(pages)
