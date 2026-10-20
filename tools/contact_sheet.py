"""Contact sheet of all photos in a folder: python tools/contact_sheet.py <dir> <out.jpg>"""
import os
import sys

from PIL import Image, ImageDraw

d, out = sys.argv[1], sys.argv[2]
fs = sorted(f for f in os.listdir(d) if f.lower().endswith(('.png', '.jpg', '.jpeg')))
T, cols = 300, 6
rows = (len(fs) + cols - 1) // cols
sheet = Image.new('RGB', (cols * T, rows * (T + 20)), 'white')
dr = ImageDraw.Draw(sheet)
for i, f in enumerate(fs):
    im = Image.open(os.path.join(d, f)).convert('RGB')
    im.thumbnail((T, T))
    x, y = (i % cols) * T, (i // cols) * (T + 20)
    sheet.paste(im, (x, y))
    dr.text((x + 2, y + T + 3), f"{i}:{f[:40]}".encode('ascii', 'replace').decode(), fill='black')
sheet.save(out)
print(len(fs))
