"""
What the imscribe pages set (every block kind, formulas, a stream, a diff) and the survey's
other half: the public imscribe names the demo does not draw, each with its reason.

`SHOWN` is not here: a name is shown when a page declares it (`Page.shows`) and prints it, which
`tests/test_demo.py` proves. `NOT_SHOWN` is the rest of `imscribe.__all__`, so that every name is
either drawn or listed with why not, and the allowlist cannot go stale.
"""

from __future__ import annotations

import imscribe

BLOCKS = r"""# Every block imscribe sets

A paragraph of running prose with **bold**, *italic*, ***both***, ~~strike~~ (if the reader sets
it), `inline code`, a [link](https://example.com/linked), and a bare address,
https://example.com/bare, which imscribe does not link (the view's `on_link` handler sees only
real links). A hard break follows this line.\
The line after it.

## Lists

- a bullet, with a nested list
  - nested one
    - and nested two
- [x] a task item, done (drawn as text: imscribe sets no checkbox)
- [ ] a task item, not yet

1. ordered one
2. ordered two
   1. nested ordered

> A block quote, set in the dim ink.
>
> > Quoted again, one level in.

## Tables with alignment

| left | centre | right |
|:-----|:------:|------:|
| a    |   b    |     1 |
| longer cell | mid | 22.5 |

## Fenced code

```
a fence with no language:
set in the code face, at its own size
```

```python
def fenced(x: int) -> int:
    return x * 2  # a fence with a language is set the same way
```

---

## Formulas

Inline: the identity $e^{i\pi} + 1 = 0$, a fraction $\frac{a+b}{c}$ and a root
$\sqrt{x^2+y^2}$ in the line.

A display formula between `$$` marks:

$$\sum_{k=1}^{n} k^2 = \frac{n(n+1)(2n+1)}{6}$$

A `math` fence, read as a display formula:

```math
\int_0^\infty e^{-x^2}\,dx = \frac{\sqrt{\pi}}{2}
```

A matrix (imscribe 0.2.0's builder refuses `pmatrix`: it is set as its source, in the display
scale, which is what a refusal looks like):

$$A = \begin{pmatrix} a & b \\ c & d \end{pmatrix}, \qquad \det A = ad - bc$$

Aligned equations (also refused in this build, `aligned` is not in the builder's vocabulary):

$$\begin{aligned} (a+b)^2 &= a^2 + 2ab + b^2 \\ (a-b)^2 &= a^2 - 2ab + b^2 \end{aligned}$$

A construct the builder does not know at all is refused the same way:

$$\unsupportedmacro{x}$$

## Mermaid

```mermaid
flowchart LR
    a --> b
```

The `mermaid` fence above is code on purpose: neither imscribe nor imtypeset has a mermaid
renderer (pptmstr draws one with its own optional extra).
"""

JUSTIFY_SAMPLE = (
    "Paragraphs are broken into lines the way TeX breaks them, by total fit over the whole "
    "paragraph, so the spaces on one line do not stretch to make up for another. Justified, "
    "every line but the last reaches both edges and the spaces stretch to do it; ragged, the "
    "right edge is left alone and the spaces keep their natural width, which is what a pane "
    "that is resized all the time wants. imfeel's default is ragged with French spacing."
)

STREAM_SCRIPT = (
    "# A reply arriving\n\n"
    "Text arrives a piece at a time, as a model writes it. The view sets **only what changed**, "
    "so a paragraph that is still being written does not move the ones above it.\n\n"
    "- a list is a list from its first item\n"
    "- and `code` and **bold** may be open for a while: `this one closes late\n"
    "- before `it` does\n\n"
    "```python\n"
    "def tail(lines):\n"
    "    # a fence is code from its opening line, even before it closes\n"
    "    return lines[-1]\n"
    "```\n\n"
    "| name | value |\n|---|---|\n| one | 1 |\n| two | 22 |\n\n"
    "A formula too, $\\frac{1}{2} + \\frac{1}{3} = \\frac{5}{6}$, and the end of the reply.\n"
)

DIFF_BEFORE = """def total(items):
    result = 0
    for item in items:
        result += item.price
    return result


def label(item):
    return "item: " + item.name
"""

