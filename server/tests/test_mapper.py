"""The mapper is plain rules, so it is tested with hand-made spans (no model needed)."""
import re

from observations.mapper import spans_to_drafts


def spans_for(text, tagged):
    """tagged: [(words, TAG, confidence)] in order of appearance in the text."""
    spans, position = [], 0
    for words, tag, confidence in tagged:
        start = text.index(words, position)
        spans.append({"tag": tag, "text": words, "start": start, "end": start + len(words), "confidence": confidence})
        position = start + len(words)
    return spans


def map_text(text, tagged):
    return spans_to_drafts(text, spans_for(text, tagged))


def test_two_items_get_the_right_colours():
    text = "The suspect carried a black backpack and wore a blue hoodie"
    drafts, unmapped = map_text(text, [("black", "COLOUR", .9), ("backpack", "OBJECT", .95),
                                       ("blue", "COLOUR", .9), ("hoodie", "CLOTHING", .99)])
    assert len(drafts) == 2 and not unmapped
    backpack, hoodie = drafts
    assert backpack.object_class == "backpack" and backpack.attributes["colour"]["value"] == "black"
    assert hoodie.object_class == "person"
    assert hoodie.attributes["upper_type"]["value"] == "hoodie"
    assert hoodie.attributes["upper_colour"]["value"] == "blue"
    assert not backpack.is_negated and not hoodie.is_negated


def test_blue_hoodie_and_black_backpack_never_becomes_black_hoodie():
    text = "A blue hoodie and black backpack"
    drafts, _ = map_text(text, [("blue", "COLOUR", .9), ("hoodie", "CLOTHING", .9),
                                ("black", "COLOUR", .9), ("backpack", "OBJECT", .9)])
    assert drafts[0].attributes["upper_colour"]["value"] == "blue"
    assert drafts[1].attributes["colour"]["value"] == "black"


def test_a_negated_description_is_marked():
    text = "He was not carrying a bag"
    drafts, _ = map_text(text, [("bag", "OBJECT", .9)])
    assert len(drafts) == 1
    assert drafts[0].is_negated is True
    assert drafts[0].attributes["carried"]["value"] == "bag"


def test_but_ends_a_negation():
    text = "He was not wearing a helmet but he had a red jacket"
    drafts, _ = map_text(text, [("helmet", "CLOTHING", .9), ("red", "COLOUR", .9), ("jacket", "CLOTHING", .9)])
    helmet, jacket = drafts
    assert helmet.is_negated and not jacket.is_negated


def test_doubt_is_marked_and_synonyms_are_translated():
    text = "He had maybe a gray rucksack"
    drafts, _ = map_text(text, [("gray", "COLOUR", .8), ("rucksack", "OBJECT", .9)])
    assert drafts[0].object_class == "backpack"
    assert drafts[0].attributes["colour"]["value"] == "grey"
    assert drafts[0].is_uncertain


def test_two_colours_make_mixed_and_an_unknown_word_makes_unknown():
    drafts, _ = map_text("a black and white striped shirt", [("black", "COLOUR", .9), ("white", "COLOUR", .9), ("shirt", "CLOTHING", .9)])
    assert drafts[0].attributes["upper_colour"]["value"] == "mixed"
    drafts, _ = map_text("a beige jacket", [("beige", "COLOUR", .9), ("jacket", "CLOTHING", .9)])
    assert drafts[0].attributes["upper_colour"]["value"] == "unknown"


def test_vehicles_and_lower_clothing_and_headwear():
    text = "A white van, black jeans and a red helmet"
    drafts, _ = map_text(text, [("white", "COLOUR", .9), ("van", "VEHICLE", .9), ("black", "COLOUR", .9),
                                ("jeans", "CLOTHING", .9), ("red", "COLOUR", .9), ("helmet", "CLOTHING", .9)])
    assert [d.object_class for d in drafts] == ["car", "person", "person"]
    assert drafts[1].attributes["lower_type"]["value"] == "trousers"
    assert drafts[2].attributes["headwear"]["value"] == "helmet"


def test_things_outside_the_taxonomy_are_reported_not_dropped():
    drafts, unmapped = map_text("He held a knife", [("knife", "OBJECT", .9)])
    assert drafts == [] and unmapped[0]["text"] == "knife"


def test_positions_point_at_the_exact_words_and_names_are_never_copied():
    text = "Ravi wore a blue hoodie"
    drafts, _ = map_text(text, [("Ravi", "PERSON", .9), ("blue", "COLOUR", .9), ("hoodie", "CLOTHING", .9)])
    assert len(drafts) == 1
    assert text[drafts[0].text_start:drafts[0].text_end] == "blue hoodie"
    assert "Ravi" not in str(drafts[0])


def test_a_colour_in_one_sentence_is_not_joined_to_an_item_in_the_next():
    text = "He wore blue. A hoodie was found."
    drafts, _ = map_text(text, [("blue", "COLOUR", .9), ("hoodie", "CLOTHING", .9)])
    assert "upper_colour" not in drafts[0].attributes


def test_a_tote_bag_is_one_bag_not_two():
    text = "A woman with a red tote bag walked past"
    drafts, unmapped = map_text(text, [("red", "COLOUR", .9), ("tote", "OBJECT", .8), ("bag", "OBJECT", .9)])
    assert len(drafts) == 1 and not unmapped
    assert drafts[0].attributes["carried"]["value"] == "bag"
    assert drafts[0].attributes["carried_colour"]["value"] == "red"
    assert text[drafts[0].text_start : drafts[0].text_end] == "red tote bag"  # the highlight covers all of it


def test_two_different_bags_stay_two_bags():
    text = "He had a red tote and a black backpack"
    drafts, _ = map_text(text, [("red", "COLOUR", .9), ("tote", "OBJECT", .8), ("black", "COLOUR", .9),
                                ("backpack", "OBJECT", .9)])
    assert len(drafts) == 2


def test_a_hat_keeps_its_colour():
    text = "he had a black cap pulled down low"
    drafts, _ = map_text(text, [("black", "COLOUR", .9), ("cap", "CLOTHING", .9)])
    assert drafts[0].attributes["headwear"]["value"] == "hat"
    assert drafts[0].attributes["headwear_colour"]["value"] == "black"
