"""Domain Google AutoOffice: OAuth dan upload Drive.

Import publik dilakukan lazy melalui :func:`__getattr__` supaya memuat paket
ini tidak menarik dependensi Google, tidak membuat client, dan tidak menyentuh
jaringan. Error dasar didefinisikan di sini agar modul domain lain dapat
memakainya tanpa import melingkar.
"""

from importlib import import_module
from typing import TYPE_CHECKING, Any

from autooffice.errors import AutoOfficeError


class GoogleError(AutoOfficeError):
    """Kegagalan operasi Google yang dapat ditampilkan ke pengguna."""

    def __init__(self, message: str, *, code: int | None = None) -> None:
        super().__init__(message)
        self.code = code


class GoogleAuthError(GoogleError):
    """OAuth, token, atau kredensial Google tidak valid."""


class DriveError(GoogleError):
    """Upload atau akses Drive gagal."""


class SheetsError(GoogleError):
    """Operasi spreadsheet, tab, nilai, atau chart Sheets gagal."""


class SlidesError(GoogleError):
    """Operasi presentasi Google Slides gagal."""


class ChartPlaceholderError(SlidesError):
    """Placeholder chart hilang, ganda, atau bertipe salah."""


class TablePreflightError(SlidesError):
    """Table native tidak memenuhi kontrak preflight."""


class GoogleStateError(GoogleError):
    """State Google tidak ada, rusak, atau tidak aman."""


class GoogleSyncError(GoogleError):
    """Push, pull, diff, atau apply teks Google gagal."""


class FakeGoogleError(GoogleError):
    """Fake Google menolak request yang tidak didukung atau tidak valid."""


_EXPORTS: dict[str, tuple[str, str]] = {
    "SLIDES_MIME_TYPE": ("autooffice.google.drive", "SLIDES_MIME_TYPE"),
    "PPTX_MIME_TYPE": ("autooffice.google.drive", "PPTX_MIME_TYPE"),
    "DriveApi": ("autooffice.google.drive", "DriveApi"),
    "GoogleDriveApi": ("autooffice.google.drive", "GoogleDriveApi"),
    "UploadedPresentation": ("autooffice.google.drive", "UploadedPresentation"),
    "upload_presentation": ("autooffice.google.drive", "upload_presentation"),
    "SCOPES": ("autooffice.google.auth", "SCOPES"),
    "OAuthSettings": ("autooffice.google.auth", "OAuthSettings"),
    "TokenStore": ("autooffice.google.auth", "TokenStore"),
    "AuthorizationRequest": ("autooffice.google.auth", "AuthorizationRequest"),
    "begin_authorization": ("autooffice.google.auth", "begin_authorization"),
    "build_consent_url": ("autooffice.google.auth", "build_consent_url"),
    "consent_parameters": ("autooffice.google.auth", "consent_parameters"),
    "create_flow": ("autooffice.google.auth", "create_flow"),
    "default_token_path": ("autooffice.google.auth", "default_token_path"),
    "exchange_code": ("autooffice.google.auth", "exchange_code"),
    "load_credentials": ("autooffice.google.auth", "load_credentials"),
    "run_interactive_authorization": (
        "autooffice.google.auth",
        "run_interactive_authorization",
    ),
}

__all__ = [
    "PPTX_MIME_TYPE",
    "SCOPES",
    "SLIDES_MIME_TYPE",
    "AuthorizationRequest",
    "ChartPlaceholderError",
    "DriveApi",
    "DriveError",
    "FakeGoogleError",
    "GoogleAuthError",
    "GoogleDriveApi",
    "GoogleError",
    "GoogleStateError",
    "GoogleSyncError",
    "OAuthSettings",
    "SheetsError",
    "SlidesError",
    "TablePreflightError",
    "TokenStore",
    "UploadedPresentation",
    "begin_authorization",
    "build_consent_url",
    "consent_parameters",
    "create_flow",
    "default_token_path",
    "exchange_code",
    "load_credentials",
    "run_interactive_authorization",
    "upload_presentation",
]


def __getattr__(name: str) -> Any:
    """Impor simbol publik dari modul pemiliknya secara lazy."""
    target = _EXPORTS.get(name)
    if target is None:
        raise AttributeError(f"module 'autooffice.google' tidak memiliki atribut {name!r}")
    module_name, attribute = target
    value = getattr(import_module(module_name), attribute)
    globals()[name] = value
    return value


if TYPE_CHECKING:  # pragma: no cover - bantuan tipe, bukan kode runtime
    from autooffice.google.auth import (
        SCOPES,
        AuthorizationRequest,
        OAuthSettings,
        TokenStore,
        default_token_path,
    )
    from autooffice.google.drive import DriveApi, GoogleDriveApi, UploadedPresentation
