"""Every document type can tell an approver which document it is (DocumentType.describe)."""

import inspect

from buildowl.core.registry import registry, resolve


def test_every_type_describes_itself() -> None:
    for doc_type in registry.document_types():
        assert doc_type.describe, f"{doc_type.code} has no describe hook"
        assert inspect.iscoroutinefunction(resolve(doc_type.describe)), doc_type.code


def test_menu_entries_have_their_own_icon_and_a_heading() -> None:
    items = [i for m in registry.modules.values() for i in m.menu]
    icons = [i.icon for i in items]
    assert all(icons) and len(set(icons)) == len(icons)
    assert all(i.group.startswith("menu.group.") for i in items)
