"""Arrange matched Three.js roof captures in a material and daylight matrix."""
import argparse
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont
from matplotlib import font_manager

PAPER = '#f5efe5'
INK = '#342b23'
MUTED = '#685848'
LINE = '#d9caba'


def font(size, family='DejaVu Sans', weight='normal'):
    return ImageFont.truetype(font_manager.findfont(font_manager.FontProperties(family=family, weight=weight)),size)


def crest_plate(captures, out):
    width,height=2075,1650
    canvas=Image.new('RGB',(width,height),PAPER)
    draw=ImageDraw.Draw(canvas)
    draw.text((54,34),'Local crest comparisons',font=font(45,'DejaVu Serif'),fill=INK)
    draw.text((56,97),'v10.8c · Equal optical scale under oblique daylight',font=font(23),fill=MUTED)
    headings=[('principal','clay','Principal · clay'),('principal','weathered','Principal · weathered sandstone'),
              ('nandi','clay','Nandī · clay'),('nandi','weathered','Nandī · weathered sandstone')]
    label=font(23,weight='bold')
    for i,(_,_,heading) in enumerate(headings):
        draw.text((57+i*498,153),heading,font=label,fill=INK)
    for j,(stage,note) in enumerate([('reference','v10.8a bearing and crest'),('collar','Smooth collar'),
                                      ('ribbed','Āmalaka-like ribbed alternative')]):
        y=201+j*461
        draw.text((56,y),note,font=label,fill=INK)
        for i,(subject,material,_) in enumerate(headings):
            image=Image.open(captures/f'crest-{subject}-{stage}-{material}.png').convert('RGB')
            image.thumbnail((482,419),Image.Resampling.LANCZOS)
            x=55+i*498
            canvas.paste(image,(x,y+35))
            draw.rectangle((x,y+35,x+image.width-1,y+34+image.height),outline=LINE)
    draw.text((56,1597),'The local crest treatments end below the unchanged receiving seat.',font=font(23),fill=MUTED)
    canvas.save(out/'v10.8c-local-crests.png',optimize=True)


def plate(captures,out,subject,title):
    width,height=2075,1650
    canvas=Image.new('RGB',(width,height),PAPER)
    draw=ImageDraw.Draw(canvas)
    face=font(45,'DejaVu Serif')
    main=font(23)
    label=font(23,weight='bold')
    draw.text((54,34),title,font=face,fill=INK)
    draw.text((56,97),'v10.8c · Matched camera, scale and geometry across the four material and light conditions',font=main,fill=MUTED)
    lighting=[('clay','diffuse','Clay · diffuse'),('clay','oblique','Clay · oblique'),
              ('weathered','diffuse','Weathered sandstone · diffuse'),('weathered','oblique','Weathered sandstone · oblique')]
    for i,(_,_,name) in enumerate(lighting):
        draw.text((57+i*498,153),name,font=label,fill=INK)
    for j,(stage,name) in enumerate([('reference','v10.8a accepted envelope'),('collar','Larger gavākṣa, rathas and collar'),
                                      ('ribbed','Larger gavākṣa, rathas and ribbed local crest')]):
        y=201+j*461
        draw.text((56,y),name,font=label,fill=INK)
        for i,(material,light,_) in enumerate(lighting):
            file=captures/f'{subject}-{stage}-{material}-{light}.png'
            image=Image.open(file).convert('RGB')
            image.thumbnail((482,419),Image.Resampling.LANCZOS)
            x=55+i*498
            canvas.paste(image,(x,y+35))
            draw.rectangle((x,y+35,x+image.width-1,y+34+image.height),outline=LINE)
    draw.text((56,1597),'Materials use the existing viewer presets. All roof variations are detached review geometry.',font=main,fill=MUTED)
    canvas.save(out/f'v10.8c-{subject}-materials.png',optimize=True)


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('captures',type=Path)
    ap.add_argument('output',type=Path)
    args=ap.parse_args()
    args.output.mkdir(parents=True,exist_ok=True)
    for subject,title in [('principal','Principal kūṭa · ornament and local crest'),
                          ('nandi','Embedded nandī · ornament and local crest'),
                          ('quadrant','East–south quadrant · v10.8c ornament')]:
        plate(args.captures,args.output,subject,title)
    crest_plate(args.captures,args.output)


if __name__=='__main__':
    main()
