"""Unit tests for pipeline/nbsp.py (no-break spaces) and the no-break-space handling of merge_text.py.

    .venv/Scripts/python -I -m unittest discover -s pipeline/tests -v

Every case is a phrase met in Vols. 1-2. In the expected strings "~" stands for "&#160;".
"""
import os
import sys
import unittest
from collections import defaultdict

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import merge_text  # noqa: E402
import nbsp  # noqa: E402


def page(body):
    return f'<html><head><title>T</title></head><body>{body}</body></html>'


def run(text, report=None):
    """The paragraph text after nbsp.process, with &#160; shown as "~"."""
    html = nbsp.process(page(f"<p>{text}</p>"), "Test.xhtml", report if report is not None else defaultdict(list))
    inner = html.split("<p>", 1)[1].rsplit("</p>", 1)[0]
    return inner.replace("&#160;", "~")


def nb(s):
    return s.replace("~", "&#160;")


class Case(unittest.TestCase):
    def check(self, text, expected):
        self.assertEqual(run(nb(text)), expected, msg=f"input: {text!r}")

    def unchanged(self, text):
        self.check(text, text)


class Initials(Case):
    def test_place(self):
        self.check("all to a Divine Providence, R. I.", "all to a Divine Providence, R.~I.")

    def test_name(self):
        self.check("with H. P. Lovecraft’s fiction", "with H.~P.~Lovecraft’s fiction")

    def test_three_initials(self):
        self.check("did not include my daughter L. D. C.? Later", "did not include my daughter L.~D.~C.? Later")

    def test_upper_case(self):
        self.check("H. P. LOVECRAFT", "H.~P.~LOVECRAFT")

    def test_place_then_sentence_not_joined(self):
        # R. I. at the end of a sentence: the chain is joined, the next sentence is not
        self.check("Providence, R. I. The next day", "Providence, R.~I. The next day")

    def test_degree_then_sentence_not_joined(self):
        self.check("A. B. &amp; professional M. D. He was an author",
                   "A.~B. &amp; professional M.~D. He was an author")

    def test_latin_inscription(self):
        # L. CAELIO is praenomen + name (joined); S. D. is "salutem dicit", not joined to SI.
        self.check("L. CAELIO. S. D. SI. TV. VALES.", "L.~CAELIO. S.~D. SI. TV. VALES.")

    def test_four_initials_before_surname(self):
        # Dunsany: the chain is not a place abbreviation, so the surname is joined too
        self.check("Edward J. M. D. Plunkett’s", "Edward J.~M.~D.~Plunkett’s")


class Numeral(Case):
    def test_regnal_numbers(self):
        self.check("the murder’d Louis XVI, whom", "the murder’d Louis~XVI, whom")
        self.check("finally King George IV) was", "finally King George~IV) was")
        self.check("from Shakespeare’s Richard II", "from Shakespeare’s Richard~II")
        self.check("was Pope Leo VI. Accordingly", "was Pope Leo~VI. Accordingly")

    def test_numbered_labels(self):
        self.check("splendour—. Act III—A wretched", "splendour—. Act~III—A wretched")
        self.check("DeBry—Plate XII of Pigafetta’s", "DeBry—Plate~XII of Pigafetta’s")
        self.check("part in Book V which I had", "part in Book~V which I had")

    def test_one_letter_numeral(self):
        self.check("change a George V for a Richard", "change a George~V for a Richard")
        self.check("disabled—Class V Div. G. without", "disabled—Class~V Div.~G. without")
        # before a sentence word "V." is a numeral, not an initial
        self.check("subject of H.~M.~George V. In early", "subject of H.~M.~George~V. In early")
        self.check("myself in Class V. Div. G.—totally", "myself in Class~V. Div.~G.—totally")

    def test_v_as_middle_initial(self):
        self.check("with Winifred V. Jackson; the", "with Winifred V.~Jackson; the")
        self.unchanged("with Winifred V.~Jackson; the")
        self.unchanged("I took David V. and Sir Richard")

    def test_pronoun_i_not_a_numeral(self):
        self.unchanged("and Then I went home")


