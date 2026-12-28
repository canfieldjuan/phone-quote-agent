"""A year alone, a corrected year, and a name the read-back cannot say:
contract 6.3 (revision 35), section 12 item 33 (a) and (c). The admission
check alone, and then the real call session with the production menu and fixed
lines."""

import pytest
from test_another_question import heard, said_or_shown
from test_end_of_quote import Call, K, kinds
from test_vehicle_name_spoken import outcome, said

from phone_quote_agent.model_view import NameAcknowledged, Reason
from phone_quote_agent.session import AddOnOffer, Confirm, SetPackage, SetVehicleClass
from phone_quote_agent.vehicle_name import admit_name, read_back_says

JEEP = "It's a 2017 Grand Cherokee."
A_2018 = "Sorry, it's a 2018."
REPLY = "Sure, I've updated that for you!"


# --- (a) the admission check ---------------------------------------------------------


@pytest.mark.parametrize(
    ("held", "name", "prompts", "kept"),
    [
        # A corrected year, sent alone or with the held name, in either case.
        ("2017 Grand Cherokee", "2018", [JEEP, A_2018], "2018 Grand Cherokee"),
        ("2017 Grand Cherokee", "2018 Grand Cherokee", [JEEP, A_2018], "2018 Grand Cherokee"),
        ("2017 Grand Cherokee", "2018 grand cherokee", [JEEP, A_2018], "2018 Grand Cherokee"),
        ("2017 Grand Cherokee", " 2018  GRAND cherokee ", [JEEP, A_2018], "2018 Grand Cherokee"),
        # A held name with no year gets one.
        ("Grand Cherokee", "2018", ["A Grand Cherokee.", "It's a 2018."], "2018 Grand Cherokee"),
        (
            "Grand Cherokee",
            "2018 Grand Cherokee",
            ["A Grand Cherokee.", "It's a 2018."],
            "2018 Grand Cherokee",
        ),
        # A held name that is a year alone is replaced.
        ("2017", "2018", ["A 2017.", A_2018], "2018"),
        # The held name's year said last is replaced too, and the new one goes in front.
        (
            "Jeep Cherokee 2017",
            "2018",
            ["It's a Jeep Cherokee, 2017.", "Sorry, a 2018."],
            "2018 Jeep Cherokee",
        ),
        (
            "Jeep Cherokee 2017",
            "2018 Jeep Cherokee",
            ["It's a Jeep Cherokee, 2017.", "Sorry, a 2018."],
            "2018 Jeep Cherokee",
        ),
        # Its first word is its year when both are years.
        ("2017 Cherokee 2016", "2018", ["A 2017 Cherokee 2016.", A_2018], "2018 Cherokee 2016"),
        # The same year again changes nothing.
        ("2017 Grand Cherokee", "2017", [JEEP], "2017 Grand Cherokee"),
        # Exactly six words in the result.
        ("a b c d e", "2018", ["a b c d e", A_2018], "2018 a b c d e"),
        ("2017 a b c d e", "2018", ["2017 a b c d e", A_2018], "2018 a b c d e"),
        # A hyphen in the held name stays as it was kept.
        ("Ford F-150", "2018", ["A Ford F-150.", A_2018], "2018 Ford F-150"),
        # The two are compared word by word: "F150" and "F-150" are the same
        # two words, and the held name's own spelling is the one kept.
        ("2017 Ford F-150", "2018 Ford F150", ["A 2017 Ford F-150.", A_2018], "2018 Ford F-150"),
        ("2017 Ford F-150", "2018 ford f 150", ["A 2017 Ford F-150.", A_2018], "2018 Ford F-150"),
        ("2017 Ford F150", "2018 Ford F-150", ["A 2017 Ford F150.", A_2018], "2018 Ford F150"),
        (
            "2017 Mercedes-Benz",
            "2018 Mercedes Benz",
            ["A 2017 Mercedes-Benz.", A_2018],
            "2018 Mercedes-Benz",
        ),
        # A year in front is the held name's year when a hyphen joins it
        # to the name too.
        ("2017-Grand Cherokee", "2018", ["A 2017-Grand Cherokee.", A_2018], "2018 Grand Cherokee"),
        (
            "2017-Grand Cherokee",
            "2018 Grand Cherokee",
            ["A 2017-Grand Cherokee.", A_2018],
            "2018 Grand Cherokee",
        ),
        ("F-150 2017", "2018", ["An F-150 2017.", A_2018], "2018 F-150"),
        # A year is a word that stands by itself. A model that ends in such
        # digits is no year, said as one word or with a hyphen, so the model
        # is kept whole (found in review: "your 2018 Honda S").
        ("Honda S2000", "2018", ["It's a Honda S2000.", A_2018], "2018 Honda S2000"),
        ("Honda S2000", "2018 Honda S2000", ["It's a Honda S2000.", A_2018], "2018 Honda S2000"),
        ("Mazda B2000", "2018", ["A Mazda B2000.", A_2018], "2018 Mazda B2000"),
        ("Mazda B-2000", "2018", ["A Mazda B-2000.", A_2018], "2018 Mazda B-2000"),
        ("2004 Honda S2000", "2018", ["A 2004 Honda S2000.", A_2018], "2018 Honda S2000"),
        ("2004-Honda S2000", "2018", ["A 2004-Honda S2000.", A_2018], "2018 Honda S2000"),
        ("Ford F2017", "2018", ["A Ford F2017.", A_2018], "2018 Ford F2017"),
        # The cost of that: behind a hyphen the held name's year is not seen
        # as one, and it stays.
        (
            "Grand Cherokee-2017",
            "2018",
            ["A Grand Cherokee-2017.", A_2018],
            "2018 Grand Cherokee-2017",
        ),
        # Behind a space it is the year, also after a model with a hyphen.
        ("Mazda B-2000 1985", "1986", ["A Mazda B-2000 1985.", "An 1986."], "1986 Mazda B-2000"),
        # So is the new one.
        ("2017 Grand Cherokee", "2018-Grand Cherokee", [JEEP, A_2018], "2018 Grand Cherokee"),
        # A model number that is not a year is no year: nothing is taken out.
        ("Ford F-150", "2018 Ford F-150", ["A Ford F-150.", A_2018], "2018 Ford F-150"),
    ],
)
def test_a_year_beside_the_held_name_is_kept_as_the_year_and_that_name(held, name, prompts, kept):
    assert admit_name(name, prompts, held=held) == kept


