"""Put actual exported-model captures on matched architectural review plates."""
import argparse
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path

spec = spec_from_file_location("plates", Path(__file__).with_name("assemble-v10.6c.py"))
plates = module_from_spec(spec)
spec.loader.exec_module(plates)

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("captures", type=Path)
parser.add_argument("output", type=Path)
args = parser.parse_args()
args.output.mkdir(parents=True, exist_ok=True)

for pose, title, note, size in [
    ("elevation", "Matched east elevations", "Orthographic · identical scale and ground datum", (432, 529)),
    ("oblique", "Matched whole-temple obliques", "Orthographic · identical camera and clay lighting", (432, 529)),
    ("wall", "Matched jaṅghā close-ups", "Identical east–north wall framing across hypotheses", (590, 489)),
]:
    cells = [[(f"{version} · {case.upper()}", f"{version}-{case}-{pose}", None)
              for version in ("v10.5d", "v10.6e")] for case in ("h1", "h2", "h3")]
    plates.plate(title, note, cells, args.captures, args.output / f"v10.6e-{pose}.webp", size=size)
