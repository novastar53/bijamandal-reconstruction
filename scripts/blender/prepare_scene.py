"""Import the approved study geometry and audit the Blender scene."""
import argparse
import json
from pathlib import Path
import sys
from time import perf_counter

import bpy

sys.path.insert(0, str(Path(__file__).resolve().parent))
from import_approved import load_approved


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('full_h1',type=Path)
    parser.add_argument('output',type=Path)
    args = parser.parse_args(sys.argv[sys.argv.index('--')+1:])
    root = Path(__file__).resolve().parents[2]
    args.output.mkdir(parents=True,exist_ok=True)
    start = perf_counter()
    scene, meshes, report = load_approved(args.full_h1,root)
    report.update(blender=bpy.app.version_string, elapsed_seconds=perf_counter()-start)
    (args.output/'import-audit.json').write_text(json.dumps(report,indent=2)+'\n')
    scene['bijamandal_approved_sha256'] = report['source_sha256']
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=str(args.output/'approved-v10.8d-h1.blend'))
    print('Import audited',len(meshes),'mesh placements',report['height_m'],'m H1',flush=True)


if __name__=='__main__':
    main()
