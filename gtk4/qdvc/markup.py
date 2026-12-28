"""Inline Markdown as Pango markup, for Gtk.Label (with clickable links) and
for the cards drawn with Pango and Cairo (where links are only coloured).
No GTK imports: the markup is plain text."""

from __future__ import annotations

from html import escape as _html_escape

from . import inline as I


def escape(text: str) -> str:
    """Text for Pango markup. (Like GLib.markup_escape_text.)"""
    return _html_escape(text or "", quote=True)


def inline_markup(inlines: list, *, link_colour: str | None = None, code_background: str | None = None,
                  code_alpha: int = 12, clickable: bool = True) -> str:
    """`inlines` as Pango markup. Links become <a href> when `clickable` (Gtk.Label
    handles them), else coloured, underlined spans. Images show as [alt]."""
    out: list[str] = []

    def walk(xs):
        for x in xs:
            if isinstance(x, I.Text):
                out.append(escape(x.text))
            elif isinstance(x, I.CodeSpan):
                attrs = 'font_family="monospace" size="92%"'
                if code_background:
                    attrs += f' background="{code_background}" bgalpha="{code_alpha}%"'
                out.append(f"<span {attrs}>{escape(x.text)}</span>")
            elif isinstance(x, I.Emph):
                out.append("<i>")
                walk(x.children)
                out.append("</i>")
            elif isinstance(x, I.Strong):
                out.append("<b>")
                walk(x.children)
                out.append("</b>")
            elif isinstance(x, I.Strike):
                out.append("<s>")
                walk(x.children)
                out.append("</s>")
            elif isinstance(x, I.Link):
                title = f' title="{escape(x.title)}"' if x.title else ""
                if clickable:
                    out.append(f'<a href="{escape(x.href)}"{title}>')
                    walk(x.children)
                    out.append("</a>")
                else:
                    colour = f' foreground="{link_colour}"' if link_colour else ""
                    out.append(f'<span underline="single"{colour}>')
                    walk(x.children)
                    out.append("</span>")
            elif isinstance(x, I.Image):
                out.append(escape(f"[{x.alt}]" if x.alt else "[image]"))
            elif isinstance(x, I.SoftBreak):
                out.append(" ")
            elif isinstance(x, I.HardBreak):
                out.append("\n")

    walk(inlines)
    return "".join(out)


def markdown_markup(text: str, **kw) -> str:
    return inline_markup(I.parse(text), **kw)