class Ampersand(Case):
    def test_railway(self):
        self.check("Mine was N. Y. N. H. &amp; H.; his was", "Mine was N.~Y.~N.~H.~&amp;~H.; his was")

    def test_railway_then_title(self):
        # H. R. (Hudson River) is not a person's initials: "Mme." is not joined to it
        self.check("his was N. Y. C. &amp; H. R. Mme. Greene bade",
                   "his was N.~Y.~C.~&amp;~H.~R. Mme.~Greene bade")

    def test_words_around_ampersand_untouched(self):
        self.unchanged("Lovecraft &amp; Moe")


class MiddleInitial(Case):
    def test_first_name_space_stays(self):
        self.check("I respect James F. Morton, Jr., no matter", "I respect James F.~Morton, Jr., no matter")

    def test_leading_initial(self):
        self.check("a personal call from Mr. W. Paul Cook, amateur",
                   "a personal call from Mr.~W.~Paul Cook, amateur")

    def test_leading_initial_alone(self):
        self.check("the works of A. Conan Doyle being", "the works of A.~Conan Doyle being")

    def test_contents_upper_case(self):
        self.check("JAMES F. MORTON / FEBRUARY 10, 1923", "JAMES F.~MORTON / FEBRUARY~10, 1923")

    def test_roman_names(self):
        self.check("Romans such as M. Tullius Cicero, T. Pomponius Atticus",
                   "Romans such as M.~Tullius Cicero, T.~Pomponius Atticus")

    def test_monsieur(self):
        self.check("the epistles of M. Mérimée, nor", "the epistles of M.~Mérimée, nor")

    def test_after_title_and_first_name(self):
        self.check("the Mrs. Sonia H. Greene whose", "the Mrs.~Sonia H.~Greene whose")

    def test_function_word_before(self):
        self.check("By L. Theobald, Jun.", "By L.~Theobald, Jun.")

    def test_sentence_start_after_initial(self):
        # "V." is not joined to "In" as an initial (the Numeral rule joins "George~V." instead)
        self.check("King George V. In the evening", "King George~V. In the evening")
        self.unchanged("a Capital M. However, the rest")

    def test_pronoun_i_not_an_initial(self):
        self.unchanged("as did Sonny and I. Loveman came")


class Forename(Case):
    def test_abbreviated_first_names(self):
        self.check("Fritter and Geo. Schilling. The story", "Fritter and Geo.~Schilling. The story")
        self.check("English. Chas. Dickens I cannot bear", "English. Chas.~Dickens I cannot bear")
        self.check("the publisher Wm. Goddard, whose", "the publisher Wm.~Goddard, whose")
        self.check("(for Saml. Fraunces’ painting", "(for Saml.~Fraunces’ painting")
        self.check("such inscriptions as “Tho. Lovecraft, Gent. His Book, 1787”",
                   "such inscriptions as “Tho.~Lovecraft, Gent. His Book, 1787”")
        self.check("Thos. Lovecraft", "Thos.~Lovecraft")

    def test_abbreviated_first_name_before_initial(self):
        self.check("To the Rev.~Jas. T.~Pyke—United", "To the Rev.~Jas.~T.~Pyke—United")
        self.check("my main standby is Robt. B. Thomas’s old", "my main standby is Robt.~B.~Thomas’s old")


