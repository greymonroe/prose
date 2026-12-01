// What Word and Google Docs put on the clipboard (their HTML, trimmed), for the self-test's paste
// check. DATA_URI stands for a picture.

export const WORD_HTML = `<html xmlns:v="urn:schemas-microsoft-com:vml" xmlns:o="urn:schemas-microsoft-com:office:office"
xmlns:w="urn:schemas-microsoft-com:office:word" xmlns:m="http://schemas.microsoft.com/office/2004/12/omml" xmlns="http://www.w3.org/TR/REC-html40">
<head><meta http-equiv=Content-Type content="text/html; charset=utf-8"><meta name=ProgId content=Word.Document>
<style><!-- p.MsoNormal {margin:0in;} @list l0:level1 {mso-level-number-format:bullet;} --></style></head>
<body lang=EN-US style='tab-interval:.5in;word-wrap:break-word'>
<!--StartFragment-->
<h1 style='mso-list:l1 level1 lfo2'><![if !supportLists]><span style='mso-list:Ignore'>1.<span style='font:7.0pt "Times New Roman"'>&nbsp;&nbsp; </span></span><![endif]>Results<o:p></o:p></h1>
<p class=MsoNormal>Plants were <b>grown</b> in <i>vitro</i> at 25 °C<a style='mso-footnote-id:ftn1' href="#_ftn1" name="_ftnref1" title=""><span
class=MsoFootnoteReference><span style='mso-special-character:footnote'><![if !supportFootnotes]><span
class=MsoFootnoteReference>[1]</span><![endif]></span></span></a> and CO<sub>2</sub> was kept <del cite="mailto:A%20Reviewer" datetime="2026-11-01T10:00">not </del>constant.<o:p></o:p></p>
<p class=MsoListParagraphCxSpFirst style='text-indent:-.25in;mso-list:l0 level1 lfo1'><![if !supportLists]><span
style='font-family:Symbol'><span style='mso-list:Ignore'>·<span style='font:7.0pt "Times New Roman"'>&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;
</span></span></span><![endif]>First point<o:p></o:p></p>
<p class=MsoListParagraphCxSpMiddle style='margin-left:1.0in;mso-add-space:auto;text-indent:-.25in;mso-list:l0 level2 lfo1'><![if !supportLists]><span
style='font-family:"Courier New"'><span style='mso-list:Ignore'>o<span style='font:7.0pt "Times New Roman"'>&nbsp;&nbsp;
</span></span></span><![endif]>A sub-point<o:p></o:p></p>
<p class=MsoListParagraphCxSpLast style='text-indent:-.25in;mso-list:l0 level1 lfo1'><![if !supportLists]><span
style='font-family:Symbol'><span style='mso-list:Ignore'>·<span style='font:7.0pt "Times New Roman"'>&nbsp;
</span></span></span><![endif]>Second point<o:p></o:p></p>
<p class=MsoNormal><o:p>&nbsp;</o:p></p>
<p class=MsoListParagraph style='text-indent:-.25in;mso-list:l2 level1 lfo3'><![if !supportLists]><span style='mso-list:Ignore'>1.<span
style='font:7.0pt "Times New Roman"'>&nbsp;&nbsp;&nbsp; </span></span><![endif]>Step one<o:p></o:p></p>
<p class=MsoCaption>Table <!--[if supportFields]><span style='mso-element:field-begin'></span> SEQ Table \\* ARABIC <span
style='mso-element:field-separator'></span><![endif]-->1<!--[if supportFields]><span style='mso-element:field-end'></span><![endif]-->. Plant heights<o:p></o:p></p>
<table class=MsoTableGrid border=1 cellspacing=0 cellpadding=0 style='border-collapse:collapse;border:none'>
<tr><td width=312 valign=top><p class=MsoNormal>Line<o:p></o:p></p></td><td width=312 valign=top><p class=MsoNormal>Height<o:p></o:p></p></td></tr>
<tr><td width=312 valign=top><p class=MsoNormal>A<o:p></o:p></p></td><td width=312 valign=top><p class=MsoNormal>12<o:p></o:p></p></td></tr>
</table>
<p class=MsoNormal><span><!--[if gte vml 1]><v:shape id="Picture_x0020_1" style='width:180pt;height:120pt'><v:imagedata src="file:///tmp/clip_image001.png" o:title=""/></v:shape><![endif]--><![if !vml]><img
width=240 height=160 src="DATA_URI" v:shapes="Picture_x0020_1"><![endif]></span><o:p></o:p></p>
<p class=MsoCaption>Figure 1. Leaves under <i>stress</i>.<o:p></o:p></p>
<p class=MsoNormal>The equation <span><!--[if gte msEquation 12]><m:oMath><m:r><m:t>x</m:t></m:r></m:oMath><![endif]--><![if !msEquation]><img
width=20 height=18 src="DATA_URI"><![endif]></span> holds.<o:p></o:p></p>
<div style='mso-element:footnote-list'><![if !supportFootnotes]><br clear=all><hr align=left size=1 width="33%"><![endif]>
<div style='mso-element:footnote' id=ftn1><p class=MsoFootnoteText><a style='mso-footnote-id:ftn1' href="#_ftnref1" name="_ftn1" title=""><span
class=MsoFootnoteReference>[1]</span></a> In a growth chamber.<o:p></o:p></p></div>
</div>
<!--EndFragment-->
</body></html>`;

