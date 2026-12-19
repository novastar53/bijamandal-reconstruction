"""Pair full-scene captures and compare matched elevation silhouettes."""
import argparse
import json
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("study", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    font = ImageFont.load_default(size=20)
    results = {}
    for h in ("h1", "h2", "h3"):
        for view, light in [("elevation", "diffuse"), ("return", "diffuse"), ("return", "rake"), ("junction", "rake")]:
            plates = []
            masks = []
            for variant in ("retained", "jointed"):
                file = args.study/"captures"/f"{h}-{variant}-{view}-{light}.png"
                img = Image.open(file).convert("RGB")
                if view == "elevation":
                    rgb = np.asarray(img, dtype=int)
                    masks.append(np.max(abs(rgb-rgb[0,0]), axis=2)>12)
                plates.append(img)
            w, height = plates[0].size
            paired = Image.new("RGB", (2*w, height+40), "white")
            for i, img in enumerate(plates):
                paired.paste(img, (i*w,40))
                ImageDraw.Draw(paired).text((i*w+12,8), ["v11.0f","v11.1c"][i],fill="black",font=font)
            paired.save(args.output/f"{h}-{view}-{light}.webp",quality=88)
            if masks:
                old,new = masks
                rgb = np.full((*old.shape,3),255,np.uint8)
                rgb[old & new] = [190,186,180]
                rgb[old & ~new] = [184,68,40]
                rgb[new & ~old] = [0,105,150]
                Image.fromarray(rgb).save(args.output/f"{h}-silhouette.png")
                results[h] = dict(removed=int((old & ~new).sum()), added=int((new & ~old).sum()),
                                  union=int((old | new).sum()))
    (args.output/"silhouettes.json").write_text(json.dumps(results,indent=2)+"\n")


if __name__ == "__main__":
    main()
