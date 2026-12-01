import pytest

from scenarios.generate_final import _check_intent


def test_repeated_question_is_rejected_even_with_punctuation_changes() -> None:
    conversation = {
        "opening_message": "Where is my order?",
        "followups": ["Where is my order!"],
    }
    with pytest.raises(ValueError, match="repeats"):
        _check_intent(conversation, "order_status", "shopper")


def test_relevant_clarification_is_allowed() -> None:
    conversation = {
        "opening_message": "Can you find my order?",
        "followups": ["It was a blue mug from that shop."],
    }
    _check_intent(conversation, "find_order", "shopper")
