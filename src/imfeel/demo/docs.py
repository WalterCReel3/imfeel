"""The markdown the demo sets: a long document to scroll, and a specimen of every block."""

from __future__ import annotations

LONG_DOC_SECTIONS = 14


def long_document() -> str:
    """A long markdown document: headings, prose, lists, quotes, code, tables, links."""
    parts = [
        "# A long document\n",
        "Drag-select text, then **keep the button down and move past the top or bottom "
        "edge**: the area scrolls at a speed that grows with the distance. Or point at it "
        "(or click in it) and press Up, Down, PageUp, PageDown, Home, End.\n",
    ]
    for n in range(1, LONG_DOC_SECTIONS + 1):
        parts.append(f"## Section {n}\n")
        parts.append(
            f"Paragraph {n}. The quick brown fox jumps over the lazy dog, and then does it "
            "again, because a document must be long enough to scroll. Prose is set in the "
            "proportional face at the body size with `inline code` in the monospace one, and "
            f"a [link](https://example.com/section-{n}) is inked in the palette's link ink "
            "(the view has a link handler, which is what makes imscribe ink it). Lines "
            "break at the measure, not at the window's edge.\n"
        )
        parts.append(f"> A quotation in section {n}: set in the dim ink, as a quote is.\n")
        parts.append("- a bullet item\n- another, with **bold** and *emphasis*\n- and a third\n")
        if n % 3 == 0:
            parts.append(f"### Sub-heading {n}.1\n")
            parts.append(
                "```python\n"
                f"def section_{n}(x: int) -> int:\n"
                "    # a fenced block is set in the code face at its own size\n"
                "    return x * 2\n"
                "```\n"
            )
        if n % 4 == 0:
            parts.append(
                "| role | face | size |\n|---|---|---|\n"
                "| prose | proportional | body |\n| code | monospace | body |\n"
                "| heading | proportional bold | 22, 19, 17, 16 |\n"
            )
        if n % 5 == 0:
            parts.append("1. an ordered item\n2. the next\n3. and the last\n")
    parts.append("---\n\nThe end.\n")
    return "\n".join(parts)


RENDERING_SAMPLE = """# Heading 1 (22 px)
## Heading 2 (19 px)
### Heading 3 (17 px)
#### Heading 4 (16 px, bold)
##### Heading 5 (bold italic)
###### Heading 6 (italic)

Running text is proportional (Roboto) at the body size, with **bold**, *italic*,
`inline code` in the monospace face, and a [link](https://example.com) in the link ink.
A bare address, https://example.com/bare, is plain text: imscribe does not link one (pptmstr
patches a private parser to; imfeel does not copy that).

> A quote is set in `text_dim`.

- bullet
  - nested
1. ordered
2. ordered

```
a fenced block without a language
is monospace, at its own size
```

```python
def fenced(x: int) -> int:
    return x * 2  # a fence with a language is set the same way
```

```math
\\int_0^1 x^2 \\, dx = \\tfrac{1}{3}
```

```mermaid
flowchart LR
    a --> b
```

| column | role |
|---|---|
| prose | paragraphs |
| code | fences |

The `math` fence above is typeset as a display formula: imfeel reads markdown with imscribe's
formula reader on (`fonts.read_markdown`), at pptmstr's scale. The `mermaid` fence stays code:
neither imscribe nor imtypeset has a mermaid renderer (pptmstr draws one with its own optional
extra).
"""
