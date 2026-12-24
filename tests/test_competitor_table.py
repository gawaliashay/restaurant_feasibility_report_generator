"""
Unit tests for the code-built competitor table (made-up google_local evidence).
"""


from src.workflow.report.competitor_table import build_competitor_table


def _place(title, reviews, **changes):
    extra = {"type": "Restaurant", "rating": 4.2, "reviews": reviews,
             "price": "₹400–600", "service_options": "dine-in, takeout"}
    extra.update(changes)
    return {"tool": "google_local", "title": title, "extra": extra}


def _rows(table):
    return [line for line in table.splitlines() if line.startswith("| ")][1:]  # skip header


def test_rows_are_established_places_most_reviewed_first():
    evidence = [
        _place("Small Cafe", 83),
        _place("Saandan", 1770),
        _place("Brand New Place", 19),
        {"tool": "tavily_search", "title": "Top 10 restaurants in Kothrud", "extra": {}},
    ]

    rows = _rows(build_competitor_table(evidence))
    assert build_competitor_table(evidence).startswith(
        "Established competitors (20+ Google reviews, complete listings): 2, most reviewed first. Prices: ₹400 to ₹600.")

    assert rows == [
        "| Saandan | Restaurant | 4.2 | 1,770 | ₹400–600 | dine-in, takeout |",
        "| Small Cafe | Restaurant | 4.2 | 83 | ₹400–600 | dine-in, takeout |",
    ]


def test_busy_places_with_incomplete_listings_are_named_below_the_table():
    evidence = [_place("Saandan", 1770), _place("Windmill", 3814, price=None)]

    table = build_competitor_table(evidence)

    assert "Windmill |" not in table
    assert table.endswith("Also busy nearby, with incomplete Google listings: Windmill (3,814 reviews).")


def test_duplicate_names_give_one_row_with_the_most_reviews():
    evidence = [_place("Saandan", 1500), _place("saandan ", 1770)]

    rows = _rows(build_competitor_table(evidence))

    assert len(rows) == 1
    assert "1,770" in rows[0]


def test_pipe_in_a_name_does_not_break_the_table():
    rows = _rows(build_competitor_table([_place("Kitchen | Bar", 50)]))

    assert rows[0].startswith("| Kitchen / Bar |")
    assert rows[0].count("|") == 7  # 6 columns


def test_at_most_ten_rows():
    evidence = [_place(f"Place {n}", 100 + n) for n in range(15)]

    assert len(_rows(build_competitor_table(evidence))) == 10


def test_no_table_when_no_place_has_a_complete_listing():
    assert build_competitor_table([_place("Windmill", 3814, price=None)]) == ""


def test_price_groups_use_the_top_of_each_price_range():
    evidence = [_place("Cheap", 300, price="₹200–400"), _place("Middle", 200, price="₹400–1,200"),
                _place("Fancy", 100, price="₹600–1,600")]

    table = build_competitor_table(evidence)

    assert ("Price groups (top of each price range): Budget (up to ₹600): Cheap. "
            "Mid (up to ₹1,200): Middle. Premium (above ₹1,200): Fancy.") in table


def test_price_without_numbers_counts_as_an_incomplete_listing():
    table = build_competitor_table([_place("Saandan", 1770), _place("Windmill", 3814, price="₹₹")])

    assert len(_rows(table)) == 1
    assert "incomplete Google listings: Windmill" in table


def test_place_without_services_still_gets_a_row():
    evidence = [_place("Garden Vadapav", 4731, service_options="")]
    assert _rows(build_competitor_table(evidence)) == [
        "| Garden Vadapav | Restaurant | 4.2 | 4,731 | ₹400–600 | not listed |"]


def test_review_highlights_are_listed_below_the_table():
    assert "Reviews Google highlights" not in build_competitor_table([_place("Saandan", 1770)])

    table = build_competitor_table([_place("Khidaki Vada", 225, review_highlight='"Amazing vada pav"'),
                                    _place("Saandan", 1770)])
    assert "| Review highlight" not in table              # no mostly-empty column
    assert '- Khidaki Vada: "Amazing vada pav"' in table
    assert "- Saandan:" not in table                       # no quote, not listed


def test_name_links_to_google_maps_when_there_is_a_link():
    place = {**_place("Garden Vadapav", 4731), "url": "https://www.google.com/maps?cid=1"}
    assert _rows(build_competitor_table([place]))[0].startswith(
        "| [Garden Vadapav](https://www.google.com/maps?cid=1) |")


def test_price_range_ignores_googles_one_rupee_floor():
    table = build_competitor_table([_place("Stall", 50, price="₹1–200"), _place("Fancy", 40, price="₹400–1,600")])
    assert "Prices: ₹200 to ₹1,600." in table
