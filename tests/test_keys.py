"""The uinput backend must not register pseudo key codes."""
import pytest

evdev = pytest.importorskip("evdev")  # CI installs .[dev] only, evdev comes from .[uinput]

from clickbridge.keys import uinput_key_codes  # noqa: E402


def test_key_codes_exclude_pseudo_codes():
    codes = uinput_key_codes()
    assert codes, "no key codes collected"
    assert max(codes) < evdev.ecodes.KEY_MAX
    assert evdev.ecodes.KEY_CNT not in codes
    assert evdev.ecodes.KEY_MAX not in codes
    assert evdev.ecodes.KEY_RESERVED not in codes


def test_letters_and_arrows_are_present():
    codes = set(uinput_key_codes())
    for name in ("KEY_K", "KEY_I", "KEY_LEFT", "KEY_RIGHT", "KEY_UP", "KEY_F5"):
        assert getattr(evdev.ecodes, name) in codes
