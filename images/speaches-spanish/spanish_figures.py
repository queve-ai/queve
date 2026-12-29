"""The figures of a text in Spanish, written as espeak-ng reads them well. It says «212,7» in two pieces, the dot of the thousands
(«uno punto dos…») and «barra» in a date, and stumbles over the hours, some symbols, ordinals and telephone numbers; plain digits it
reads well. So only what trips it is rewritten: «212 coma 7», «12 euros y 50 céntimos», «tercera», «15 de octubre de 2026».

    readable(text) -> the same text, with those figures rewritten. Doing it twice changes nothing.

What may be something else (a version, an address, an article of a law, a code, a decimal with a dot) stays as it is: a wrong
reading is worse than none. Every repetition of the expressions is bounded, for a text of 200,000 characters. Standard library."""

from __future__ import annotations

import re

ORDINALS = "primer segund tercer cuart quint sext séptim octav noven décim".split()
TENS = "treinta cuarenta cincuenta sesenta setenta ochenta noventa".split()
MONTHS = "enero febrero marzo abril mayo junio julio agosto septiembre octubre noviembre diciembre".split()
UNITS = {"GHz": "gigahercios", "MHz": "megahercios", "GB": "gigas", "MB": "megas", "TB": "teras", "km/h": "kilómetros por hora"}
PER = {"mes": "al mes", "año": "al año", "día": "al día", "semana": "a la semana", "h": "por hora",
       "kWh": "por kilovatio hora"}

# Alone: neither a part of a word, a code, a version, a date or an address, nor of a list without spaces.
_START = r"(?<![\w.,:/\\@#])(?<!\w[-–—−])"
_END = r"(?!\w|[.,:]\d|[-–—−]\d|/\d{1,12}[,/]\d)"
_THOUSANDS = r"[1-9]\d{0,2}(?:\.\d{3}){1,2}"          # with one more it may be the address of a machine
_WHOLE = rf"(?:{_THOUSANDS}|0|[1-9]\d{{0,11}})"
_NUMBER = rf"{_WHOLE}(?:,\d{{1,20}})?"
_DECIMAL = rf"{_WHOLE},\d{{1,20}}"
_HOUR = r"(?:[01]?\d|2[0-3]):[0-5]\d"


def _unit(found: re.Match) -> str:
    name = UNITS[found[2]]
    return f"{found[1]} {name.replace('s', '', 1) if found[1] == '1' else name}"       # its first «s» is that of the plural


def _count(n: str, one: str) -> str:
    """How many euros or céntimos: from 1 to 91, those that end in 1 in words, or the engine says «veintiuno euros». From 101 on they
    stay in digits, with that fault."""
    said = {"1": "un", "21": "veintiún", **{f"{i}1": f"{ten} y un" for i, ten in enumerate(TENS, 3)}}.get(n, n)
    return f"{said}{' de' * n.endswith('000000')} {one}{'s' * (n != '1')}"


def _euros(found: re.Match) -> str:
    whole, decimals = found[1], found[2] or ""
    if len(decimals) > 2:
        return f"{whole} coma {decimals} euros"
    cents = str(int(decimals.ljust(2, "0")))
    if cents == "0":
        return _count(whole, "euro")
    return _count(cents, "céntimo") if whole == "0" else f"{_count(whole, 'euro')} y {_count(cents, 'céntimo')}"


def _hour(found: re.Match) -> str:
    """«10 horas», «9 y 30», «una y 5»; as it is if it may be a scale («1:50»)."""
    las, hour, minutes, after = found[1] or "", found[2], int(found[3]), found[4]
    if minutes and len(hour) == 1 and not las and after is None:
        return found[0]
    said = {1: "una", 21: "veintiuna"}.get(int(hour), str(int(hour)))
    if minutes:
        return f"{las}{said} y {minutes}"
    if after == "":                             # «de la mañana» or another hour comes after it
        return las + said
    return f"{las}{said} {'en punto' if said == 'una' else 'horas'}"


def _date(found: re.Match) -> str:
    """The day first, as in Spanish."""
    return f"{int(found[1])} de {MONTHS[int(found[3]) - 1]} de {found[4]}"


