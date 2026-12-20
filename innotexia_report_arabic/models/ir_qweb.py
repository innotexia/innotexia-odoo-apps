"""Bilingual report templates.

When a PDF report is rendered with the context key ``iar_bilingual`` (set by
``ir.actions.report``), every QWeb template is loaded twice: in the language
of the document and in the second language. Both trees have the same shape,
only the translated texts differ, so each static text of the first tree gets
its translation next to it ("Invoice / فاتورة"). Values (``t-field``,
``t-out``...) are never touched.
"""
import re
from copy import deepcopy

from lxml import etree

from odoo import models

WS = re.compile(r"^(\s*)(.*?)(\s*)$", re.S)
SKIP_TAGS = {"script", "style", "title", "head", "meta", "link", "option", "textarea"}
SKIP_ATTRS = ("t-ignore", "t-value")
DYNAMIC_ATTRS = ("t-out", "t-esc", "t-field", "t-raw")
RTL_LANGS = ("ar", "fa", "he", "ur")
# "Under the text" is used for column headers and bold labels; elsewhere (titles, sentences,
# "Page 1 / 2") the second text stays on the same line.
STACK_TAGS = {"th", "td", "strong", "b", "label"}


def parse_key(key):
    """'ar_001|inline|fr_FR' -> ('ar_001', 'inline', 'fr_FR')."""
    parts = (key or "").split("|") + ["", "", ""]
    return parts[0], parts[1] or "inline", parts[2]


def second_lang(key, lang1):
    """Language printed next to ``lang1``, or False.

    When the document is already in the second language (an Arabic-speaking
    customer), the fallback language of the company is printed instead.
    """
    lang2, _style, fallback = parse_key(key)
    if lang2 and lang1 == lang2:
        lang2 = fallback
    return lang2 if lang2 and lang2 != lang1 else False


def _pair(text1, text2):
    """(leading space, text1, text2, trailing space) when both texts are words that differ."""
    if not text1 or not text2:
        return None
    m1, m2 = WS.match(text1), WS.match(text2)
    core1, core2 = m1.group(2), m2.group(2)
    if not core1 or not core2 or core1 == core2:
        return None
    if not any(ch.isalpha() for ch in core2):
        return None
    return m1.group(1), core1, core2, m1.group(3)


def _is_rtl(lang):
    return (lang or "").split("_")[0] in RTL_LANGS


def _span(text, stacked, lang2):
    direction = "rtl" if _is_rtl(lang2) else "ltr"
    if not stacked:
        span = etree.Element("span")
        span.set("class", "iar_l2")
        span.set("dir", direction)
        span.text = text
        return span
    # block keeps the alignment of the cell; the inner span has the direction of the text
    block = etree.Element("span")
    block.set("class", "iar_l2 iar_stacked")
    inner = etree.SubElement(block, "span")
    inner.set("dir", direction)
    inner.text = text
    return block


def _skip(node):
    if not isinstance(node.tag, str) or node.tag in SKIP_TAGS:
        return True
    if any(node.get(attr) is not None for attr in SKIP_ATTRS):
        return True
    # <t t-set="x">text</t> is a plain value (maybe used in an attribute): left alone.
    # <t t-set="layout_document_title"><span>Invoice</span>...</t> is HTML: translated.
    return node.get("t-set") is not None and not any(isinstance(child.tag, str) for child in node)


def _collect(node1, node2, edits):
    """Walk both trees together. A part whose shape differs (a translator moved a tag) is left alone."""
    if node1.tag != node2.tag or _skip(node1):
        return
    children1, children2 = list(node1), list(node2)
    same_shape = len(children1) == len(children2) and all(
        a.tag == b.tag for a, b in zip(children1, children2))
    if not same_shape:
        return
    if not any(node1.get(attr) is not None for attr in DYNAMIC_ATTRS):
        pair = _pair(node1.text, node2.text)
        if pair:
            edits.append(("text", node1, pair))
    for child1, child2 in zip(children1, children2):
        _collect(child1, child2, edits)
        if isinstance(child1.tag, str):
            pair = _pair(child1.tail, child2.tail)
            if pair:
                edits.append(("tail", child1, pair))


def merge_trees(tree1, tree2, style, lang2, lang1="en_US"):
    """Add the texts of ``tree2`` next to those of ``tree1`` (in place). False if nothing matches."""
    if tree1.tag != tree2.tag:
        return False
    edits = []
    _collect(tree1, tree2, edits)
    # A direction mark after the added text keeps what follows (page numbers...) in place.
    mark = "\u200f" if _is_rtl(lang1) else "\u200e"
    for kind, node, (lead, core1, core2, trail) in edits:
        container = node if kind == "text" else node.getparent()
        holder = container.getparent()
        stacked = style == "stacked" and (
            container.tag in STACK_TAGS or (container.tag == "span" and holder is not None and holder.tag in STACK_TAGS))
        separator = "" if stacked else " / "
        span = _span(core2, stacked, lang2)
        span.tail = mark + trail
        if kind == "text":
            node.text = lead + core1 + separator
            node.insert(0, span)
        else:
            node.tail = lead + core1 + separator
            parent = node.getparent()
            parent.insert(parent.index(node) + 1, span)
    return True


class IrQweb(models.AbstractModel):
    _inherit = "ir.qweb"

    def _get_template_cache_keys(self):
        return super()._get_template_cache_keys() + ["iar_bilingual"]

    def _get_template(self, template):
        res = super()._get_template(template)
        key = self.env.context.get("iar_bilingual")
        if not key or isinstance(template, etree._Element):
            return res
        lang2 = second_lang(key, self.env.lang or "en_US")
        if not lang2:
            return res
        try:
            other = super(IrQweb, self.with_context(lang=lang2, iar_bilingual=False))._get_template(template)
        except Exception:  # noqa: BLE001 - never break a report because of the second language
            return res
        tree = deepcopy(res[0])
        if not merge_trees(tree, other[0], parse_key(key)[1], lang2, self.env.lang or "en_US"):
            return res
        return (tree,) + tuple(res[1:])
