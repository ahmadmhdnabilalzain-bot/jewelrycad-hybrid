"""Run: cd engine && uv run python test_know_design.py (a sentence written from a photo reaches the design page for it)."""
import re

from bench import know

SENTENCES = [
    ('the side stones look as big as the centre', 'composition|design_craft'),
    ('how do I finish the back of this leaf brooch', 'back.md'),
    ('the ring looks top-heavy and will roll on the finger', 'design_craft|composition|hanging|wearing'),
    ('the leaves in my build all look the same and stiff', 'composition|lotus|foliage|petals'),
    ('there is too much bare metal around the flower and it feels empty', 'composition|design_craft'),
    ('I cannot tell what the eye should see first on this pendant', 'composition|design_craft'),
    ('the piece looks cheap next to the photo and I do not know why', 'composition'),
    ('this looks like a Gulf bridal set with layered necklaces', 'styles_eastern'),
    ('large uncut stones in gold bands with red and green enamel on the reverse', 'styles_eastern'),
    ('flowing whiplash lines with a woman and translucent enamel', 'styles_western'),
    ('stepped geometric ring with baguettes and black onyx', 'styles_western'),
    ('the woman figure looks like a doll, her body and cloth are wrong', 'human_figure'),
    ('the lion head looks like a dog, what makes it read as a lion', 'animals|animal_head'),
    ('the eagle wing feathers came out as a comb of equal stripes', 'animals|foliage'),
    ('what goes under the wings of a butterfly where nobody looks', 'back.md'),
    ('the Arabic name has letters that float apart from each other', 'relief|design_craft'),
    ('the earrings are so long and heavy they will drag the lobe', 'design_craft|earring'),
    ('the bracelet links twist and the clasp keeps turning to the top', 'design_craft|bracelet|clasp'),
    ('prongs cover too much of the small stones compared with the photo', 'stones|prong'),
    ('the matte and shiny areas in the photo, which do I polish', 'design_craft|surface'),
]


def rank(question: str, where: str) -> int | None:
    """Place of the first answer from the right page among the eight `ask` prints, from 1."""
    return next((i for i, f in enumerate(know.ask(question), 1) if re.search(where, f'{f.where} {f.title}', re.I)), None)


def test_a_sentence_from_a_photo_reaches_the_design_page():
    ranks = {q: rank(q, where) for q, where in SENTENCES}
    missed = [q for q, r in ranks.items() if r is None]
    print(f'right page among the first 3: {sum(bool(r) and r <= 3 for r in ranks.values())}, among 8: '
          f'{len(SENTENCES) - len(missed)} of {len(SENTENCES)}')
    assert not missed, missed


if __name__ == '__main__':
    test_a_sentence_from_a_photo_reaches_the_design_page()
    print('test_a_sentence_from_a_photo_reaches_the_design_page ok')
