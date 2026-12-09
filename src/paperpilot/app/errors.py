"""Failure types the application knows how to explain to the user.

The answer module (mock or Part 1's real one) raises these. The API turns each
one into a clear error code, a plain message and a `retryable` flag, so the
interface can offer a retry. A partial answer is never shown as complete.
"""

from __future__ import annotations


class AppError(Exception):
    code = "internal_error"
    status_code = 500
    retryable = False
    message = "Something went wrong on our side."

    def __init__(self, message: str | None = None):
        super().__init__(message or self.message)
        self.message = message or self.message


class NotFound(AppError):
    code = "not_found"
    status_code = 404
    message = "Not found."


class BackendTimeout(AppError):
    code = "llm_timeout"
    status_code = 504
    retryable = True
    message = "The answer service took too long to respond. Please try again."


class RateLimited(AppError):
    code = "rate_limited"
    status_code = 429
    retryable = True
    message = "Too many requests to the answer service. Wait a moment and try again."


class AuthError(AppError):
    code = "auth_failed"
    status_code = 503
    retryable = False
    message = "The answer service rejected the API key. Check LLM_API_KEY in your .env file."


class MalformedOutput(AppError):
    code = "malformed_output"
    status_code = 502
    retryable = True
    message = "The answer service returned an answer we could not read, so it was not shown."


class InvalidCitation(AppError):
    code = "invalid_citation"
    status_code = 502
    retryable = True
    message = "The answer cited text that is not in this paper, so it was not shown."


class EmptyRetrieval(AppError):
    code = "empty_retrieval"
    status_code = 422
    retryable = False
    message = "No passages in this paper matched the question. Try rephrasing it."


class BackendUnavailable(AppError):
    code = "backend_unavailable"
    status_code = 503
    retryable = False
    message = "The answer module is not available. Check ANSWER_BACKEND in your .env file."
