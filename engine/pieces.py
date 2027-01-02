"""What a piece is, in both vocabularies: the app's piece types (web/ENGINE_CONTRACT.md `piece_type`, web/lib/types.ts
PIECE_TYPES) and the engine's categories (design_spec.CATEGORIES). They differ in two places: a bangle or cuff is a
category "bracelet" with its own type, and one "earring" is modelled where the customer orders "earrings".

This is the only place that translates. An unknown name is an error: nothing here falls back to a ring."""
from __future__ import annotations

from dataclasses import dataclass

from design_spec import TWINS


# asked for by name and not built: said at the edge, so nobody gets another piece's rules under that name
NOT_MADE = {'watch': 'a case fits a bought movement, and nothing here measures that fit',
            'box': 'nothing here checks a lid, a hinge or a wall of an object that is not worn',
            'two_finger_ring': 'the ring sign-off measures one finger hole, and this needs two'}


def not_made(name: str) -> str:
    return f'a {name.replace("_", " ")} is not made yet: {NOT_MADE[name]}'


@dataclass(frozen=True)
class Piece:
    name: str                              # the app's piece type
    category: str                          # design_spec.CATEGORIES
    noun: str                              # in a sentence for the customer
    reading: str                           # what the photo reader is told when the customer says it is this
    length_cm: tuple[float, float] | None = None   # lengths the order takes (web/lib/sizes.ts LENGTH_HINT); no length: None

    @property
    def size(self) -> str | None:
        """Which size the order needs: 'ring', 'length' or none."""
        return 'ring' if self.category == 'ring' else 'length' if self.length_cm else None


PIECES = {p.name: p for p in (
    Piece('ring', 'ring', 'ring', 'a ring'),
    Piece('bracelet', 'bracelet', 'bracelet', 'a bracelet', (12, 26)),
    Piece('bangle', 'bracelet', 'bangle', 'a bangle or cuff (category bracelet, type bracelet.bangle or bracelet.cuff)',
          (15, 26)),
    Piece('anklet', 'bracelet', 'anklet', 'an anklet (category bracelet, type bracelet.anklet)', (20, 30)),
    Piece('necklace', 'necklace', 'necklace', 'a necklace', (30, 90)),
    Piece('pendant', 'pendant', 'pendant', 'a pendant'),
    Piece('earrings', 'earring', 'pair of earrings', 'a pair of earrings (category earring)'),
)}

# the jeweller agent makes these and the app does not offer them yet (web/lib/types.ts), so a customer's order for one
# reaches the engine only through the agent
AGENT_ONLY = {p.name: p for p in (
    Piece('brooch', 'brooch', 'brooch', 'a brooch'),
    Piece('cufflinks', 'cufflinks', 'pair of cufflinks', 'a pair of cufflinks'),
    Piece('tie_bar', 'tie_bar', 'tie bar', 'a tie bar or tie clip'),
    # one category, one piece a subtype (bench.checklist.HEAD_SEEN_MM)
    *(Piece(name, 'head_ornament', noun, f'a {noun} (category head_ornament, type head_ornament.{name})')
      for name, noun in (('tiara', 'tiara or diadem'), ('crown', 'crown'), ('comb', 'hair comb'), ('hairpin', 'hairpin'),
                         ('tikka', 'forehead pendant (maang tikka)'), ('passa', 'side head ornament (passa)'),
                         ('hilal', 'crescent head ornament (hilal)'))),
    # held to another kind's rules under their own name (bench.checklist.KIND_REMARKS says what those do not look at)
    Piece('armlet', 'bracelet', 'armlet', 'an armlet (category bracelet, type bracelet.armlet)'),
    Piece('hand_chain', 'bracelet', 'hand chain', 'a hand chain (category bracelet, type bracelet.hand_chain)'),
    Piece('belt', 'bracelet', 'belt', 'a belt (category bracelet, type bracelet.belt)'),
    Piece('toe_ring', 'ring', 'toe ring', 'a toe ring (category ring, type ring.toe)'),
    Piece('bodice_ornament', 'brooch', 'bodice ornament', 'a bodice ornament (category brooch, type brooch.bodice)'),
)}


def ordered(name: str) -> Piece:
    """Every piece an order may name: the app's and the agent's own."""
    if name in NOT_MADE:
        raise ValueError(not_made(name))
    return AGENT_ONLY[name] if name in AGENT_ONLY else named(name)


def named(name: str) -> Piece:
    if name not in PIECES:
        raise ValueError(f'piece type {name!r}: one of {tuple(PIECES)}')
    return PIECES[name]


def of_spec(spec) -> Piece:
    """The app's piece of a DesignSpec."""
    category, kind = spec.piece.category, TWINS.get(spec.piece.type, spec.piece.type)
    if category == 'bracelet':
        if kind.startswith('bracelet.anklet'):
            return PIECES['anklet']
        return PIECES['bangle' if kind.startswith(('bracelet.bangle', 'bracelet.cuff')) else 'bracelet']
    found = [p for p in PIECES.values() if p.category == category]
    if len(found) != 1:
        raise ValueError(f'no piece type for the category {category!r}')
    return found[0]
