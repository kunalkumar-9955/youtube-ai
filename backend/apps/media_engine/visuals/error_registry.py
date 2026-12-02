import re
from dataclasses import dataclass
from typing import Dict, Any, Optional


@dataclass(frozen=True)
class VisualErrorSpec:
    code: str
    description: str
    retryable: bool
    auto_strategy: str
    manual_action: str


VISUAL_ERROR_REGISTRY: Dict[str, VisualErrorSpec] = {
    'BUTTON_UNRESPONSIVE': VisualErrorSpec(
        code='BUTTON_UNRESPONSIVE',
        description='Scene visual action control did not dispatch or is locked by an active request.',
        retryable=False,
        auto_strategy='Prevent duplicate dispatch while active and unlock controls on completion.',
        manual_action='Wait for the active visual update to finish, then click Replace again.',
    ),
    'API_REQUEST_FAILURE': VisualErrorSpec(
        code='API_REQUEST_FAILURE',
        description='Backend visual API returned an unexpected error response.',
        retryable=True,
        auto_strategy='Retry bounded transient errors and refetch authoritative visual state.',
        manual_action='Verify backend API health and retry the scene visual replacement.',
    ),
    'REQUEST_TIMEOUT': VisualErrorSpec(
        code='REQUEST_TIMEOUT',
        description='Visual search, download, or polling exceeded the allowed wait window.',
        retryable=True,
        auto_strategy='Retry with exponential backoff and switch to an alternate provider.',
        manual_action='Try a shorter 2-4 word visual search query or retry when network stabilizes.',
    ),
    'INVALID_CUSTOM_QUERY': VisualErrorSpec(
        code='INVALID_CUSTOM_QUERY',
        description='Custom search query is empty, punctuation-only, or contains no searchable terms.',
        retryable=False,
        auto_strategy='Reject invalid input cleanly before issuing provider searches.',
        manual_action='Enter 2-5 descriptive keywords (e.g. "Kedarnath temple sunrise Himalaya").',
    ),
    'EMPTY_SEARCH_RESULTS': VisualErrorSpec(
        code='EMPTY_SEARCH_RESULTS',
        description='Image providers returned zero matching permissive candidates for the query.',
        retryable=True,
        auto_strategy='Distill alternate keyword combinations and fall back across supported providers.',
        manual_action='Simplify your search terms to concrete visual subjects without style adjectives.',
    ),
    'IRRELEVANT_IMAGE': VisualErrorSpec(
        code='IRRELEVANT_IMAGE',
        description='Candidate image failed scene relevance, category compliance, or watermark checks.',
        retryable=True,
        auto_strategy='Skip irrelevant candidate and evaluate remaining or fallback provider results.',
        manual_action='Refine the custom query with specific object, landmark, or historical names.',
    ),
    'SAME_ASSET_REPEATED': VisualErrorSpec(
        code='SAME_ASSET_REPEATED',
        description='Search returned the exact same asset or perceptually identical image as before.',
        retryable=True,
        auto_strategy='Strictly exclude previous asset URLs and perceptual hash, then search alternate queries/providers.',
        manual_action='Provide a distinct visual angle or keyword so a different image can be selected.',
    ),
    'DUPLICATE_ACROSS_SCENES': VisualErrorSpec(
        code='DUPLICATE_ACROSS_SCENES',
        description='Candidate matches an asset already used by another scene in the same video.',
        retryable=True,
        auto_strategy='Reject cross-scene duplicate hash/URL and advance to the next highest-scoring candidate.',
        manual_action='Specify a unique subject for this scene distinct from neighboring scenes.',
    ),
    'DOWNLOAD_FAILED': VisualErrorSpec(
        code='DOWNLOAD_FAILED',
        description='Downloading the selected candidate image from the upstream provider failed.',
        retryable=True,
        auto_strategy='Retry download with backoff or advance to the next valid candidate.',
        manual_action='Retry replacement or choose another search term.',
    ),
    'CORRUPT_IMAGE': VisualErrorSpec(
        code='CORRUPT_IMAGE',
        description='Downloaded bytes failed Pillow integrity decode verification or appeared blank.',
        retryable=True,
        auto_strategy='Remove corrupt cache file immediately and evaluate next candidate.',
        manual_action='Retry with a different query if upstream host continues returning broken files.',
    ),
    'MISSING_ASSET_FILE': VisualErrorSpec(
        code='MISSING_ASSET_FILE',
        description='Expected local preview image file or cached visual asset does not exist on disk.',
        retryable=True,
        auto_strategy='Re-fetch or regenerate the missing asset cleanly from persisted mappings.',
        manual_action='Run Preview Visuals or Replace again to rebuild the missing scene asset.',
    ),
    'UNSUPPORTED_FORMAT': VisualErrorSpec(
        code='UNSUPPORTED_FORMAT',
        description='Candidate MIME type or encoded format is not a supported bitmap (JPEG/PNG/WebP).',
        retryable=True,
        auto_strategy='Filter out unsupported formats (e.g., SVG/TIFF) and test the next candidate.',
        manual_action='Retry or refine query to target photographic/illustration bitmaps.',
    ),
    'LOW_RESOLUTION': VisualErrorSpec(
        code='LOW_RESOLUTION',
        description='Image dimensions fell below minimum quality thresholds (600x480px).',
        retryable=True,
        auto_strategy='Reject low-resolution candidate and promote higher-resolution candidates.',
        manual_action='Use broader subject keywords to locate higher-resolution photography.',
    ),
    'INVALID_LICENSE': VisualErrorSpec(
        code='INVALID_LICENSE',
        description='Asset license metadata is missing, proprietary, or non-permissive (requires PD/CC0/CC BY/CC BY-SA).',
        retryable=True,
        auto_strategy='Reject non-permissive candidate and continue scanning licensed assets.',
        manual_action='Search for encyclopedic, museum, or public-domain landmarks/artifacts.',
    ),
    'DB_PERSISTENCE_FAILURE': VisualErrorSpec(
        code='DB_PERSISTENCE_FAILURE',
        description='Database transaction failed while persisting updated scene-to-asset mapping.',
        retryable=True,
        auto_strategy='Roll back staged image files and previous contact sheet cleanly.',
        manual_action='Check database connectivity and retry the replacement.',
    ),
    'STALE_CONTACT_SHEET': VisualErrorSpec(
        code='STALE_CONTACT_SHEET',
        description='Contact sheet hash or timestamp does not match persisted scene asset versions.',
        retryable=True,
        auto_strategy='Regenerate contact sheet directly from persisted scene breakdown and update hash/version.',
        manual_action='Click Preview Visuals to rebuild and verify the contact sheet.',
    ),
    'FRONTEND_STATE_MISMATCH': VisualErrorSpec(
        code='FRONTEND_STATE_MISMATCH',
        description='Frontend UI detected stale preview state or failed to fetch the newly updated image asset.',
        retryable=True,
        auto_strategy='Refetch authoritative persisted visual state from backend before confirming update.',
        manual_action='Click Refresh / Preview Visuals if your browser cached an earlier frame.',
    ),
    'RENDERING_FAILURE': VisualErrorSpec(
        code='RENDERING_FAILURE',
        description='Compositing the scene frame or contact sheet grid via Pillow failed.',
        retryable=True,
        auto_strategy='Restore pre-operation backup snapshot and report diagnostic failure.',
        manual_action='Verify disk space and media directory permissions, then retry.',
    ),
    'WORKER_FAILURE': VisualErrorSpec(
        code='WORKER_FAILURE',
        description='Background Celery worker failed or terminated unexpectedly during visual task execution.',
        retryable=True,
        auto_strategy='Mark task status explicitly and allow clean retry without orphaned locks.',
        manual_action='Ensure Celery worker is healthy and retry visual preview generation.',
    ),
    'NETWORK_INTERRUPTION': VisualErrorSpec(
        code='NETWORK_INTERRUPTION',
        description='Upstream HTTP connection dropped or DNS/socket error occurred while querying image provider.',
        retryable=True,
        auto_strategy='Retry with exponential backoff up to 3 attempts and fail over to secondary provider.',
        manual_action='Verify outbound internet access and retry the operation.',
    ),
    'PROVIDER_RATE_LIMIT': VisualErrorSpec(
        code='PROVIDER_RATE_LIMIT',
        description='External image provider returned HTTP 429/503 rate-limit throttling.',
        retryable=True,
        auto_strategy='Honor Retry-After header with bounded backoff or switch to alternate provider.',
        manual_action='Wait a few seconds before issuing another visual replacement request.',
    ),
}


