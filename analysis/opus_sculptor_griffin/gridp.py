"""A piece of a photo enlarged, with a pixel grid, to trace from.   gridp.py <front|right|left|back> x0 y0 x1 y1 zoom out.jpg [grid px]"""
import sys
from PIL import Image, ImageDraw, ImageOps
v, x0, y0, x1, y1, z, out = sys.argv[1:8]; x0, y0, x1, y1 = map(int, (x0, y0, x1, y1)); z = float(z); g = int(sys.argv[8]) if len(sys.argv) > 8 else 50
m = ImageOps.autocontrast(Image.open(f'photos/{v}.jpg').convert('L').crop((x0, y0, x1, y1)), cutoff=1).resize((int((x1-x0)*z), int((y1-y0)*z)), Image.LANCZOS).convert('RGB'); d = ImageDraw.Draw(m)
for x in range((x0//g+1)*g, x1, g): d.line([((x-x0)*z, 0), ((x-x0)*z, m.height)], fill=(200, 60, 60) if x//g % 2 else (70, 90, 220)); d.text(((x-x0)*z+2, 2), str(x), fill=(255, 255, 0))
for y in range((y0//g+1)*g, y1, g): d.line([(0, (y-y0)*z), (m.width, (y-y0)*z)], fill=(200, 60, 60) if y//g % 2 else (70, 90, 220)); d.text((2, (y-y0)*z+2), str(y), fill=(255, 255, 0))
m.save(out, quality=92)
