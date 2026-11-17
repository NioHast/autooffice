"""Tes entry point filter yang dipakai pipeline engine baru."""

import importlib
import importlib.metadata

ENTRY_POINT_NAME = "autooffice-pandoc-filter"
ENTRY_POINT_VALUE = "autooffice.docx_next.filter.__main__:main"


def test_filter_module_exposes_main() -> None:
    module = importlib.import_module("autooffice.docx_next.filter.__main__")

    assert callable(module.main)


def test_filter_console_script_resolves() -> None:
    module = importlib.import_module("autooffice.docx_next.filter.__main__")
    matches = [
        entry
        for entry in importlib.metadata.entry_points(group="console_scripts")
        if entry.name == ENTRY_POINT_NAME
    ]

    assert len(matches) == 1
    assert matches[0].value == ENTRY_POINT_VALUE
    assert matches[0].load() is module.main
