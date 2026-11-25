"""Tipe dan runner kontrak kode mesin DOCX clean room."""

from collections.abc import Callable, Mapping
from dataclasses import dataclass, field

__all__ = ["Case", "ConfigKey", "Contract", "Invariant", "run_cases"]


@dataclass(frozen=True)
class Invariant:
    """Invarian bernama dengan pemeriksa yang dapat dipanggil."""

    name: str
    check: Callable[[], object]


@dataclass(frozen=True)
class Case:
    """Satu kasus kontrak: input, harapan, dan kode error opsional."""

    name: str
    given: Callable[[], object]
    expect: object | type[Exception]
    error_code: str | None = None


@dataclass(frozen=True)
class ConfigKey:
    """Satu kunci konfigurasi yang dimiliki jalur kerja beserta kasus negatifnya.

    ``path`` memakai bentuk bertitik seperti ``captions.table.label``,
    ``owner`` menyebut berkas tempat nilai ditulis, ``required_when``
    menjelaskan kapan kunci wajib ada, dan ``negative_case`` menamai ``Case``
    yang menguji kunci hilang atau tidak valid.
    """

    path: str
    owner: str
    required_when: str
    negative_case: str


@dataclass(frozen=True)
class Contract:
    """Kontrak satu jalur kerja beserta cakupan, invarian, dan kasusnya.

    ``config`` mencatat kunci konfigurasi yang dimiliki jalur kerja.
    ``literals`` mencatat teks tampilan yang sah berada di kode; setiap
    literal wajib punya alasan di ``literal_reasons``. ``shared_lane``
    mengizinkan beberapa modul kontrak berbagi satu dokumen jalur kerja
    dengan jumlah kasus gabungan.
    """

    lane: str
    scope: tuple[str, ...]
    implemented: bool
    invariants: tuple[Invariant, ...]
    error_codes: tuple[str, ...]
    budget_ms: int | None
    cases: tuple[Case, ...]
    config: tuple[ConfigKey, ...] = ()
    literals: tuple[str, ...] = ()
    literal_reasons: Mapping[str, str] = field(default_factory=dict)
    shared_lane: bool = False


def _expected_exception(expect: object) -> type[Exception] | None:
    """Kembalikan tipe exception yang diharapkan, atau None."""
    if isinstance(expect, type) and issubclass(expect, Exception):
        return expect
    return None


def run_cases(contract: Contract) -> list[str]:
    """Jalankan kasus kontrak dan kembalikan daftar pelanggaran.

    Kasus tidak dieksekusi selama ``implemented`` bernilai False karena
    implementasi dan kasus nyata masih placeholder. Setelah implementasi
    tersedia, setiap kasus harus mengembalikan nilai yang sama dengan
    ``expect`` atau melempar exception yang diminta.
    """
    if not contract.implemented:
        return []
    violations: list[str] = []
    for case in contract.cases:
        expected_error = _expected_exception(case.expect)
        try:
            value = case.given()
        except Exception as error:  # noqa: BLE001
            if expected_error is None:
                violations.append(
                    f"{contract.lane}/{case.name}: error tak terduga "
                    f"{type(error).__name__}: {error}"
                )
            elif not isinstance(error, expected_error):
                violations.append(
                    f"{contract.lane}/{case.name}: error {type(error).__name__}, "
                    f"diharapkan {expected_error.__name__}"
                )
            continue
        if expected_error is not None:
            violations.append(
                f"{contract.lane}/{case.name}: tidak melempar {expected_error.__name__}"
            )
        elif value != case.expect:
            violations.append(
                f"{contract.lane}/{case.name}: hasil {value!r}, diharapkan {case.expect!r}"
            )
    return violations
