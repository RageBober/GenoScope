"""Core module - exceptions, security, logging, telemetry."""

from .exceptions import (
    AuthenticationError,
    AuthorizationError,
    BioForgeException,
    FileTooLargeError,
    InvalidFileTypeError,
    NotFoundError,
    PipelineError,
    StorageError,
    ValidationError,
    install_exception_handlers,
)
from .logging import (
    bind_context,
    clear_context,
    get_logger,
    setup_logging,
)
from .security import (
    async_save_upload,
    create_access_token,
    create_refresh_token,
    decode_token,
    hash_password,
    secure_filename,
    validate_file,
    validate_saved_file,
    verify_password,
)
from .telemetry import (
    get_tracer,
    instrument_fastapi,
    instrument_redis,
    instrument_sqlalchemy,
    setup_telemetry,
    traced,
)


__all__ = [
    "AuthenticationError",
    "AuthorizationError",
    # Exceptions
    "BioForgeException",
    "FileTooLargeError",
    "InvalidFileTypeError",
    "NotFoundError",
    "PipelineError",
    "StorageError",
    "ValidationError",
    "async_save_upload",
    "bind_context",
    "clear_context",
    "create_access_token",
    "create_refresh_token",
    "decode_token",
    "get_logger",
    "get_tracer",
    # Security
    "hash_password",
    "install_exception_handlers",
    "instrument_fastapi",
    "instrument_redis",
    "instrument_sqlalchemy",
    "secure_filename",
    # Logging
    "setup_logging",
    # Telemetry
    "setup_telemetry",
    "traced",
    "validate_file",
    "validate_saved_file",
    "verify_password",
]