@pytest.mark.parametrize(
    ("held", "name", "prompts"),
    [
        # No prompt holds the year.
        ("2017 Grand Cherokee", "2018", [JEEP]),
        ("2017 Grand Cherokee", "2018 Grand Cherokee", [JEEP]),
        ("2017 Grand Cherokee", "2018", [JEEP, "Sorry, it's a 20180."]),
        # The result would have seven words.
        ("a b c d e f", "2018", ["a b c d e f", A_2018]),
        ("a b c d e f", "2018 a b c d e f", ["a b c d e f", A_2018]),
        # A character outside the five kinds.
        ("2017 Grand Cherokee", "2018\tGrand Cherokee", [JEEP, A_2018]),
        # A hyphen with nothing on one side, beside the year.
        ("2017", "2018 -", ["A 2017.", A_2018]),
        ("2017 Ford F-150", "2018 Ford F-150-", ["A 2017 Ford F-150.", A_2018]),
        # A name with nothing but a joiner beside the year.
        ("2017 Grand Cherokee", "2018-", [JEEP, A_2018]),
        ("2017 Grand Cherokee", "-2018", [JEEP, A_2018]),
        # Other digits are other words.
        ("2017 Ford F-150", "2018 Ford F-15 0", ["A 2017 Ford F-150.", A_2018]),
        ("2017 Ford F-150", "2018 Ford F-1500", ["A 2017 Ford F-150.", A_2018]),
    ],
)
def test_a_year_that_cannot_be_kept_is_not_used(held, name, prompts):
    assert admit_name(name, prompts, held=held) is None