class Title(Case):
    def test_titles(self):
        self.check("Miss Hefner and Mr. Fritter.", "Miss Hefner and Mr.~Fritter.")
        self.check("for Dr. Long works like a slave", "for Dr.~Long works like a slave")
        self.check("the anthologist Prof. Raymond’s", "the anthologist Prof.~Raymond’s")

    def test_title_before_initial(self):
        self.check("seen Mrs. G.’s paper", "seen Mrs.~G.’s paper")
        self.check("and Mrs. F. C. Clark, to both", "and Mrs.~F.~C.~Clark, to both")

    def test_upper_case_title(self):
        self.check("MRS. ANNE TILLERY RENSHAW / AUGUST", "MRS.~ANNE TILLERY RENSHAW / AUGUST")
        self.check("MRS. F. C. CLARK / MARCH 18, 1924", "MRS.~F.~C.~CLARK / MARCH~18, 1924")

    def test_right_honourable(self):
        self.check("Dedicated to the Rt. Hon. Rheinhart Kleiner, Gent.",
                   "Dedicated to the Rt.~Hon.~Rheinhart Kleiner, Gent.")

    def test_more_titles(self):
        self.check("that of Ld. Byron’s verse", "that of Ld.~Byron’s verse")
        self.check("On Genl. Robert Edward Lee", "On Genl.~Robert Edward Lee")
        self.check("examination, Maj. Augustus W. Calder, has", "examination, Maj.~Augustus W.~Calder, has")
        self.check("the brother of Pres. Lowell of Harvard", "the brother of Pres.~Lowell of Harvard")
        self.check("of displacing Sig. Caruso as", "of displacing Sig.~Caruso as")


class Saint(Case):
    def test_saint_after_lower_case_or_punctuation(self):
        self.check("from St. Augustine to Quebec.", "from St.~Augustine to Quebec.")
        self.check("Charleston, St. Augustine, and", "Charleston, St.~Augustine, and")
        self.check("the Cathedral of St. John the Divine", "the Cathedral of St.~John the Divine")

    def test_saint_after_sentence_word(self):
        self.check("tie-wig? And St. Michael’s churchyard", "tie-wig? And St.~Michael’s churchyard")
        self.check("Loveman, Bishop St. John of Bushwick", "Loveman, Bishop St.~John of Bushwick")

    def test_street_ending_a_sentence_kept(self):
        self.unchanged("my birthplace, 454 Angell St. Here were trees")
        self.unchanged("the Little Theatre on 44th St. It was rather good")
        self.unchanged("such Providence sections as Cooke St. In the evening")

    def test_street_name_kept(self):
        self.unchanged("in the 49th St. Theatre, of that")

    def test_known_limit_person_named_st_john(self):
        # "Randolph St. John" reads as a street: it was joined by hand in Vol. 1
        self.unchanged("Randolph St. John was a pseudonym")

    def test_start_of_text_node_is_reported_not_changed(self):
        report = defaultdict(list)
        html = nbsp.process(page('<p>East <span class="ocrCheck">rosth</span> St. The keynote</p>'),
                            "Test.xhtml", report)
        self.assertIn("</span> St. The keynote", html)
        self.assertEqual(len(report["saint?"]), 1)

    def test_street_is_reported(self):
        report = defaultdict(list)
        run("454 Angell St. Here", report)
        self.assertEqual(len(report["street, kept"]), 1)


class Number(Case):
    def test_number_after_no(self):
        self.check("the Phillips home, No. 454 Angell Street", "the Phillips home, No.~454 Angell Street")
        self.check("No. 45, Newbury-Street", "No.~45, Newbury-Street")

    def test_time(self):
        self.check("the unholy hour of 3 a.m., to tell", "the unholy hour of 3~a.m., to tell")
        self.check("in the tub at 9:30 a.m. after", "in the tub at 9:30~a.m. after")
        self.check("at 5 p.m., &amp; continued", "at 5~p.m., &amp; continued")

    def test_spaced_time(self):
        self.check("Van Long at 9 a. m. sharp.", "Van Long at 9~a.~m. sharp.")