def _range(found: re.Match) -> str:
    """Two numbers with a dash, if one has a comma or a dot and they go up; if not, it may be a score or a subtraction."""
    first, last = (float(n.replace(".", "").replace(",", ".")) for n in found.groups())
    return f"{found[1]} a {found[2]}" if re.search("[.,]", found[0]) and first < last else found[0]


def _ordinal(found: re.Match) -> str:
    n, ending = int(found[1]), found[2]
    if ending == "er":
        return ORDINALS[n - 1] if n in (1, 3) else found[0]
    return ORDINALS[n - 1] + ("a" if ending == "ª" else "o")


# In order: each one sees what those before it left.
RULES = [(re.compile(pattern), said) for pattern, said in (
    (r"(?<![\w.,:/\\@#-])(0?[1-9]|[12]\d|3[01])([/-])(0?[1-9]|1[0-2])\2([12]\d{3})(?![\w/]|[-.,:]\w)", _date),
    (r"(?<![\w.,])1[ \u00a0]?M€(?!\w)", "un millón de euros"),
    (r"(?<=\d)[ \u00a0]?M€(?!\w)", " millones de euros"),
    (r"[ \u00a0]?×[ \u00a0]?", " por "),
    (r"(?<=\S) \+ (?=\S)", " más "),
    (rf"(?<![\w.,:/-])({_HOUR}) ?[-–—] ?(?={_HOUR}(?![\w:]))", r"\1 a "),
    (rf"(?<![\w.,:/-])(las? )?([01]?\d|2[0-3]):([0-5]\d)( h(?!\w)|(?= de la [mtn]| a (?:las? )?{_HOUR}))?(?!\w|[:.,/-]\d)", _hour),
    # A telephone number, digit by digit, with a pause between its groups.
    (r"(?<![\w.,:/\\@#-])(?:(?<!\d )|(?<=\+34 ))([6-9]\d\d \d{3} \d{3}|[89]\d \d{3} \d\d \d\d|[6-9]\d\d \d\d \d\d \d\d)"
     r"(?![\w€%]|[.,:/-]\d| ?[\d€%])", lambda m: ", ".join(" ".join(group) for group in m[1].split())),
    (rf"{_START}({_NUMBER}) ?[-–—] ?({_NUMBER})(?!\w|[.,:/]\d| ?[-–—−] ?\d)", _range),
    (rf"{_START}{_THOUSANDS}(?:,\d{{1,20}})?(?:{_END}|(?=(?:euros?|{'|'.join(UNITS)})(?!\w)))", lambda m: m[0].replace(".", "")),
    (rf"(?<![^\s(])[-−](?={_DECIMAL}(?!\d|[.,:/]\d|[-–—−]\d))", "menos "),
    (rf"{_START}({_NUMBER})[ \u00a0]?({'|'.join(UNITS)})(?![\w/])", _unit),
    (rf"{_START}({_WHOLE})(?:,(\d{{1,20}}))?[ \u00a0]?(?:€|euros?)(?!\w)", _euros),
    (r"\b(millón|millones) de €(?!\w)", r"\1 de euros"),
    (r"(?<![\w€])€(?= ?/ ?(?!por\b)[a-z])", "euros"),
    (r"\b(euros?|céntimos?) ?/ ?(h|kWh|(?!(?:por|euros?|céntimos?)\b)[a-záéíóúñ]{3,25})(?![\w/])",
     lambda m: f"{m[1]} {PER.get(m[2], 'por ' + m[2])}"),
    (rf"{_START}({_WHOLE}),(\d{{1,20}}){_END}", r"\1 coma \2"),
    (rf"{_START}(10|[1-9])\.?(ª|º|er)(?!\w|\.?\d|[-–—−]\d)", _ordinal),
)]
_WORD = re.compile(r"\S+")


def readable(text: str) -> str:
    """A text in Spanish as espeak-ng has to get it; the words that are a web or mail address, untouched."""
    out, start = [], 0
    for word in _WORD.finditer(text):
        if "://" in word[0] or "@" in word[0] or "www." in word[0]:
            out += [_rewritten(text[start:word.start()]), word[0]]
            start = word.end()
    return "".join(out) + _rewritten(text[start:])


def _rewritten(text: str) -> str:
    for looked_for, said in RULES:
        text = looked_for.sub(said, text)
    return text
