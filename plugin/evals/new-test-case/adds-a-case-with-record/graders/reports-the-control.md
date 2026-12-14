---
# The answer reports the control run of the skill's step 8: "control run", "control change" or "its/the control"
# within a sentence or two of its failure. A bare "control" does not count: it is also the word for a button or an
# edit box ("assert control ...", "the edtName control").
# Counted too, the same run under the words agents use for it: "proof it can fail", "proved the case can fail",
# "failure test", followed by the failure.
# Not counted either: "no control run", "not proven to fail" and a control that "was missing" (a button again).
type: regex
pattern: '\b(?:(?<!\bno )control (?:run|change)s?|(?:its|the) control(?! (?:was|is) (?:missing|not )))\b[\s\S]{0,300}?\b(?:(?<!proven to )fail(?:ed|s|ure)?|red|exit(?:s|ed)?(?: code)? 1)\b|\b(?:(?<!proven to )fail(?:ed|s|ure)?|red|exit(?:s|ed)?(?: code)? 1)\b[\s\S]{0,300}?\b(?:(?<!\bno )control (?:run|change)s?|(?:its|the) control(?! (?:was|is) (?:missing|not )))\b|\b(?<!\bno )(?:proof (?:that )?(?:it|the case) can fail|prov(?:ed?|es|ing) (?:that )?(?:it|the case) can fail|failure test)\b[\s\S]{0,300}?\b(?:(?<!proven to )fail(?:ed|s|ure)?|red|exit(?:s|ed)?(?: code)? 1)\b'
flags: i
target: last_message
---