const SPAN = "font-size:11pt;font-family:Arial,sans-serif;color:#000000;background-color:transparent;font-variant:normal;text-decoration:none;white-space:pre;white-space:pre-wrap;";

export const GDOCS_HTML = `<meta charset="utf-8"><b style="font-weight:normal;" id="docs-internal-guid-5e0c9a2b-7fff-1d2c-3e4f-123456789abc"><h1 dir="ltr" style="line-height:1.38;margin-top:20pt;margin-bottom:6pt;"><span style="${SPAN}font-size:20pt;font-weight:400;font-style:normal;vertical-align:baseline;">Methods</span></h1><p dir="ltr" style="line-height:1.38;margin-top:0pt;margin-bottom:0pt;"><span style="${SPAN}font-weight:700;font-style:normal;vertical-align:baseline;">Bold</span><span style="${SPAN}font-weight:400;font-style:normal;vertical-align:baseline;"> then </span><span style="${SPAN}font-weight:400;font-style:italic;vertical-align:baseline;">italic</span><span style="${SPAN}font-weight:400;font-style:normal;vertical-align:baseline;"> in m</span><span style="${SPAN}font-size:6.5pt;font-weight:400;font-style:normal;vertical-align:super;">2</span><span style="${SPAN}font-weight:400;font-style:normal;vertical-align:baseline;"> and </span><a href="https://example.org/" style="text-decoration:none;"><span style="font-size:11pt;font-family:Arial,sans-serif;color:#1155cc;background-color:transparent;font-weight:400;font-style:normal;font-variant:normal;text-decoration:underline;-webkit-text-decoration-skip:none;text-decoration-skip-ink:none;vertical-align:baseline;white-space:pre;white-space:pre-wrap;">a link</span></a><span style="${SPAN}font-weight:400;font-style:normal;vertical-align:baseline;">.</span></p><ul style="margin-top:0;margin-bottom:0;padding-inline-start:48px;"><li dir="ltr" style="list-style-type:disc;font-size:11pt;" aria-level="1"><p dir="ltr" style="line-height:1.38;margin-top:0pt;margin-bottom:0pt;" role="presentation"><span style="${SPAN}">Item one</span></p></li><ul style="margin-top:0;margin-bottom:0;padding-inline-start:48px;"><li dir="ltr" style="list-style-type:circle;font-size:11pt;" aria-level="2"><p dir="ltr" style="line-height:1.38;margin-top:0pt;margin-bottom:0pt;" role="presentation"><span style="${SPAN}">Nested</span></p></li></ul><li dir="ltr" style="list-style-type:disc;font-size:11pt;" aria-level="1"><p dir="ltr" style="line-height:1.38;margin-top:0pt;margin-bottom:0pt;" role="presentation"><span style="${SPAN}">Item two</span></p></li></ul><br><div dir="ltr" style="margin-left:0pt;" align="left"><table style="border:none;border-collapse:collapse;"><colgroup><col width="100"><col width="100"></colgroup><tbody><tr style="height:0pt"><td style="border-left:solid #000000 1pt;border-right:solid #000000 1pt;padding:5pt 5pt 5pt 5pt;"><p dir="ltr" style="line-height:1.2;margin-top:0pt;margin-bottom:0pt;"><span style="${SPAN}">Gene</span></p></td><td style="padding:5pt 5pt 5pt 5pt;"><p dir="ltr" style="line-height:1.2;margin-top:0pt;margin-bottom:0pt;"><span style="${SPAN}">Count</span></p></td></tr><tr style="height:0pt"><td style="padding:5pt 5pt 5pt 5pt;"><p dir="ltr"><span style="${SPAN}">ABC1</span></p></td><td style="padding:5pt 5pt 5pt 5pt;"><p dir="ltr"><span style="${SPAN}">3</span></p></td></tr></tbody></table></div><p dir="ltr" style="line-height:1.38;margin-top:0pt;margin-bottom:0pt;"><span style="${SPAN}font-weight:400;font-style:normal;vertical-align:baseline;"><span style="border:none;display:inline-block;overflow:hidden;width:300px;height:200px;"><img src="DATA_URI" width="300" height="200" style="margin-left:0px;margin-top:0px;"></span></span></p><p dir="ltr" style="line-height:1.38;margin-top:0pt;margin-bottom:0pt;"><span style="${SPAN}font-weight:700;">Fig. 2 | </span><span style="${SPAN}">Seedlings.</span></p></b>`;

// A Word paragraph naming a figure, then that figure (its picture and caption): the self-test's
// slow-picture paste, whose picture arrives after the paste's references were linked
export const WORD_FIGREF_HTML = `<html xmlns:o="urn:schemas-microsoft-com:office:office" xmlns:w="urn:schemas-microsoft-com:office:word" xmlns="http://www.w3.org/TR/REC-html40">
<head><meta http-equiv=Content-Type content="text/html; charset=utf-8"><meta name=ProgId content=Word.Document></head>
<body lang=EN-US>
<!--StartFragment-->
<p class=MsoNormal>Leaves turn yellow in spring (Figure 1).<o:p></o:p></p>
<p class=MsoNormal><span><img width=240 height=160 src="DATA_URI"></span><o:p></o:p></p>
<p class=MsoCaption>Figure 1. Yellow leaves.<o:p></o:p></p>
<!--EndFragment-->
</body></html>`;