@pytest.mark.parametrize(
    ("held", "name", "prompts", "kept"),
    [
        # A year followed by other words is judged as any name is.
        ("2017 Grand Cherokee", "2018 Wagoneer", [JEEP, "No, a 2018 Wagoneer."], "2018 Wagoneer"),
        ("2017 Grand Cherokee", "2018 Wagoneer", [JEEP, "A Wagoneer.", "No.", A_2018], None),
        # So is a year in front of only a part of the held name.
        ("2017 Grand Cherokee", "2018 Cherokee", [JEEP, A_2018], None),
        ("2017 Grand Cherokee", "2018 Grand Cherokee Limited", [JEEP, A_2018], None),
        # Neither is a year, so each is the whole name.
        ("Grand Cherokee", "1899", ["A Grand Cherokee.", "An 1899."], "1899"),
        ("Grand Cherokee", "2100", ["A Grand Cherokee.", "A 2100."], "2100"),
        ("Grand Cherokee", "20180", ["A Grand Cherokee.", "A 20180."], "20180"),
        # A year after the name is not the form: it is kept as it was sent
        # when two prompts in a row hold it, and the year is not moved.
        (
            "Grand Cherokee",
            "Grand Cherokee 2018",
            ["A Grand Cherokee.", A_2018],
            "Grand Cherokee 2018",
        ),
        ("Grand Cherokee", "Grand Cherokee 2018", ["A Grand Cherokee.", "No.", A_2018], None),
        # The held name's own year is not a new one.
        ("Jeep Cherokee 2017", "2018 Jeep Cherokee 2017", ["A Jeep Cherokee 2017.", A_2018], None),
    ],
)
def test_any_other_name_is_judged_as_a_name_is(held, name, prompts, kept):
    assert admit_name(name, prompts, held=held) == kept
    if kept is None or " " in name:
        assert admit_name(name, prompts) == kept


def test_with_no_name_held_a_year_is_the_whole_name():
    assert admit_name("2018", [A_2018]) == "2018"
    assert admit_name("2018", [A_2018], held=None) == "2018"
    assert admit_name("2018 Grand Cherokee", [JEEP, A_2018]) is None


@pytest.mark.parametrize(
    ("name", "whole"),
    [
        ("Wagoneer", True),
        ("Grand Cherokee", True),
        ("2018 Grand Cherokee", False),
        ("Ford F-150", False),
        ("O'Brien Special", False),
        ("2018", False),
        ("Cherokee 2017", False),
    ],
)
def test_the_read_back_says_a_name_whole_only_when_it_leaves_nothing_out(name, whole):
    assert read_back_says(name) is whole


# --- (a) at the call session ---------------------------------------------------------


def named(name, prompt, vehicle_class="suv"):
    call = Call()
    said(call, name, prompt, vehicle_class=vehicle_class)
    assert call.session.vehicle_name == name
    return call


@pytest.mark.parametrize("sent", ["2018", "2018 Grand Cherokee", "2018 grand cherokee"])
def test_a_corrected_year_for_the_held_class_keeps_the_rest_of_the_name(sent):
    call = named("2017 Grand Cherokee", JEEP)
    says = call.turn([SetVehicleClass("suv", sent)], REPLY, caller_text=A_2018)
    assert call.session.vehicle_name == "2018 Grand Cherokee"
    result = outcome(call)
    assert (result.accepted, result.reason, result.name_used) == (True, Reason.NO_OP, True)
    assert heard(says)[0] == (K.CHANGE_ACKNOWLEDGED, "Got it, your 2018 Grand Cherokee.")


def test_a_held_name_with_no_year_gets_one():
    call = named("Grand Cherokee", "A Grand Cherokee.")
    call.turn([SetVehicleClass("suv", "2018")], caller_text="It's a 2018.")
    assert call.session.vehicle_name == "2018 Grand Cherokee"


def test_a_year_said_last_is_replaced_and_the_new_one_goes_in_front():
    for sent in ("2018", "2018 Jeep Cherokee"):
        call = named("Jeep Cherokee 2017", "It's a Jeep Cherokee, 2017.")
        call.turn([SetVehicleClass("suv", sent)], caller_text="Sorry, a 2018.")
        assert call.session.vehicle_name == "2018 Jeep Cherokee"


def test_a_year_no_prompt_holds_is_not_used_and_the_held_name_stays():
    call = named("2017 Grand Cherokee", JEEP)
    says = call.turn([SetVehicleClass("suv", "2018")], REPLY, caller_text="Sorry, a newer one.")
    assert call.session.vehicle_name == "2017 Grand Cherokee"
    assert outcome(call).name_used is False
    # Nothing changed, so the reply is spoken.
    assert said_or_shown(call, REPLY)
    assert K.CHANGE_ACKNOWLEDGED not in kinds(says)


def test_a_year_that_would_make_seven_words_is_not_used_and_the_held_name_stays():
    six = "Jeep Grand Cherokee Trail Hawk Edition"
    call = named(six, f"A {six}.")
    call.turn([SetVehicleClass("suv", "2018")], caller_text=A_2018)
    assert call.session.vehicle_name == six
    assert outcome(call).name_used is False