class Label(Case):
    def test_division_letter(self):
        self.check("myself in Class~V. Div. G.—totally", "myself in Class~V. Div.~G.—totally")
        self.check("disabled—Class~V Div. G. without", "disabled—Class~V Div.~G. without")

    def test_label_before_word_untouched(self):
        self.unchanged("the Ch. Street house")


class Date(Case):
    def test_month_and_day(self):
        self.check("my commission expires July 52nd", "my commission expires July~52nd")
        self.check("on Sunday, May 24, thieves", "on Sunday, May~24, thieves")

    def test_abbreviated_month(self):
        self.check("On Dec. 31st the last", "On Dec.~31st the last")
        self.check("at nine a. m. of Aug. 20, 1890 that", "at nine a.~m. of Aug.~20, 1890 that")
        self.check("(Jan. 22.)", "(Jan.~22.)")

    def test_lovecraft_month_forms(self):
        self.check("here at the McNeiler on Jany. 13th! My", "here at the McNeiler on Jany.~13th! My")
        self.check("your letter of Feby. 3, 1918", "your letter of Feby.~3, 1918")
        self.check("since Octbr. 12 last", "since Octbr.~12 last")

    def test_contents_capitals_year_stays_breakable(self):
        self.check("JAMES F. MORTON / FEBRUARY 10, 1923", "JAMES F.~MORTON / FEBRUARY~10, 1923")

    def test_month_without_day_untouched(self):
        self.unchanged("in May 1923 we went")
        self.unchanged("March 1915 and later")

    def test_modal_may_untouched(self):
        self.unchanged("it may 5 times")


class Dots(Case):
    def test_short_run_joined_to_word(self):
        self.check("but thou and Galpinius! . . .", "but thou and Galpinius!~.~.~.")
        self.check("prose &amp; verse. . . .", "prose &amp; verse.~.~.~.")

    def test_four_dots_after_period(self):
        self.check("things back to me. . . . Then", "things back to me.~.~.~. Then")

    def test_run_inside_paragraph(self):
        self.check("I. . . . If the National wants to", "I.~.~.~. If the National wants to")

    def test_long_run_kept(self):
        self.unchanged("absurd civilisation . . . . . . I may be human")

    def test_long_run_after_existing_nbsp_pair(self):
        # Sigil's own "&#160; " before a long run (letter 36) stays as it is
        self.unchanged("in that noble calling!~ . . . . . . . . . .")

    def test_punctuation_after_run(self):
        self.check("Or who knows . . . ? The Phillipses", "Or who knows~.~.~.~? The Phillipses")
        self.check("Portuguese. . . . , &amp; some of", "Portuguese.~.~.~.~, &amp; some of")

    def test_punctuation_after_long_run(self):
        self.check("Minn . . . . . . . , and so", "Minn . . . . . . .~, and so")

    def test_closing_quote_after_run_untouched(self):
        self.check("“What then . . .”", "“What then~.~.~.”")


class Skipped(unittest.TestCase):
    def test_heading_block_and_signature(self):
        html = page('<div class="letterHeadingsBlock"><h1 class="letterTitle">66. TO R. St. JOHN</h1>'
                    '<p class="letterHeading">598 Angell St.<br/>Providence, R. I.</p>'
                    '<p class="letterSalutation">R. St. John, Viscount Bolinbusted</p></div>'
                    '<div class="signature"><p class="letterSignature1">H. P. Lovecraft</p>'
                    '<p class="letterSignature2">Edw. Softly</p></div>')
        self.assertEqual(nbsp.process(html, "Test.xhtml", defaultdict(list)), html)

    def test_signature_date(self):
        html = page('<p class="signatureDate">July 52nd, 1923</p>')
        self.assertEqual(nbsp.process(html, "Test.xhtml", defaultdict(list)), html)

    def test_signature_class_on_paragraph(self):
        html = page('<p class="letterSignature2" style="margin-right: 7em">L. Theobald, Junr.</p>')
        self.assertEqual(nbsp.process(html, "Test.xhtml", defaultdict(list)), html)

    def test_head_untouched(self):
        html = '<html><head><title>Mr. W. Paul Cook</title></head><body><p>x</p></body></html>'
        self.assertEqual(nbsp.process(html, "Test.xhtml", defaultdict(list)), html)

    def test_tags_and_attributes_untouched(self):
        out = run('see <a href="Section0003.xhtml#page8">Page 8</a> of Mr. Moe')
        self.assertEqual(out, 'see <a href="Section0003.xhtml#page8">Page 8</a> of Mr.~Moe')


