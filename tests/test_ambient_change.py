"""A caret that keeps blinking is not the screen reacting to a click.

`_settle` took any changed frame after a click as its effect, so a click that
missed, next to a focused text field, passed as done. Offline: frames pushed
into a ring, no model, no input.
"""

import pytest

from brain_host import as_brain_host
from freefall.types import Frame
from test_guide import guide_brain

W, H = 1280, 800
CARET = [400, 300, 2, 18]


@pytest.fixture(autouse=True)
def _mac_brain(monkeypatch):
    as_brain_host(monkeypatch, "macos")


def brain_after_click(before, after):
    """A brain whose ring saw `before` (changed rects), then a click, then `after`."""
    brain, _ = guide_brain(['say "OK"\n'])
    brain.ring.__init__(32)
    t = 0.0

    def push(rect):
        nonlocal t
        t += 0.1
        meta = {} if rect is None else {"changed_rect": rect}
        brain.ring.push(Frame(bytes([len(brain.ring.latest(64))]), W, H, t, meta=meta))

    for rect in before:
        push(rect)
    brain._seq_at_mutation, brain._changes_at_mutation = brain.ring.seq, brain.ring.changes
    for rect in after:
        push(rect)
    return brain


def test_a_caret_that_blinked_before_and_after_the_click_is_not_its_effect():
    assert brain_after_click([CARET, CARET, CARET], [CARET, CARET])._only_ambient_since_mutation()
    # One pixel of drift stays inside the margin.
    assert brain_after_click([CARET, CARET], [[401, 301, 2, 18]])._only_ambient_since_mutation()


@pytest.mark.parametrize(
    "before, after",
    [
        ([CARET, CARET], [CARET, [380, 420, 160, 14]]),  # a label appeared under the field
        ([CARET, CARET], [[700, 500, 2, 18]]),  # a caret somewhere else: the click moved focus
        ([CARET], [CARET]),  # seen once before: not yet known to change on its own
        ([[0, 0, W, H], [0, 0, W, H]], [[0, 0, W, H]]),  # a video or a scrolling page: cannot tell
        ([CARET, CARET], [None]),  # the client did not say where the frame changed
        ([CARET, CARET], [[]]),  # no rect to compare
        ([CARET, CARET], []),  # nothing changed at all: the plain no-change case, not this one
    ],
)
def test_anything_else_still_counts_as_a_change(before, after):
    assert not brain_after_click(before, after)._only_ambient_since_mutation()


def test_frames_that_fell_out_of_the_ring_are_not_guessed():
    brain = brain_after_click([CARET, CARET], [CARET])
    brain._changes_at_mutation -= 5  # more changes were counted than the ring still holds
    assert not brain._only_ambient_since_mutation()
    brain._seq_at_mutation = None
    assert not brain._only_ambient_since_mutation()
