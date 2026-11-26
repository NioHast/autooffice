"""Tes konversi OMML: ekstraksi, cache, runner gagal, dan determinisme."""

import io
import subprocess
import zipfile
from collections.abc import Sequence
from pathlib import Path

import pytest
from lxml import etree

import autooffice.deck.math.omml as omml_module
from autooffice.deck.errors import DECK_RENDER, DeckError
from autooffice.deck.math.omml import (
    A14_M,
    M_OMATH,
    M_OMATH_PARA,
    PandocOmml,
    convert_latex,
)

A14_NS = "http://schemas.microsoft.com/office/drawing/2010/main"
M_NS = "http://schemas.openxmlformats.org/officeDocument/2006/math"
SLIDE_PART = "ppt/slides/slide1.xml"


def _slide(markup: str) -> bytes:
    """Bungkus markup dalam root XML dengan namespace a14 dan m."""
    return f'<root xmlns:a14="{A14_NS}" xmlns:m="{M_NS}">{markup}</root>'.encode()


def _inline_markup(text: str = "x") -> str:
    return f"<a14:m><m:oMath><m:r><m:t>{text}</m:t></m:r></m:oMath></a14:m>"


def _display_markup() -> str:
    return "<a14:m><m:oMathPara><m:oMath><m:r><m:t>x</m:t></m:r></m:oMath></m:oMathPara></a14:m>"


def _pptx(slide: bytes, *, part: str = SLIDE_PART) -> bytes:
    """Buat arsip PPTX minimal yang memuat satu part slide."""
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr(part, slide)
    return buffer.getvalue()


def _runner(
    payload: bytes | None = None,
    *,
    returncode: int = 0,
    stderr: bytes | str | None = b"",
    write: bool = True,
) -> omml_module.CommandRunner:
    """Runner Pandoc palsu yang menulis PPTX ke path --output."""

    def run(
        command: Sequence[str],
        data: bytes,
        timeout: float,
    ) -> subprocess.CompletedProcess[bytes]:
        del data, timeout
        if write:
            output = Path(command[list(command).index("--output") + 1])
            output.write_bytes(payload if payload is not None else _pptx(_slide(_inline_markup())))
        return subprocess.CompletedProcess(list(command), returncode, stdout=b"", stderr=stderr)

    return run


def _raising_runner(error: BaseException) -> omml_module.CommandRunner:
    """Runner Pandoc palsu yang melempar error."""

    def run(
        command: Sequence[str],
        data: bytes,
        timeout: float,
    ) -> subprocess.CompletedProcess[bytes]:
        del command, data, timeout
        raise error

    return run


def _convert(
    tmp_path: Path,
    *,
    payload: bytes | None = None,
    kind: str = "inline",
) -> etree._Element:
    converter = PandocOmml(tmp_path / "cache", runner=_runner(payload))
    return converter.convert("x", kind, path="slides[0].title")


def test_convert_inline_returns_a14_m_with_omath(tmp_path: Path) -> None:
    element = _convert(tmp_path)

    assert element.tag == A14_M
    assert element.find(f".//{M_OMATH}") is not None
    assert element.find(f".//{M_OMATH_PARA}") is None


def test_convert_display_adds_a14_wrapper_when_missing(tmp_path: Path) -> None:
    payload = _pptx(_slide("<m:oMathPara><m:oMath><m:r><m:t>x</m:t></m:r></m:oMath></m:oMathPara>"))

    element = _convert(tmp_path, payload=payload, kind="display")

    assert element.tag == A14_M
    assert element.find(f".//{M_OMATH_PARA}") is not None


def test_convert_display_reuses_existing_a14_wrapper(tmp_path: Path) -> None:
    element = _convert(tmp_path, payload=_pptx(_slide(_display_markup())), kind="display")

    assert element.tag == A14_M
    assert element.find(f".//{M_OMATH_PARA}") is not None


def test_convert_display_finds_a14_wrapper_through_parent(tmp_path: Path) -> None:
    payload = _pptx(
        _slide(
            "<a14:m><m:r><m:oMathPara><m:oMath><m:r><m:t>x</m:t></m:r>"
            "</m:oMath></m:oMathPara></m:r></a14:m>"
        )
    )

    element = _convert(tmp_path, payload=payload, kind="display")

    assert element.tag == A14_M
    assert element.find(f".//{M_OMATH_PARA}") is not None


def test_convert_escapes_xml_text_safely(tmp_path: Path) -> None:
    payload = _pptx(_slide(_inline_markup("x &amp; y &lt; z")))

    element = _convert(tmp_path, payload=payload)

    text = "".join(element.itertext())
    assert text == "x & y < z"
    serialized = etree.tostring(element)
    assert b"&amp;" in serialized
    assert b"&lt;" in serialized