def test_a_year_beside_another_class_is_the_whole_name():
    call = named("2017 Grand Cherokee", JEEP)
    call.turn([SetVehicleClass("van", "2018")], caller_text="Sorry, it's a van, a 2018.")
    assert call.session.vehicle_name == "2018"
    result = outcome(call)
    assert (result.accepted, result.reason, result.name_used) == (True, Reason.CHANGED, True)


def test_a_year_when_the_call_holds_no_name_is_the_whole_name():
    call = Call().vehicle_only()
    call.turn([SetVehicleClass("suv", "2018")], caller_text="It's a 2018.")
    assert call.session.vehicle_name == "2018"


def test_a_year_and_other_words_replace_the_held_name_only_when_said_together():
    call = named("2017 Grand Cherokee", JEEP)
    call.turn([SetVehicleClass("suv", "2018 Wagoneer")], caller_text="No, a Wagoneer.")
    assert call.session.vehicle_name == "2017 Grand Cherokee"
    call.turn([SetVehicleClass("suv", "2018 Wagoneer")], caller_text="A 2018 Wagoneer.")
    assert call.session.vehicle_name == "2018 Wagoneer"


def test_the_plan_and_the_applied_name_agree_on_a_corrected_year():
    # A price answer of the same response uses the name the response leaves.
    from phone_quote_agent.session import SayPrice

    call = named("2017 Grand Cherokee", JEEP)
    says = call.turn(
        [SayPrice("full"), SetVehicleClass("suv", "2018")],
        caller_text=A_2018 + " How much is the full detail?",
    )
    assert (
        K.PRICE,
        "Full detail for your 2018 Grand Cherokee is one hundred seventy dollars.",
    ) in heard(says)


def test_a_held_year_joined_by_a_hyphen_is_replaced_not_doubled():
    """Found in review: the acknowledgement and the price answers spoke both
    years."""
    call = Call()
    call.turn([SetVehicleClass("suv", "2017-Grand Cherokee")], caller_text="A 2017-Grand Cherokee.")
    assert call.session.vehicle_name == "2017-Grand Cherokee"
    says = call.turn([SetVehicleClass("suv", "2018")], caller_text=A_2018)
    assert call.session.vehicle_name == "2018 Grand Cherokee"
    assert not any("2017" in text for _, text in heard(says))


@pytest.mark.parametrize(
    ("vehicle_class", "held", "prompt"),
    [
        ("sedan", "Honda S2000", "It's a Honda S2000."),
        ("truck", "Mazda B2000", "It's a Mazda B2000."),
        ("truck", "Mazda B-2000", "It's a Mazda B-2000."),
    ],
)
def test_a_model_that_ends_like_a_year_is_heard_whole_beside_a_new_year(
    vehicle_class, held, prompt
):
    """Driven in review: "It's a Honda S2000." and then "It's a 2018." was
    heard as "your 2018 Honda S"."""
    call = Call()
    call.turn([SetVehicleClass(vehicle_class, held)], caller_text=prompt)
    assert call.session.vehicle_name == held
    says = call.turn([SetVehicleClass(vehicle_class, "2018")], caller_text=A_2018)
    assert call.session.vehicle_name == f"2018 {held}"
    assert heard(says)[0] == (K.CHANGE_ACKNOWLEDGED, f"Got it, your 2018 {held}.")


def test_a_new_year_is_a_year_only_when_it_stands_by_itself():
    # "2018s" and "2018Grand" are no year in front of the held name, so each
    # is judged as a name is: its words were not said together.
    for sent in ("2018s", "2018Grand Cherokee"):
        assert admit_name(sent, [JEEP, A_2018], held="2017 Grand Cherokee") is None, sent


def test_the_other_spelling_of_the_held_name_still_corrects_the_year():
    """Driven in review: the call holds "2017 Ford F-150", the caller says
    "Sorry, it's a 2018.", and the model sends "2018 Ford F150"."""
    call = Call()
    call.turn([SetVehicleClass("truck", "2017 Ford F-150")], caller_text="It's a 2017 Ford F-150.")
    assert call.session.vehicle_name == "2017 Ford F-150"
    call.turn([SetVehicleClass("truck", "2018 Ford F150")], caller_text=A_2018)
    assert call.session.vehicle_name == "2018 Ford F-150"
    says = call.turn([SetPackage("exterior")])
    [price_line] = [text for kind, text in heard(says) if kind is K.PRICE_LINE]
    assert "for your 2018 Ford F-150 is " in price_line
    assert not said_or_shown(call, "2017 Ford F-150 is")


