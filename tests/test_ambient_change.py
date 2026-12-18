"""A spinner that keeps turning is not the screen reacting to a click.

`_settle` took any changed frame after a click as its effect, so a click that
missed passed as done whenever something else on screen kept moving (a caret,
a clock, the spinners of a terminal). Offline: synthetic frames pushed into a
ring, no model, no input.
"""

import time
from io import BytesIO

import pytest
from PIL import Image, ImageDraw

from brain_host import as_brain_host
from freefall.types import Frame
from test_guide import guide_brain

W, H = 1280, 800
SPINNERS = [(400, 70, 14, 14), (420, 640, 14, 14), (1250, 70, 14, 14)]  # far apart: their box is most of the screen


@pytest.fixture(autouse=True)
def _mac_brain(monkeypatch):
    as_brain_host(monkeypatch, "macos")


def screen(tick, *extra, size=(W, H)):
    """A dark screen with three spinners in phase `tick`, plus `extra` light boxes."""
    img = Image.new("RGB", size, (24, 26, 32))
    d = ImageDraw.Draw(img)
    for x, y, w, h in SPINNERS:
        d.rectangle((x, y, x + w, y + h), fill=(230, 120, 60) if tick % 2 else (60, 60, 70))
    for x, y, w, h in extra:
        d.rectangle((x, y, x + w, y + h), fill=(235, 235, 235))
    buf = BytesIO()
    img.save(buf, "JPEG", quality=70)
    return buf.getvalue(), size


def brain_after_click(before, after):
    """A brain whose ring saw the `before` screens, then a click, then `after`."""
    brain, _ = guide_brain(['say "OK"\n'])
    brain.ring.__init__(32)
    for i, (jpeg, (w, h)) in enumerate(before + after):
        if i == len(before):
            brain._seq_at_mutation, brain._changes_at_mutation = brain.ring.seq, brain.ring.changes
        brain.ring.push(Frame(jpeg, w, h, 0.1 * (i + 1)))
    if not after:
        brain._seq_at_mutation, brain._changes_at_mutation = brain.ring.seq, brain.ring.changes
    return brain


def test_spinners_that_keep_turning_are_not_the_effect_of_a_click():
    brain = brain_after_click([screen(0), screen(1), screen(2), screen(3)], [screen(4), screen(5)])
    t = time.perf_counter()
    assert brain._only_ambient_since_mutation()
    assert time.perf_counter() - t < 1.0


LABEL = (760, 610, 150, 12)  # one line of small text


@pytest.mark.parametrize(
    "before, after",
    [
        ([screen(0), screen(1), screen(2)], [screen(3, LABEL)]),  # a label appeared while the spinners turn
        ([screen(0), screen(1), screen(2)], [screen(3), screen(4, LABEL)]),  # in a later frame
        ([screen(0), screen(1)], [screen(2)]),  # too few frames before to know what moves on its own
        ([screen(0), screen(1), screen(2)], []),  # nothing changed at all: the plain no-change case
        ([screen(0), screen(1), screen(2)], [screen(3, size=(640, 400))]),  # the captured area changed size
        (  # a video: most of the screen moves on its own, so nothing can be told
            [screen(0), screen(1, (0, 0, W, H // 2)), screen(2)],
            [screen(3, (0, 0, W, H // 2))],
        ),
    ],
)
def test_anything_else_still_counts_as_a_change(before, after):
    assert not brain_after_click(before, after)._only_ambient_since_mutation()


def test_frames_that_fell_out_of_the_ring_or_cannot_be_read_are_not_guessed():
    brain = brain_after_click([screen(0), screen(1), screen(2)], [screen(3)])
    assert brain._only_ambient_since_mutation()
    brain._changes_at_mutation -= 5  # more changes were counted than the ring still holds
    assert not brain._only_ambient_since_mutation()
    brain = brain_after_click([screen(0), screen(1), screen(2)], [(b"not a jpeg", (W, H))])
    assert not brain._only_ambient_since_mutation()
    brain._seq_at_mutation = None
    assert not brain._only_ambient_since_mutation()
