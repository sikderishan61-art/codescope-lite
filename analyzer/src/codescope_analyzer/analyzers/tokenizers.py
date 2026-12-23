"""Lightweight tokenizers used only by the duplicate detector.

They never evaluate anything. Python uses the standard-library `tokenize`; JavaScript/TypeScript
use a small regex tokenizer that understands comments, strings, template literals and (heuristically)
regular-expression literals. It is intentionally approximate - good enough to compare token
streams, not a parser.
"""

from __future__ import annotations

import io
import keyword
import re
import tokenize
from dataclasses import dataclass

NAME, NUMBER, STRING, PUNCT, KEYWORD = "NAME", "NUMBER", "STRING", "PUNCT", "KEYWORD"


@dataclass(frozen=True, slots=True)
class Tok:
    kind: str
    text: str
    line: int
    end_line: int


_PY_SKIP = {
    tokenize.COMMENT, tokenize.NL, tokenize.NEWLINE, tokenize.INDENT, tokenize.DEDENT,
    tokenize.ENDMARKER, tokenize.ENCODING,
}
_PY_KEYWORDS = frozenset(keyword.kwlist) | {"match", "case", "type"}
_FSTRING_KINDS = {
    getattr(tokenize, "FSTRING_START", -1),
    getattr(tokenize, "FSTRING_MIDDLE", -1),
    getattr(tokenize, "FSTRING_END", -2),
}


def tokenize_python(text: str) -> list[Tok] | None:
    """Return tokens, or None if the file cannot be tokenised."""
    out: list[Tok] = []
    try:
        for tok in tokenize.generate_tokens(io.StringIO(text).readline):
            if tok.type in _PY_SKIP:
                continue
            if tok.type == tokenize.NAME:
                kind = KEYWORD if tok.string in _PY_KEYWORDS else NAME
            elif tok.type == tokenize.NUMBER:
                kind = NUMBER
            elif tok.type == tokenize.STRING or tok.type in _FSTRING_KINDS:
                kind = STRING
            else:
                kind = PUNCT
            out.append(Tok(kind, tok.string, tok.start[0], tok.end[0]))
    except (tokenize.TokenError, IndentationError, SyntaxError, ValueError):
        return None
    return out


_JS_KEYWORDS = frozenset(
    "break case catch class const continue debugger default delete do else export extends finally "
    "for function if import in instanceof let new return super switch this throw try typeof var "
    "void while with yield async await of static get set interface type enum implements public "
    "private protected readonly abstract as from namespace declare null true false undefined".split()
)
_JS_TOKEN = re.compile(
    r"""
    (?P<ws>\s+)
  | (?P<lcomment>//[^\n]*)
  | (?P<bcomment>/\*.*?\*/)
  | (?P<string>"(?:\\.|[^"\\\n])*"|'(?:\\.|[^'\\\n])*')
  | (?P<template>`(?:\\.|[^`\\])*`)
  | (?P<number>0[xX][0-9a-fA-F_]+|0[bB][01_]+|\d[\d_]*\.?\d*(?:[eE][+-]?\d+)?n?|\.\d+)
  | (?P<name>[A-Za-z_$\u0080-\uffff][\w$\u0080-\uffff]*)
  | (?P<punct>>>>=|\.\.\.|===|!==|\*\*=|<<=|>>=|>>>|&&=|\|\|=|\?\?=|=>|==|!=|<=|>=|&&|\|\||\?\?|\?\.|\+\+|--|\+=|-=|\*=|/=|%=|&=|\|=|\^=|<<|>>|\*\*|[{}()\[\];,<>+\-*/%&|^!~?:=.@#])
    """,
    re.VERBOSE | re.DOTALL,
)
_REGEX_PREV_OK = re.compile(r"[(,=:\[!&|?{};+\-*%<>~^]")
_REGEX_LITERAL = re.compile(r"/(?![/*])(?:\\.|\[(?:\\.|[^\]\\\n])*\]|[^/\\\n\[])+/[a-z]*")


def tokenize_js(text: str) -> list[Tok]:
    out: list[Tok] = []
    pos, line, length = 0, 1, len(text)
    while pos < length:
        ch = text[pos]
        if ch == "/" and (not out or (out[-1].kind == PUNCT and _REGEX_PREV_OK.fullmatch(out[-1].text[-1]))
                          or (out[-1].kind == KEYWORD and out[-1].text in {"return", "typeof", "case", "in", "of"})):
            m = _REGEX_LITERAL.match(text, pos)
            if m:
                out.append(Tok(STRING, m.group(0), line, line))
                pos = m.end()
                continue
        m = _JS_TOKEN.match(text, pos)
        if m is None:
            pos += 1  # unknown character: skip rather than fail
            continue
        kind = m.lastgroup
        chunk = m.group(0)
        newlines = chunk.count("\n")
        if kind in ("ws", "lcomment", "bcomment"):
            pass
        elif kind in ("string", "template"):
            out.append(Tok(STRING, chunk, line, line + newlines))
        elif kind == "number":
            out.append(Tok(NUMBER, chunk, line, line))
        elif kind == "name":
            out.append(Tok(KEYWORD if chunk in _JS_KEYWORDS else NAME, chunk, line, line))
        else:
            out.append(Tok(PUNCT, chunk, line, line))
        line += newlines
        pos = m.end()
    return out
