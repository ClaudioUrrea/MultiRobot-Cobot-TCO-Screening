"""Read a LaTeX manuscript source for the verification scripts.

The proofread source of the publisher carries comments and markup that do not
belong to the text (\\hl, \\highlighting, \\textcolor{red}{...}, \\mbox and manual
line breaks). `clean` removes them, so that the values and table rows can be
compared as they are printed."""
import re

WRAPPERS = ("\\textcolor{red}{", "\\highlighting{", "\\hl{", "\\mbox{")


def unwrap(s, opening):
    """Replace every `opening ... }` by its content (balanced braces)."""
    out, i = [], 0
    while True:
        j = s.find(opening, i)
        if j < 0:
            out.append(s[i:])
            return "".join(out)
        out.append(s[i:j])
        k = start = j + len(opening)
        depth = 1
        while depth:
            c = s[k]
            if c == "\\":
                k += 2
                continue
            depth += (c == "{") - (c == "}")
            k += 1
        out.append(s[start:k - 1])
        i = k


def clean(s):
    s = re.sub(r"(?<!\\)%.*", "", s)
    for w in WRAPPERS:
        while w in s:
            s = unwrap(s, w)
    s = re.sub(r"\\linebreak|\\midrule|\\addlinespace", " ", s)
    s = s.replace("~", " ")
    s = re.sub(r"\s*/\s*", "/", s)
    s = re.sub(r"\s+", " ", s)
    return s.replace(" }", "}").strip()
