# Code Quality Improvements - Implementation Plan

Based on backend-engineering methodology review.

## Phase 1: Error Handling & Logging (Critical)

### 1.1 Replace print() with Structured Logging
- [ ] Add `logging` module with structured format
- [ ] Replace all `print()` statements in:
  - `core/downloader.py` (lines 62, 74, 83, 92, 156, 332, 407)
  - `api/bridge.py` (lines 31, 56, 88, 90, 106)
  - `main.py` (lines 16-20)
  - `utils/auth.py` (lines 15, 17)
- [ ] Add request_id correlation for download operations

### 1.2 Error Classification System
- [ ] Create `core/errors.py` with error taxonomy:
  - `ValidationError` (400) - invalid URL, format
  - `AuthenticationError` (401) - cookies, auth
  - `NotFoundError` (404) - video not found
  - `RateLimitError` (429) - YouTube throttling
  - `InternalError` (500) - unexpected failures
  - `UnavailableError` (503) - network, yt-dlp issues
- [ ] Update `download_audio()` to raise typed exceptions
- [ ] Update `api/bridge.py` to map exceptions to JSON responses

## Phase 2: Integration Resilience (Critical)

### 2.1 Retry with Backoff for yt-dlp
- [ ] Add `tenacity` or custom retry decorator
- [ ] Configure exponential backoff + jitter
- [ ] Max 3 retries for transient failures (network, 5xx)
- [ ] Don't retry validation errors (4xx)

### 2.2 Circuit Breaker Pattern
- [ ] Track consecutive failures per operation
- [ ] Open circuit after 5 failures
- [ ] Half-open after 30 seconds
- [ ] Return 503 when circuit open

### 2.3 Timeout Configuration
- [ ] Add connect/read/write timeouts for yt-dlp
- [ ] Configure per-operation timeouts

## Phase 3: Architecture - Layer Separation (Medium)

### 3.1 Domain Layer (Pure Business Logic)
```
core/
├── domain/
│   ├── models.py          # VideoInfo, DownloadResult, ProgressInfo
│   ├── errors.py          # Domain exceptions
│   └── validators.py      # Pure validation functions (already here)
├── application/
│   ├── download_service.py  # Orchestrates download use cases
│   ├── history_service.py   # History management
│   └── settings_service.py  # Settings management
├── infrastructure/
│   ├── ytdlp_adapter.py     # yt-dlp integration
│   ├── file_storage.py      # File system operations
│   └── json_store.py        # JSON file persistence
└── __init__.py              # Public exports
```

### 3.2 Application Layer (Use Case Orchestration)
- `DownloadService.download_audio(url, options)` - coordinates download
- `HistoryService.add_entry()` - manages history
- `SettingsService.get/set()` - manages settings

### 3.3 Infrastructure Layer (External Concerns)
- `YtdlpAdapter` - wraps yt-dlp with retry/circuit breaker
- `FileStorage` - file operations with validation
- `JsonStore` - atomic JSON read/write

### 3.4 API Layer (Controller)
- `api/bridge.py` - thin controller, maps HTTP/JS to service calls

## Phase 4: Testing Improvements (High)

### 4.1 Unit Tests for Pure Functions
- [ ] `core/validators.py` - all functions (already covered in test_core_download.py)
- [ ] `utils/formatters.py` - all functions (already covered)
- [ ] Add pytest fixtures for test data factories

### 4.2 Integration Tests
- [ ] Test `YtdlpAdapter` with mocked yt-dlp (WireMock style)
- [ ] Test `FileStorage` with temp directories
- [ ] Test `JsonStore` with atomic writes

### 4.3 Test Fixtures
- [ ] Create `tests/factories.py` for VideoInfo, DownloadResult
- [ ] Use `pytest.fixture` for common setups

## Phase 5: API Improvements (Medium)

### 5.1 Structured Error Responses
```json
{
  "error": {
    "code": "VALIDATION_ERROR",
    "message": "Invalid YouTube URL",
    "details": [{"field": "url", "reason": "must be a valid YouTube video URL"}],
    "request_id": "req_abc123"
  }
}
```

### 5.2 Request Validation at Boundary
- [ ] Validate all inputs in `api/bridge.py` before calling services
- [ ] Return 400 for invalid requests with structured details

## Phase 6: Code Style & Tooling (Low)

### 6.1 Fix Ruff Issues
- [ ] Run `ruff check --fix --unsafe-fixes` on all files
- [ ] Add trailing newlines
- [ ] Organize imports
- [ ] Remove unused imports

### 6.2 Type Hints
- [ ] Add type hints to all public functions
- [ ] Run `mypy` with strict settings

---

## Implementation Order

1. **Phase 1** - Error handling (blocks other improvements)
2. **Phase 2** - Integration resilience (prevents production failures)
3. **Phase 3** - Architecture (long-term maintainability)
4. **Phase 4** - Testing (quality assurance)
5. **Phase 5** - API (consumer experience)
6. **Phase 6** - Style (developer experience)

---

## Success Metrics

- [ ] Zero `print()` statements in production code
- [ ] All external calls have retry + circuit breaker
- [ ] Domain layer has zero external dependencies
- [ ] 90%+ unit test coverage for pure functions
- [ ] All errors return structured JSON with request_id
- [ ] Ruff: 0 errors, 0 warnings
- [ ] Mypy: 0 errors on core modules