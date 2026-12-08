"""Build the current pipeline from the archived canonical plan and seed meshes; no preview rendering."""
from pathlib import Path
import shutil
import bijamandal_v9_2_base as base
import bijamandal_v9_3_jangha as wall
import bijamandal_v9_4_first_bhumi as first
import bijamandal_v9_6_seven_bhumi as tower
import bijamandal_v9_7_latas as latas
import bijamandal_v9_8_crown as crown
import bijamandal_v10_0_access as access
import bijamandal_v10_1_bhadras as bhadras

if __name__ == '__main__':
    # Avoid platform-specific font paths in historical preview code.
    wall.render = lambda *args, **kw: None
    first.render = lambda *args, **kw: None
    g, *_ = base.build()
    base.export(g, 'bijamandal_v9_2_base.glb')
    wall.create()
    first.main()
    tower.main()
    latas.main()
    crown.main()
    access.main()
    here = Path(__file__).resolve().parent
    dest = here.parent / 'viewer' / 'generated' / 'bijamandal_v10_0_access.glb'
    dest.parent.mkdir(exist_ok=True, parents=True)
    shutil.copy2(here / dest.name, dest)
    print('Viewer model:', dest)
    bhadras.build(dest, bhadras.OUTPUT)
