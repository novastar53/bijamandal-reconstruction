"""Grade two CC0 stone scans for the material study and pack the linear maps."""

import argparse
from pathlib import Path
from shutil import copyfile
import subprocess
from tempfile import TemporaryDirectory

import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter


def image(root, name):
    return np.asarray(Image.open(root / f"{name}.png").convert("RGB"), dtype=np.float32) / 255.


def grade(scan, target, grain, mottling, *, chroma_weight=.20, grain_limit=None):
    luminance = scan @ np.array([.2126, .7152, .0722])
    smooth = gaussian_filter(luminance, 10., mode="wrap")
    medium = gaussian_filter(luminance, 2., mode="wrap")
    fine = luminance - medium
    if grain_limit is not None:
        fine = np.clip(fine, -grain_limit, grain_limit)
    variation = grain * fine + mottling * (smooth - np.median(smooth))
    # Retain a little mineral colour from the scan at middle and fine scales.
    chroma = scan - luminance[:, :, None]
    chroma -= np.median(chroma, axis=(0, 1))
    rgb = np.array(target) / 255. + variation[:, :, None] + chroma * chroma_weight
    return Image.fromarray(np.uint8(np.clip(rgb, 0., 1.) * 255 + .5))


def surface(root, asset):
    normal = image(root, f"{asset}-normal")
    source = np.asarray(Image.open(root / f"{asset}-roughness.png"))
    roughness = source if source.ndim == 2 else source[:, :, 0]
    limits = np.percentile(roughness, (2, 98))
    spread = limits[1] - limits[0]
    contrast = np.clip((roughness - limits[0]) / spread, 0., 1.) if spread else np.full(roughness.shape, .5)
    # Keep the alpha channel away from transparent black in the image fallback.
    roughness = .05 + .9 * contrast
    # Prefilter each channel separately so roughness cannot premultiply the normal map.
    packed = gaussian_filter(np.dstack((normal, roughness)), (.62, .62, 0.), mode="wrap")[::2, ::2]
    return Image.fromarray(np.uint8(packed * 255 + .5))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sources", type=Path, help="1K PNG scans and daylight.hdr listed in docs/stone-material-study.md")
    parser.add_argument("--output", type=Path, default=Path("viewer/materials"))
    parser.add_argument("--basisu", type=Path, help="Optional Basis Universal encoder for the KTX2 variants")
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    basalt = image(args.sources, "rock_01-albedo")
    sandstone = image(args.sources, "rock_surface-albedo")
    colors = {
        "basalt-albedo": grade(basalt, (63, 61, 59), .83, .16, chroma_weight=.09, grain_limit=.055),
        "weathered-albedo": grade(sandstone, (88, 72, 60), .72, .64),
        "fresh-albedo": grade(sandstone, (170, 137, 102), .71, .19),
    }
    data = {"basalt-surface": surface(args.sources, "rock_01"),
            "sandstone-surface": surface(args.sources, "rock_surface")}
    with TemporaryDirectory() as scratch:
        for name, texture in {**colors, **data}.items():
            texture.save(args.output / f"{name}.webp", quality=90, method=6, lossless=name in data)
            if args.basisu:
                png = Path(scratch) / f"{name}.png"
                texture.save(png)
                command = [str(args.basisu), "-ktx2", "-mipmap",
                           "-file", str(png), "-output_file", str((args.output / f"{name}.ktx2").resolve())]
                if name in data:
                    # RGB holds the GL normal, A holds roughness. Keep all four channels.
                    command.extend(["-linear", "-uastc", "-uastc_level", "2", "-uastc_rdo_l", "1.0"])
                else:
                    command.extend(["-q", "226"])
                subprocess.run(command, check=True)
    copyfile(args.sources / "daylight.hdr", args.output / "daylight.hdr")


if __name__ == "__main__":
    main()