class PageAnchor(Case):
    """Text split by an empty page anchor is checked as one string; the anchor stays where it is."""

    def test_initials_split_by_anchor(self):
        self.check('and where H. R. <a id="page331"></a>H. the Prince of Wales',
                   'and where H.~R.~<a id="page331"></a>H. the Prince of Wales')
        self.check('to you and A. E. P. <a id="page321"></a>G. sundry phases',
                   'to you and A.~E.~P.~<a id="page321"></a>G. sundry phases')

    def test_space_after_anchor(self):
        self.check('in Providence, R. <a id="page12"></a>I. For it has',
                   'in Providence, R.~<a id="page12"></a>I. For it has')
        self.check('a call from Mr. <a id="page40"></a>W. Paul Cook',
                   'a call from Mr.~<a id="page40"></a>W.~Paul Cook')

    def test_dots_split_by_anchor(self):
        self.check('Galpinius! . <a id="page9"></a>. . Then', 'Galpinius!~.~<a id="page9"></a>.~. Then')

    def test_several_anchors(self):
        self.check('H. <a id="page1"></a>P. <a id="page2"></a>Lovecraft',
                   'H.~<a id="page1"></a>P.~<a id="page2"></a>Lovecraft')

    def test_self_closing_anchor(self):
        self.check('where H. R. <a id="page331"/>H. the Prince', 'where H.~R.~<a id="page331"/>H. the Prince')

    def test_other_links_not_seen_through(self):
        # only empty page anchors are transparent; a link with text is a boundary as before
        self.unchanged('Mr. <a href="Section0003.xhtml">Moe</a> came')

    def test_anchor_into_skipped_element_not_joined(self):
        html = page('<p>at the end of the page R. </p><a id="page9"></a>'
                    '<div class="signature"><p class="letterSignature1">I. Smith</p></div>')
        self.assertEqual(nbsp.process(html, "Test.xhtml", defaultdict(list)), html)


class Idempotent(unittest.TestCase):
    TEXT = ("I respect James F. Morton, Jr. . . . Mr. W. Paul Cook of N. Y. N. H. &amp; H. at 9 a. m. "
            "from St. Augustine, and Geo. Schilling; MRS. F. C. CLARK. Or who knows . . . ? "
            "absurd civilisation . . . . . . I may be")

    def test_second_run_changes_nothing(self):
        once = nbsp.process(page(f"<p>{self.TEXT}</p>"), "Test.xhtml", defaultdict(list))
        report = defaultdict(list)
        twice = nbsp.process(once, "Test.xhtml", report)
        self.assertEqual(twice, once)
        self.assertEqual(sum(len(report[r]) for r in nbsp.CHANGE), 0)


class MergeText(unittest.TestCase):
    def lines(self, html):
        p = merge_text.TextExtractor()
        p.feed(html)
        p.close()
        p.flush()
        return p.lines

    def test_nbsp_becomes_plain_space(self):
        self.assertEqual(self.lines("<p>from St.&#160;Augustine to Quebec.</p>"),
                         ["from St. Augustine to Quebec."])

    def test_nbsp_pair_collapses(self):
        self.assertEqual(self.lines("<p>obt. Servt:&#160;&#160; H.&#160;P.&#160;L.</p>"),
                         ["obt. Servt: H. P. L."])


if __name__ == "__main__":
    unittest.main()