DIFF_AFTER = '''def total(items, tax=0.0):
    """The sum of the prices, plus tax."""
    result = 0
    for item in items:
        result += item.price * (1 + tax)
    return round(result, 2)


def label(item):
    return "item: " + item.name
'''

DIFF_FENCE = """A fenced `diff` block in a markdown view is drawn as a diff (`TypesetDiffFences`):

```diff
--- a/app.py
+++ b/app.py
@@ -1,3 +1,3 @@
 def greet(name):
-    return "hello " + name
+    return f"hello, {name}!"
 print(greet("world"))
```
"""

FIND_NEEDLES = ("glue", "line", "formula")

NOT_SHOWN: dict[str, str] = {}


def _group(reason: str, *names: str) -> None:
    for name in names:
        NOT_SHOWN[f"imscribe.{name}"] = reason


_group(
    "internal layout vocabulary: the shapes composition and the views pass each other; an app "
    "that draws markdown never builds one",
    "Block",
    "BlockKind",
    "BlockSource",
    "CodeBlock",
    "TextBlock",
    "TableBlock",
    "RuleBlock",
    "HostBlock",
    "Document",
    "Kind",
    "Emphasis",
    "Point",
    "Scaled",
    "SetLine",
    "SizedTable",
    "SourceSpan",
    "MarkdownCell",
    "BlockDescription",
    "ColumnLimits",
    "table_column_limits",
    "table_columns",
    "with_columns",
    "text_block",
    "code_block",
    "build_document",
    "compose",
    "compose_blocks",
    "ComposeParams",
    "PROSE_BREAKING_TOTAL_FIT_RAGGED",
)
_group(
    "font and measurement plumbing: imfeel.fonts loads the faces (shown on the rendering page) "
    "and an app does not register or measure them itself",
    "ALL_FACES",
    "TEXT_FACES",
    "Face",
    "Faces",
    "LoadedFaces",
    "load_faces",
    "load_fonts",
    "register_font",
    "registered_fonts",
    "unregister_font",
    "char_measure",
    "em_size_for_pixel_height",
    "fontlib_metrics",
    "MetricsResolver",
    "px_from_sp",
    "sp_from_px",
    "pairing",
    "ship",
)
_group(
    "diagnostics and the library's own state: draw statistics, why the library is or is not in "
    "use, reset; printed by imscribe's own tools, not something a look and feel configures",
    "DrawCmd",
    "DrawStats",
    "ContextUnavailable",
    "kind",
    "reason",
    "ready",
    "reset",
    "verdict",
)
_group(
    "a reader option imfeel passes none of: pptmstr's private-parser patches (bare URLs, "
    "strike) are not copied (docs/FOR-COORDINATOR.md); a custom math builder is an app's own",
    "ReaderOptions",
    "MathBuilder",
)
_group(
    "the diff's data model, reached through Diff and the diff view (shown there); an app reads "
    "a hunk or a header only to build its own view",
    "DiffApplyError",
    "DiffHeader",
    "FileStatus",
    "DEFAULT_DIFF_PALETTE",
    "DARK_DIFF_PALETTE",
)
_group(
    "a transport for diffs that arrive as one stream of unified-diff text; the demo feeds the "
    "markdown stream and builds its diff from two texts (Diff.from_texts), the common case",
    "UnifiedDiffStream",
)
_group(
    "reaches a formula at the layout-block level: `formula_spans(block)` answered an empty tuple "
    "for every block of a view in this build (tried on the demo's own document), so the demo "
    "prints what the reader found instead (each formula's source, display flag and state, from "
    "`MarkdownText.formulas`) and draws a refused one as code (docs/FOR-COORDINATOR.md)",
    "formula_spans",
    "FormulaSpan",
    "MathRefused",
)

# Names a newer imscribe adds to `__all__` than the floor (0.3.0) has: each is listed only when the
# installed imscribe exports it, so the listing stays equal to `imscribe.__all__` on every version.
_NOT_ADOPTED_YET = (
    "imfeel 0.2.0 does not adopt this: its copy path stays on the view's own copy_format "
    "(shown on the stream and fenced-diff pages); a later release may use it"
)
_group(
    _NOT_ADOPTED_YET,
    *(name for name in ("CopySource",) if name in imscribe.__all__),
)
