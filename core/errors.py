"""Domain exceptions for YouTube Audio Downloader.

Error classification follows backend-engineering methodology:
- Validation (400): Client sent invalid input
- Authentication (401): Credentials invalid/expired
- Not Found (404): Resource doesn't exist
- Conflict (409): Operation conflicts with current state
- Rate Limited (429): Too many requests
- Internal (500): Unexpected server error
- Unavailable (503): Service temporarily unavailable
"""

from __future__ import annotations
from dataclasses import dataclass
from typing import Optional, List, Dict, Any


@dataclass(frozen=True)
class ErrorDetail:
    """Structured error detail for programmatic handling."""
    field: str
    reason: str
    code: Optional[str] = None


class YTDLError(Exception):
    """Base exception for all YouTube downloader errors."""
    
    def __init__(
        self,
        message: str,
        code: str = "INTERNAL_ERROR",
        details: Optional[List[ErrorDetail]] = None,
        retry_after: Optional[int] = None,
        request_id: Optional[str] = None,
    ):
        super().__init__(message)
        self.message = message
        self.code = code
        self.details = details or []
        self.retry_after = retry_after
        self.request_id = request_id
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to structured error response."""
        return {
            "error": {
                "code": self.code,
                "message": self.message,
                "details": [
                    {"field": d.field, "reason": d.reason, "code": d.code}
                    for d in self.details
                ],
                "retry_after_seconds": self.retry_after,
                "request_id": self.request_id,
            }
        }


# 400 - Validation Errors
class ValidationError(YTDLError):
    """Client sent invalid input."""
    
    def __init__(
        self,
        message: str = "Invalid request",
        details: Optional[List[ErrorDetail]] = None,
        request_id: Optional[str] = None,
    ):
        super().__init__(
            message=message,
            code="VALIDATION_ERROR",
            details=details,
            request_id=request_id,
        )


class InvalidURLError(ValidationError):
    """Invalid YouTube URL provided."""
    
    def __init__(self, url: str, request_id: Optional[str] = None):
        super().__init__(
            message=f"Invalid YouTube URL: {url}",
            details=[ErrorDetail(field="url", reason="must be a valid YouTube video or playlist URL")],
            request_id=request_id,
        )


class InvalidFormatError(ValidationError):
    """Invalid audio format requested."""
    
    def __init__(self, format: str, request_id: Optional[str] = None):
        super().__init__(
            message=f"Unsupported audio format: {format}",
            details=[ErrorDetail(field="format", reason=f"supported formats: m4a, mp3")],
            request_id=request_id,
        )


# 401 - Authentication Errors
class AuthenticationError(YTDLError):
    """Authentication failed or credentials invalid."""
    
    def __init__(
        self,
        message: str = "Authentication required",
        request_id: Optional[str] = None,
    ):
        super().__init__(
            message=message,
            code="AUTHENTICATION_ERROR",
            request_id=request_id,
        )


class CookieError(AuthenticationError):
    """Cookie file missing or invalid."""
    
    def __init__(self, message: str = "Invalid or missing cookies", request_id: Optional[str] = None):
        super().__init__(message=message, request_id=request_id)


# 404 - Not Found Errors
class NotFoundError(YTDLError):
    """Resource not found."""
    
    def __init__(
        self,
        message: str = "Resource not found",
        resource_type: str = "resource",
        resource_id: str = "",
        request_id: Optional[str] = None,
    ):
        super().__init__(
            message=message,
            code="NOT_FOUND",
            details=[ErrorDetail(field=resource_type, reason=f"{resource_type} not found: {resource_id}")] if resource_id else [],
            request_id=request_id,
        )


class VideoNotFoundError(NotFoundError):
    """Video not found or unavailable."""
    
    def __init__(self, video_id: str, request_id: Optional[str] = None):
        super().__init__(
            message=f"Video not found: {video_id}",
            resource_type="video",
            resource_id=video_id,
            request_id=request_id,
        )


class PlaylistNotFoundError(NotFoundError):
    """Playlist not found or unavailable."""
    
    def __init__(self, playlist_id: str, request_id: Optional[str] = None):
        super().__init__(
            message=f"Playlist not found: {playlist_id}",
            resource_type="playlist",
            resource_id=playlist_id,
            request_id=request_id,
        )


# 409 - Conflict Errors
class ConflictError(YTDLError):
    """Operation conflicts with current state."""
    
    def __init__(
        self,
        message: str = "Operation cannot complete due to current state",
        request_id: Optional[str] = None,
    ):
        super().__init__(
            message=message,
            code="CONFLICT",
            request_id=request_id,
        )


class DownloadInProgressError(ConflictError):
    """Download already in progress for this video."""
    
    def __init__(self, video_id: str, request_id: Optional[str] = None):
        super().__init__(
            message=f"Download already in progress for video: {video_id}",
            request_id=request_id,
        )


# 429 - Rate Limit Errors
class RateLimitError(YTDLError):
    """Too many requests - rate limited by YouTube."""
    
    def __init__(
        self,
        message: str = "Rate limited by YouTube",
        retry_after: int = 60,
        request_id: Optional[str] = None,
    ):
        super().__init__(
            message=message,
            code="RATE_LIMITED",
            retry_after=retry_after,
            request_id=request_id,
        )


# 500 - Internal Errors
class InternalError(YTDLError):
    """Unexpected internal error."""
    
    def __init__(
        self,
        message: str = "An unexpected error occurred",
        original_error: Optional[Exception] = None,
        request_id: Optional[str] = None,
    ):
        details = []
        if original_error:
            details.append(ErrorDetail(
                field="internal",
                reason=f"{type(original_error).__name__}: {original_error}",
                code="INTERNAL_EXCEPTION"
            ))
        super().__init__(
            message=message,
            code="INTERNAL_ERROR",
            details=details,
            request_id=request_id,
        )


class FFmpegError(InternalError):
    """FFmpeg processing failed."""
    
    def __init__(self, message: str, request_id: Optional[str] = None):
        super().__init__(
            message=f"FFmpeg error: {message}",
            request_id=request_id,
        )


class FileSystemError(InternalError):
    """File system operation failed."""
    
    def __init__(self, operation: str, path: str, original_error: Exception, request_id: Optional[str] = None):
        super().__init__(
            message=f"File system error during {operation}: {path}",
            original_error=original_error,
            request_id=request_id,
        )


# 503 - Unavailable Errors
class UnavailableError(YTDLError):
    """Service temporarily unavailable."""
    
    def __init__(
        self,
        message: str = "Service temporarily unavailable",
        retry_after: int = 30,
        request_id: Optional[str] = None,
    ):
        super().__init__(
            message=message,
            code="SERVICE_UNAVAILABLE",
            retry_after=retry_after,
            request_id=request_id,
        )


class NetworkError(UnavailableError):
    """Network connectivity issue."""
    
    def __init__(self, message: str, request_id: Optional[str] = None):
        super().__init__(
            message=f"Network error: {message}",
            retry_after=30,
            request_id=request_id,
        )


class YouTubeUnavailableError(UnavailableError):
    """YouTube service unavailable or blocking requests."""
    
    def __init__(self, message: str = "YouTube is temporarily unavailable", request_id: Optional[str] = None):
        super().__init__(
            message=message,
            retry_after=60,
            request_id=request_id,
        )


# Circuit Breaker
class CircuitOpenError(UnavailableError):
    """Circuit breaker is open - too many recent failures."""
    
    def __init__(self, operation: str, retry_after: int = 30, request_id: Optional[str] = None):
        super().__init__(
            message=f"Circuit breaker open for {operation}. Too many recent failures.",
            retry_after=retry_after,
            request_id=request_id,
        )


# Helper function to classify yt-dlp exceptions
def classify_ytdlp_error(error: Exception, request_id: Optional[str] = None) -> YTDLError:
    """Convert yt-dlp exception to domain exception."""
    error_msg = str(error).lower()
    
    # Network errors
    if any(keyword in error_msg for keyword in [
        "connection", "timeout", "network", "dns", "ssl", "certificate",
        "unreachable", "refused", "reset", "broken pipe"
    ]):
        return NetworkError(str(error), request_id=request_id)
    
    # YouTube specific errors
    if any(keyword in error_msg for keyword in [
        "video unavailable", "private video", "deleted video",
        "age restricted", "copyright", "geo"
    ]):
        return VideoNotFoundError("unknown", request_id=request_id)
    
    if "rate limit" in error_msg or "too many requests" in error_msg or "429" in error_msg:
        return RateLimitError(request_id=request_id)
    
    if "sign in" in error_msg or "login required" in error_msg or "cookies" in error_msg:
        return CookieError(str(error), request_id=request_id)
    
    if "ffmpeg" in error_msg:
        return FFmpegError(str(error), request_id=request_id)
    
    if "no space" in error_msg or "disk full" in error_msg:
        return FileSystemError("write", "download directory", error, request_id=request_id)
    
    # Default to internal error
    return InternalError(
        message="Download failed",
        original_error=error,
        request_id=request_id,
    )