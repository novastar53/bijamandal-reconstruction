"""Check projected landmarks and produce matched Three.js–Cycles comparison plates."""
import argparse
from os import environ
from pathlib import Path
import json

import numpy as np
from PIL import Image, ImageDraw, ImageFont


def opaque(path, background):
    with Image.open(path) as source:
        image = source.convert('RGBA')
    return Image.alpha_composite(Image.new('RGBA',image.size,background),image).convert('RGB')


def plate_font(size):
    candidates = (
        environ.get('BIJAMANDAL_PLATE_FONT'),
        '/System/Library/Fonts/Supplemental/Arial.ttf',
        'DejaVuSans.ttf',
    )
    for font in (candidate for candidate in candidates if candidate):
        try:
            return ImageFont.truetype(font,size)
        except OSError:
            continue
    raise RuntimeError('Set BIJAMANDAL_PLATE_FONT to a font with extended Latin glyphs')


def comparison(directory):
    configuration = json.loads(Path(__file__).with_name('comparison.json').read_text())
    three = json.loads((directory/'three-render-audit.json').read_text())
    cycles = json.loads((directory/'cycles'/'render-audit.json').read_text())
    audit = json.loads((directory/'import-audit.json').read_text())
    assert cycles['source_sha256']==three['sourceSha256']==audit['source_sha256']
    cases = {(row['shot'],row['material']):row for row in three['records']}
    offline = {(row['shot'],row['preset']):row for row in cycles['render']}
    assert set(cases)==set(offline)
    comparison = {}
    destination = directory/'plates'
    destination.mkdir(exist_ok=True)
    frame = configuration['frame']
    size=(frame['width'],frame['height'])
    background = frame['background']
    tile=(530,round(530*size[1]/size[0]))
    margin, gap = 30,16
    paper, ink, quiet, rule = '#f6f0e6','#362b23','#6b5949','#d3c4b4'
    title,sub,detail = (plate_font(size) for size in (32,19,16))
    for shot in configuration['cameras']:
        view=shot['id']
        width = 2*margin+2*tile[0]+gap
        height = 152+len(configuration['presets'])*(tile[1]+40)
        page=Image.new('RGB',(width,height),paper)
        d=ImageDraw.Draw(page)
        d.text((margin,20),shot['label'],fill=ink,font=title)
        d.text((margin,61),'Approved v10.8d H1  ·  Shared camera and physical framing',fill=quiet,font=sub)
        for column,label in enumerate(('Three.js viewer','Blender Cycles')):
            d.text((margin+column*(tile[0]+gap),105),label,fill=ink,font=sub)
        for row,(preset, grade) in enumerate(configuration['presets'].items()):
            first=cases[(view,preset)]
            second=offline[(view,preset)]
            delta = np.abs((np.asarray(first['landmarks'])-np.asarray(second['landmarks']))*size)
            error = float(delta.max())
            if error>0.025:
                raise ValueError(f'Projection mismatch on {view}: {error:.3f} px')
            comparison[f'{view}-{preset}'] = {'max_landmark_projection_error_px':error}
            label=grade['label']+(' · alternative visualisation' if preset=='basalt' else '')
            y = 154+row*(tile[1]+40)
            d.text((margin,y-23),label,fill=quiet,font=detail)
            for column,(folder,cell) in enumerate((('three',first),('cycles',second))):
                x=margin+column*(tile[0]+gap)
                image=opaque(directory/folder/cell['file'],background)
                if image.size!=size:
                    raise ValueError(f'Unexpected screenshot dimensions on {cell["file"]}')
                rgb=np.asarray(image)
                if float(np.std(rgb)) < 1. or not (rgb!=rgb[0,0]).any():
                    raise ValueError(f'No usable rendered geometry in {cell["file"]}')
                page.paste(image.resize(tile,Image.Resampling.LANCZOS),(x,y))
                d.rectangle((x,y,x+tile[0]-1,y+tile[1]-1),outline=rule)
        page.save(destination/f'cycles-v10.8d-{view}.webp',quality=91,method=6)
    report={'source_sha256':audit['source_sha256'],'landmark_count':len(configuration['landmarks']),
            'comparison':comparison,
            'max_projection_error_px':max(row['max_landmark_projection_error_px'] for row in comparison.values())}
    (destination/'camera-checks.json').write_text(json.dumps(report,indent=2)+'\n')
    print('Worst projected landmark delta',report['max_projection_error_px'],'px')


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('directory',type=Path)
    comparison(parser.parse_args().directory)


if __name__=='__main__':
    main()
