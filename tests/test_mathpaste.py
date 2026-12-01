"""Equations pasted from Word (the OMML in its clipboard HTML, with its HTML and HTML characters in it)
and web pages (MathML), as LaTeX through pandoc."""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from prose import mathpaste  # noqa: E402

WORD = ("<!--[if gte msEquation 12]><m:oMathPara><m:oMath><m:sSup><m:sSupPr><span style='font-family:\"Cambria Math\"'><m:ctrlPr></m:ctrlPr>"
        "</span></m:sSupPr><m:e><i><span style='font-family:\"Cambria Math\"'><m:r>x</m:r></span></i></m:e><m:sup><i><span><m:r>2</m:r></span></i>"
        "</m:sup></m:sSup><i><span><m:r>&#8722;</m:r></span></i><m:f><m:fPr><m:ctrlPr></m:ctrlPr></m:fPr><m:num><i><span><m:r>&alpha;</m:r>"
        "</span></i></m:num><m:den><m:r>2</m:r></m:den></m:f><m:r>&nbsp;</m:r></m:oMath></m:oMathPara><![endif]-->")


def test_word_equations():
    cleaned = mathpaste.clean_omml(WORD)
    assert "<span" not in cleaned and "<i>" not in cleaned and '<m:t xml:space="preserve">x</m:t>' in cleaned and "&alpha;" not in cleaned
    got = mathpaste.omml_to_tex([WORD, "no equation here", "<m:oMath><m:r><m:t>y=mx+b</m:t></m:r></m:oMath>"])
    assert got[0].replace(" ", "").startswith("x^{2}-\\frac{\\alpha}{2}") and got[1] is None and got[2] == "y = mx + b"


def test_web_equations():
    got = mathpaste.mathml_to_tex(['<math><msup><mi>e</mi><mrow><mi>i</mi><mi>&#x3C0;</mi></mrow></msup></math>', "<p>not maths</p>"])
    assert got == ["e^{i\\pi}", None]