def test_convert_output_is_deterministic_across_temp_metadata(tmp_path: Path) -> None:
    first_payload = _pptx(_slide(f'{_inline_markup()}<meta timestamp="1"/>'))
    second_payload = _pptx(_slide(f'{_inline_markup()}<meta timestamp="2"/>'))

    first = PandocOmml(tmp_path / "first", runner=_runner(first_payload)).convert(
        "x",
        "inline",
        path="slides[0].title",
    )
    second = PandocOmml(tmp_path / "second", runner=_runner(second_payload)).convert(
        "x",
        "inline",
        path="slides[0].title",
    )

    assert etree.tostring(first) == etree.tostring(second)


def test_decode_stream_handles_missing_and_text_values() -> None:
    assert omml_module._decode_stream(None) == ""
    assert omml_module._decode_stream("pesan") == "pesan"
    assert omml_module._decode_stream(b"pesan") == "pesan"


def test_pandoc_failure_without_stderr_has_no_detail(tmp_path: Path) -> None:
    converter = PandocOmml(
        tmp_path / "cache",
        runner=_runner(returncode=1, stderr=None),
    )

    with pytest.raises(DeckError) as caught:
        converter.convert("x", "inline", path="slides[0].title")

    assert caught.value.code == DECK_RENDER
    assert "Pandoc gagal (kode 1)" in caught.value.message
    assert "None" not in caught.value.message


def test_pandoc_failure_with_text_stderr_reports_detail(tmp_path: Path) -> None:
    converter = PandocOmml(
        tmp_path / "cache",
        runner=_runner(returncode=2, stderr="rusak"),
    )

    with pytest.raises(DeckError) as caught:
        converter.convert("x", "inline", path="slides[0].title")

    assert "kode 2" in caught.value.message
    assert "rusak" in caught.value.message


def test_pandoc_timeout_is_domain_error(tmp_path: Path) -> None:
    converter = PandocOmml(
        tmp_path / "cache",
        runner=_raising_runner(subprocess.TimeoutExpired(["pandoc"], 1.0)),
    )

    with pytest.raises(DeckError) as caught:
        converter.convert("x", "inline", path="slides[0].title")

    assert caught.value.code == DECK_RENDER
    assert "batas waktu" in caught.value.message


def test_pandoc_executable_error_is_domain_error(tmp_path: Path) -> None:
    converter = PandocOmml(
        tmp_path / "cache",
        runner=_raising_runner(FileNotFoundError("pandoc tidak ada")),
    )

    with pytest.raises(DeckError) as caught:
        converter.convert("x", "inline", path="slides[0].title")

    assert caught.value.code == DECK_RENDER
    assert "gagal dijalankan" in caught.value.message


def test_pandoc_without_output_pptx_is_domain_error(tmp_path: Path) -> None:
    converter = PandocOmml(tmp_path / "cache", runner=_runner(write=False))

    with pytest.raises(DeckError) as caught:
        converter.convert("x", "inline", path="slides[0].title")

    assert "tidak menghasilkan PPTX" in caught.value.message


def test_pandoc_output_with_invalid_zip_is_domain_error(tmp_path: Path) -> None:
    converter = PandocOmml(tmp_path / "cache", runner=_runner(b"bukan pptx"))

    with pytest.raises(DeckError) as caught:
        converter.convert("x", "inline", path="slides[0].title")

    assert "PPTX Pandoc tidak memuat" in caught.value.message


def test_pandoc_output_without_slide_part_is_domain_error(tmp_path: Path) -> None:
    payload = _pptx(_slide(_inline_markup()), part="ppt/presentation.xml")
    converter = PandocOmml(tmp_path / "cache", runner=_runner(payload))

    with pytest.raises(DeckError) as caught:
        converter.convert("x", "inline", path="slides[0].title")

    assert SLIDE_PART in caught.value.message


def test_invalid_math_xml_is_domain_error(tmp_path: Path) -> None:
    converter = PandocOmml(tmp_path / "cache", runner=_runner(_pptx(b"<rusak")))

    with pytest.raises(DeckError) as caught:
        converter.convert("x", "inline", path="slides[0].title")

    assert caught.value.code == DECK_RENDER
    assert "XML math tidak valid" in caught.value.message


@pytest.mark.parametrize(
    ("markup", "count"),
    [
        ("", 0),
        (f"{_inline_markup()}{_inline_markup()}", 2),
    ],
    ids=["tanpa-elemen", "dua-elemen"],
)
def test_inline_requires_exactly_one_math_element(
    tmp_path: Path,
    markup: str,
    count: int,
) -> None:
    converter = PandocOmml(tmp_path / "cache", runner=_runner(_pptx(_slide(markup))))

    with pytest.raises(DeckError) as caught:
        converter.convert("x", "inline", path="slides[0].title")

    assert f"menghasilkan {count} elemen a14:m" in caught.value.message


