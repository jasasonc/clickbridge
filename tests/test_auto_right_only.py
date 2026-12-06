from clickbridge.bridge import Bridge, Options
from clickbridge.keymap import build_keymap


def make(auto):
    return Bridge(Options(auto_right_only=auto), build_keymap(), keys=None)


def test_b_shifts_down_while_left_disconnected():
    b = make(True)
    assert b.key_for("right", "B") == "i"
    b.units["left"].connected = True
    assert b.key_for("right", "B") == build_keymap()["B"]


def test_off_by_default():
    assert make(False).key_for("right", "B") == build_keymap()["B"]


def test_other_buttons_unchanged():
    assert make(True).key_for("right", "A") == build_keymap()["A"]


def test_left_reconnect_restores_b():
    b = make(True)
    left = b.units["left"]
    left.connected = True
    assert b.key_for("right", "B") == build_keymap()["B"]
    left.connected = False
    assert b.key_for("right", "B") == "i"


def test_left_unit_absent_acts_like_right_only():
    b = Bridge(Options(auto_right_only=True, left=False), build_keymap(), keys=None)
    assert "left" not in b.units
    assert b.key_for("right", "B") == "i"


def test_left_b_never_changes():
    assert make(True).key_for("left", "B") == build_keymap()["B"]


def test_with_right_only_flag_both_units_use_shift_down():
    b = Bridge(Options(auto_right_only=True), build_keymap(right_only=True), keys=None)
    b.units["left"].connected = True
    assert b.key_for("right", "B") == "i"
    assert b.key_for("left", "B") == "i"
