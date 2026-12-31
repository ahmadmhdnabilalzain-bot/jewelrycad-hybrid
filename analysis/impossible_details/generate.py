"""The test pictures made with Google's image model, from words only: original designs, no brand, no maker, no person.
    python analysis/impossible_details/generate.py g1 g2 ..        # each costs money; every call goes into spend.tsv
The key is the environment's: the proxy puts it in, the header here is a placeholder."""
import base64, csv, io, json, sys, urllib.request
from pathlib import Path
from PIL import Image

HERE = Path(__file__).resolve().parent
MODEL = 'gemini-nano-banana-3'
URL = f'https://generativelanguage.googleapis.com/v1beta/models/{MODEL}:generateContent'
PRICES = (1.5e-6, 7.5e-6, 30e-6)      # dollars a token: prompt, thinking, picture (as engine/bench/shape_map.py)
CAP = 1.50
SHOP = (' Product photograph of one piece of fine jewelry on a plain white background, sharp, studio light, whole piece in '
        'frame, no text, no logo, no hands, no person.')
PROMPTS = {
    'g1': 'A yellow gold bracelet made of nine open oval links alternating with small round discs set with one tiny white stone each, closed into a full circle.',
    'g2': 'A hinged yellow gold bangle, wide flat band engraved with a row of leaves, seen at three quarters so that the hinge side shows.',
    'g3': 'A yellow gold ring with one round white stone held by four claws, above a band twisted like two cords.',
    'g4': 'A yellow gold ring with a row of seven equal round white stones across the top, each held by small claws.',
    'g5': 'A pair of yellow gold drop earrings: a small hoop, under it a fan of five thin rays ending in small beads.',
    'g6': 'A yellow gold pendant shaped like a crescent holding a small oval green stone, hanging on a fine cable chain from a loop.',
    'g7': 'A wide yellow gold band ring covered with a dense field of small round white stones in honeycomb rows, with plain polished edges.',
    'g8': 'A yellow gold necklace of chunky interlocking rectangular links with a clasp at the front, laid flat in a circle.',
}


def spent() -> float:
    log = HERE / 'spend.tsv'
    return sum(float(r['dollars']) for r in csv.DictReader(log.open(), delimiter='\t')) if log.is_file() else 0.0


def one(name: str) -> None:
    if spent() > CAP - 0.20:
        raise SystemExit(f'stopped: {spent():.3f} of {CAP} dollars spent')
    body = {'contents': [{'parts': [{'text': PROMPTS[name] + SHOP}]}],
            'generationConfig': {'responseModalities': ['IMAGE'], 'imageConfig': {'imageSize': '1K', 'aspectRatio': '1:1'}}}
    ask = urllib.request.Request(URL, json.dumps(body).encode(), {'Content-Type': 'application/json', 'x-goog-api-key': 'placeholder'})
    with urllib.request.urlopen(ask, timeout=240) as answer:
        got = json.load(answer)
    use = got.get('usageMetadata', {})
    pictures = sum(d.get('tokenCount', 0) for d in use.get('candidatesTokensDetails', []) if d.get('modality') == 'IMAGE')
    other = use.get('candidatesTokenCount', 0) - pictures
    dollars = (use.get('promptTokenCount', 0) * PRICES[0] + (use.get('thoughtsTokenCount', 0) + max(other, 0)) * PRICES[1]
               + pictures * PRICES[2])
    log = HERE / 'spend.tsv'
    new = not log.is_file()
    with log.open('a') as f:
        if new:
            f.write('picture\tmodel\tprompt_tokens\tthought_tokens\tpicture_tokens\tdollars\n')
        f.write(f"{name}\t{MODEL}\t{use.get('promptTokenCount', 0)}\t{use.get('thoughtsTokenCount', 0)}\t{pictures}\t{dollars:.4f}\n")
    parts = got['candidates'][0]['content']['parts']
    data = next(p['inlineData']['data'] for p in parts if 'inlineData' in p)
    Image.open(io.BytesIO(base64.b64decode(data))).convert('RGB').save(HERE / 'pictures' / f'{name}.jpg', quality=90)
    print(name, f'{dollars:.4f}', 'total', f'{spent():.4f}', use)


if __name__ == '__main__':
    for name in sys.argv[1:]:
        one(name)