_SECRET_PATTERNS = [
    re.compile(r'(?i)(authorization\s*[:=]\s*bearer\s+)[a-z0-9\-._~+/]+=*'),
    re.compile(r'(?i)(bearer\s+)[a-z0-9\-._~+/]{12,}=*'),
    re.compile(r'(?i)((?:api_?key|access_?token|refresh_?token|client_?secret|secret|password|token)\s*[:=]\s*["\']?)[^\s"\',;&]+'),
]


def sanitize_log_text(value: Any, max_len: int = 800) -> str:
    """Redacts any credential/token substrings before writing logs or diagnostic payloads."""
    text = str(value or '')
    for pat in _SECRET_PATTERNS:
        text = pat.sub(r'\1[REDACTED]', text)
    return text[:max_len]


def get_error_spec(code: str) -> VisualErrorSpec:
    return VISUAL_ERROR_REGISTRY.get(code, VISUAL_ERROR_REGISTRY['API_REQUEST_FAILURE'])


def classify_visual_exception(exc: Exception) -> VisualErrorSpec:
    msg = f"{exc.__class__.__name__}: {exc}".lower()
    for code, spec in VISUAL_ERROR_REGISTRY.items():
        if code.lower() in msg:
            return spec
    if any(tok in msg for tok in ('semantic_verification_failed', 'primary_subject_missing', 'subject_mismatch', 'forbidden_element_detected', 'filename_only_unverified', 'category_only_unverified', 'needs_manual_review')):
        return VISUAL_ERROR_REGISTRY['IRRELEVANT_IMAGE']
    if 'empty search' in msg or 'custom search query' in msg:
        return VISUAL_ERROR_REGISTRY['INVALID_CUSTOM_QUERY']
    if '429' in msg or 'rate limit' in msg or 'too many requests' in msg:
        return VISUAL_ERROR_REGISTRY['PROVIDER_RATE_LIMIT']
    if 'timeout' in msg or 'timed out' in msg:
        return VISUAL_ERROR_REGISTRY['REQUEST_TIMEOUT']
    if 'connect' in msg or 'network' in msg or 'dns' in msg or 'reset by peer' in msg:
        return VISUAL_ERROR_REGISTRY['NETWORK_INTERRUPTION']
    if 'contact sheet' in msg or 'stale' in msg:
        return VISUAL_ERROR_REGISTRY['STALE_CONTACT_SHEET']
    if 'database' in msg or 'operationalerror' in msg or 'integrityerror' in msg or 'persist' in msg:
        return VISUAL_ERROR_REGISTRY['DB_PERSISTENCE_FAILURE']
    if 'corrupt' in msg or 'cannot identify image' in msg or 'truncated' in msg:
        return VISUAL_ERROR_REGISTRY['CORRUPT_IMAGE']
    if 'missing' in msg or 'not found' in msg:
        return VISUAL_ERROR_REGISTRY['MISSING_ASSET_FILE']
    if 'license' in msg:
        return VISUAL_ERROR_REGISTRY['INVALID_LICENSE']
    if 'resolution' in msg or 'below 600' in msg or 'below 480' in msg:
        return VISUAL_ERROR_REGISTRY['LOW_RESOLUTION']
    if 'same' in msg or 'identical' in msg or 'duplicate' in msg:
        return VISUAL_ERROR_REGISTRY['SAME_ASSET_REPEATED']
    if 'no suitable' in msg or 'no images' in msg or 'zero' in msg:
        return VISUAL_ERROR_REGISTRY['EMPTY_SEARCH_RESULTS']
    return VISUAL_ERROR_REGISTRY['API_REQUEST_FAILURE']