@pytest.mark.parametrize(
    ("markup", "count"),
    [
        ("", 0),
        (
            "<m:oMathPara><m:oMath/></m:oMathPara><m:oMathPara><m:oMath/></m:oMathPara>",
            2,
        ),
    ],
    ids=["tanpa-elemen", "dua-elemen"],
)
def test_display_requires_exactly_one_math_paragraph(
    tmp_path: Path,
    markup: str,
    count: int,
) -> None:
    converter = PandocOmml(tmp_path / "cache", runner=_runner(_pptx(_slide(markup))))

    with pytest.raises(DeckError) as caught:
        converter.convert("x", "display", path="slides[0].title")

    assert f"menghasilkan {count} elemen m:oMathPara" in caught.value.message


@pytest.mark.parametrize(
    ("xml", "kind", "message"),
    [
        (f'<m:oMath xmlns:m="{M_NS}"/>', "inline", "bukan a14:m"),
        (f'<a14:m xmlns:a14="{A14_NS}"/>', "inline", "tidak memuat m:oMath"),
        (
            f'<a14:m xmlns:a14="{A14_NS}"><m:oMath xmlns:m="{M_NS}"/></a14:m>',
            "display",
            "tidak memuat m:oMathPara",
        ),
    ],
    ids=["tag-salah", "tanpa-omath", "display-tanpa-omathpara"],
)
def test_validate_math_rejects_invalid_elements(
    xml: str,
    kind: str,
    message: str,
) -> None:
    with pytest.raises(DeckError) as caught:
        omml_module._validate_math(etree.fromstring(xml), kind, "slides[0].title")

    assert caught.value.code == DECK_RENDER
    assert message in caught.value.message


def test_invalid_cache_entry_is_discarded_and_regenerated(tmp_path: Path) -> None:
    cache = tmp_path / "cache"
    cache.mkdir()
    digest = omml_module._cache_digest("x", "inline")
    cache_file = cache / f"{omml_module.CACHE_PREFIX}{digest}.xml"
    cache_file.write_bytes(b"<rusak")
    calls: list[tuple[str, ...]] = []
    base = _runner()

    def counting(
        command: Sequence[str],
        data: bytes,
        timeout: float,
    ) -> subprocess.CompletedProcess[bytes]:
        calls.append(tuple(command))
        return base(command, data, timeout)

    element = PandocOmml(cache, runner=counting).convert(
        "x",
        "inline",
        path="slides[0].title",
    )

    assert element.tag == A14_M
    assert len(calls) == 1
    cached = omml_module._parse_cached(cache_file.read_bytes(), "inline", str(cache_file))
    assert cached.tag == A14_M


def test_cache_read_error_is_treated_as_miss(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    cache_file = tmp_path / "cache.xml"
    cache_file.write_bytes(b"<isi/>")

    def broken_read(self: Path) -> bytes:
        raise OSError("gagal baca")

    monkeypatch.setattr(Path, "read_bytes", broken_read)

    assert omml_module._read_cache(cache_file, "inline") is None


def test_cache_write_failure_is_domain_error(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    cache = tmp_path / "cache"

    def fail_replace(*args: object, **kwargs: object) -> None:
        raise OSError("disk penuh")

    monkeypatch.setattr(omml_module.os, "replace", fail_replace)
    converter = PandocOmml(cache, runner=_runner())

    with pytest.raises(DeckError) as caught:
        converter.convert("x", "inline", path="slides[0].title")

    assert caught.value.code == DECK_RENDER
    assert "cache math tidak dapat ditulis" in caught.value.message
    assert list(cache.glob("*.tmp")) == []


def test_cache_descriptor_failure_closes_file_and_removes_temporary(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    cache = tmp_path / "cache"

    def fail_fdopen(*args: object, **kwargs: object) -> None:
        raise OSError("fdopen gagal")

    monkeypatch.setattr(omml_module.os, "fdopen", fail_fdopen)
    converter = PandocOmml(cache, runner=_runner())

    with pytest.raises(DeckError) as caught:
        converter.convert("x", "inline", path="slides[0].title")

    assert "cache math tidak dapat ditulis" in caught.value.message
    assert list(cache.glob("*.tmp")) == []


def test_convert_memoizes_and_returns_deep_copies(tmp_path: Path) -> None:
    calls: list[tuple[str, ...]] = []
    base = _runner()

    def counting(
        command: Sequence[str],
        data: bytes,
        timeout: float,
    ) -> subprocess.CompletedProcess[bytes]:
        calls.append(tuple(command))
        return base(command, data, timeout)

    converter = PandocOmml(tmp_path / "cache", runner=counting)
    first = converter.convert("x", "inline", path="slides[0].title")
    second = converter.convert("x", "inline", path="slides[0].title")

    assert len(calls) == 1
    assert first is not second
    second.set("data-test", "berubah")
    assert first.get("data-test") is None


def test_convert_latex_wrapper_returns_math(tmp_path: Path) -> None:
    element = convert_latex(
        "x",
        "inline",
        tmp_path / "cache",
        path="slides[0].title",
        runner=_runner(),
    )

    assert element.tag == A14_M
    assert element.find(f".//{M_OMATH}") is not None