def test_a_later_proposal_reads_the_name_the_earlier_ones_of_its_response_leave():
    from phone_quote_agent.session import SayPrice

    call = Call()
    says = call.turn(
        [
            SetVehicleClass("suv", "Grand Cherokee"),
            SetVehicleClass("suv", "2018"),
            SayPrice("full"),
        ],
        caller_text="A Grand Cherokee, a 2018. How much is the full detail?",
    )
    assert call.session.vehicle_name == "2018 Grand Cherokee"
    assert (
        K.PRICE,
        "Full detail for your 2018 Grand Cherokee is one hundred seventy dollars.",
    ) in heard(says)


# --- (c) with the read-back as the next speech ------------------------------------


def at_add_on_question(name=None, prompt="An SUV.", vehicle_class="suv"):
    call = Call()
    said(call, name, prompt, vehicle_class=vehicle_class)
    call.turn([SetPackage("exterior")])
    call.turn([])
    assert call.session.add_on_offer is AddOnOffer.ASKED
    assert call.session.vehicle_name == name
    return call


def frozen(call):
    return call.session.version, dict(call.session.snapshots)


def confirms(call, version, snapshots):
    """Nothing of the quote changed, and a yes to the read-back confirms it."""
    assert (call.session.version, call.session.snapshots) == (version, snapshots)
    assert not said_or_shown(call, REPLY)
    call.turn([Confirm(version)], caller_text="Yes.")
    assert call.results(1) == [(True, Reason.CONFIRMED)]


def test_a_name_the_read_back_says_whole_is_heard_in_the_read_back_alone():
    call = at_add_on_question()
    version, snapshots = frozen(call)
    says = call.turn(
        [SetVehicleClass("suv", "Wagoneer")], REPLY, caller_text="No thanks. It's a Wagoneer."
    )
    assert kinds(says) == [K.READ_BACK]
    assert "for your Wagoneer," in says[0].text
    confirms(call, version, snapshots)


def test_a_name_with_a_hyphen_is_acknowledged_and_then_the_read_back_says_the_label():
    call = at_add_on_question(prompt="A pickup.", vehicle_class="truck")
    version, snapshots = frozen(call)
    says = call.turn(
        [SetVehicleClass("truck", "Ford F-150")],
        REPLY,
        caller_text="No thanks. It's a Ford F-150.",
    )
    assert kinds(says) == [K.CHANGE_ACKNOWLEDGED, K.READ_BACK]
    assert says[0].text == "Got it, your Ford F-150."
    assert "for your pickup truck," in says[1].text and "F-150" not in says[1].text
    confirms(call, version, snapshots)


def test_a_corrected_year_is_acknowledged_and_then_the_read_back_leaves_the_year_out():
    call = at_add_on_question("2017 Grand Cherokee", JEEP)
    version, snapshots = frozen(call)
    says = call.turn([SetVehicleClass("suv", "2018")], REPLY, caller_text="No thanks. " + A_2018)
    assert kinds(says) == [K.CHANGE_ACKNOWLEDGED, K.READ_BACK]
    assert says[0].text == "Got it, your 2018 Grand Cherokee."
    assert "for your Grand Cherokee," in says[1].text and "2018" not in says[1].text
    confirms(call, version, snapshots)


def test_the_note_for_that_acknowledgement_holds_no_name_and_no_part_of_the_quote():
    call = at_add_on_question(prompt="A pickup.", vehicle_class="truck")
    call.turn([SetVehicleClass("truck", "Ford F-150")], caller_text="No thanks. A Ford F-150.")
    markers = [e for e in call.session.view if isinstance(e, NameAcknowledged)]
    assert markers == [NameAcknowledged()]


def test_a_price_line_next_still_acknowledges_a_name_the_read_back_could_not_say():
    call = named("Ford F-150", "A Ford F-150.", vehicle_class="truck")
    says = call.turn([SetPackage("exterior"), SetVehicleClass("truck", "2018")], caller_text=A_2018)
    # A change of the quote beside it: the price line is the next speech.
    assert K.PRICE_LINE in kinds(says)
    assert "2018 Ford F-150" in " ".join(say.text for say in says)
