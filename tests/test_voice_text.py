import pytest

from helpdesk.voice import fix_employee_ids, speakable


@pytest.mark.parametrize("spoken", ["E102", "E-102", "E 1 0 2", "e one oh two", "E, one zero two", "E 102"])
def test_spoken_ids_are_normalised(spoken):
    assert fix_employee_ids(f"Leave for {spoken}?") == "Leave for E102?"


def test_other_words_are_untouched():
    text = "Please one more time, are two laptops allowed?"
    assert fix_employee_ids(text) == text


def test_speakable_drops_screen_only_text():
    text = "- **E102** has 16 days left [LEAVE-1].\n- PAN: [REDACTED PAN]"
    assert speakable(text) == "E 1 0 2 has 16 days left.\nPAN: hidden pan"
