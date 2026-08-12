# ─────────────────────────────────────────────────────────────────
# MRIP - Neo4j Graph Driver & Session Management
# Optional secondary database. Every function degrades gracefully:
# when Neo4j is disabled, unconfigured or unreachable, callers get
# None / falsy results instead of exceptions.
# ─────────────────────────────────────────────────────────────────

import logging
import os
import time
from contextlib import contextmanager
from typing import Optional, Tuple
from urllib.parse import urlparse

from app.config import get_settings

try:
    import certifi
    CERTIFI_AVAILABLE = True
except ImportError:  # certifi not installed — stay degraded, never crash
    certifi = None           # type: ignore[assignment]
    CERTIFI_AVAILABLE = False

try:
    from neo4j import Driver, GraphDatabase
    from neo4j.exceptions import AuthError, ConfigurationError, ServiceUnavailable
    NEO4J_DRIVER_AVAILABLE = True
except ImportError:  # neo4j package not installed — stay degraded, never crash
    Driver = None            # type: ignore[assignment]
    GraphDatabase = None     # type: ignore[assignment]
    AuthError = ConfigurationError = ServiceUnavailable = Exception  # type: ignore[misc]
    NEO4J_DRIVER_AVAILABLE = False

logger = logging.getLogger(__name__)

settings = get_settings()

# Module-level singleton — created lazily on first get_driver() call
_driver: Optional["Driver"] = None
_driver_init_failed = False

RETRY_BACKOFF_SECONDS = 1.0

# Set once per process, so the CA-bundle log line is not repeated per call
_ca_bundle_checked = False


def _ensure_ca_bundle() -> None:
    """
    Point OpenSSL at the certifi CA bundle before the driver connects.

    WHY THIS EXISTS: Neo4j Aura's certificate chain is issued by an SSL.com
    intermediate. On Windows, ssl.create_default_context() loads only the
    handful of roots the OS has cached, which does not include the SSL.com
    root, so the neo4j+s:// handshake fails with
    "CERTIFICATE_VERIFY_FAILED: self-signed certificate in certificate chain"
    even though the certificate is perfectly genuine. The certifi bundle does
    contain that root. Setting SSL_CERT_FILE is the OpenSSL-standard way to
    supply it and is the only route available here, because the neo4j+s://
    scheme forbids passing ssl_context=/encrypted=/trust= to the driver.

    Do not delete this: without it, Aura connections fail on any machine whose
    OS trust store lacks the SSL.com root. Verification stays fully ENABLED.
    """
    global _ca_bundle_checked

    if _ca_bundle_checked:
        return
    _ca_bundle_checked = True

    if not CERTIFI_AVAILABLE:
        logger.warning(
            "certifi is not installed — falling back to the OS trust store for "
            "Neo4j TLS verification (pip install certifi). Connections may fail "
            "if the OS store lacks the CA that signed the Aura certificate."
        )
        return

    try:
        bundle = certifi.where()
        # setdefault: an operator-provided SSL_CERT_FILE always wins.
        os.environ.setdefault("SSL_CERT_FILE", bundle)
        logger.info("Neo4j TLS verification using CA bundle: %s", os.environ["SSL_CERT_FILE"])
    except Exception as exc:  # never break startup over trust-store setup
        logger.warning("Could not configure the certifi CA bundle: %s", exc)


def _safe_target() -> str:
    """Return 'host / user' for logging. Never includes the password."""
    try:
        host = urlparse(settings.NEO4J_URI).hostname or "unknown-host"
    except Exception:
        host = "unknown-host"
    return f"{host} (user={settings.NEO4J_USER})"


def is_enabled() -> bool:
    """True only when Neo4j is switched on, installed and credentialed."""
    if not settings.NEO4J_ENABLED:
        return False
    if not NEO4J_DRIVER_AVAILABLE:
        return False
    if not settings.NEO4J_PASSWORD:
        return False
    return True


def get_driver() -> Optional["Driver"]:
    """
    Return the shared Neo4j driver, creating it on first use.

    Returns None when Neo4j is disabled, has no password configured, the
    driver package is missing, or driver construction failed. Callers must
    treat None as 'Neo4j unavailable' and fall back to existing analysis.
    """
    global _driver, _driver_init_failed

    if not is_enabled():
        return None

    if _driver is not None:
        return _driver

    if _driver_init_failed:
        return None

    # Must run before the driver opens its first TLS connection.
    _ensure_ca_bundle()

    try:
        # NOTE: no encrypted=/trust= arguments — the neo4j+s:// scheme
        # already implies TLS and combining both raises ValueError in v5.
        _driver = GraphDatabase.driver(
            settings.NEO4J_URI,
            auth=(settings.NEO4J_USER, settings.NEO4J_PASSWORD),
            max_connection_pool_size=settings.NEO4J_MAX_POOL_SIZE,
            connection_timeout=settings.NEO4J_CONNECTION_TIMEOUT,
        )
        logger.info("Neo4j driver initialised for %s", _safe_target())
        return _driver
    except Exception as exc:
        _driver_init_failed = True
        logger.error("Neo4j driver initialisation failed for %s: %s", _safe_target(), exc)
        return None


def verify_connectivity() -> Tuple[bool, str]:
    """
    Check that the configured Neo4j instance is reachable.

    Returns (success, message). Never raises. Transient ServiceUnavailable
    errors are retried up to NEO4J_CONNECTION_RETRIES times; auth and
    configuration errors are permanent and returned immediately.
    """
    if not settings.NEO4J_ENABLED:
        return False, "Neo4j is disabled (NEO4J_ENABLED=false)"

    if not NEO4J_DRIVER_AVAILABLE:
        return False, "Neo4j driver package is not installed (pip install neo4j==5.28.1)"

    if not settings.NEO4J_PASSWORD:
        return False, "Neo4j password is not configured (set NEO4J_PASSWORD in .env)"

    driver = get_driver()
    if driver is None:
        return False, f"Neo4j driver could not be created for {_safe_target()}"

    attempts = max(1, settings.NEO4J_CONNECTION_RETRIES)
    last_message = "Neo4j connectivity check did not run"

    for attempt in range(1, attempts + 1):
        try:
            driver.verify_connectivity()
            message = f"Neo4j connected: {_safe_target()}, database={settings.NEO4J_DATABASE}"
            logger.info(message)
            return True, message

        except ServiceUnavailable as exc:
            last_message = (
                f"Neo4j unreachable at {_safe_target()} "
                f"(attempt {attempt}/{attempts}): {exc}. "
                "Check the URI, network access and that the Aura instance is running."
            )
            logger.warning(last_message)
            if attempt < attempts:
                time.sleep(RETRY_BACKOFF_SECONDS * attempt)
            continue

        except AuthError as exc:
            last_message = (
                f"Neo4j authentication failed for {_safe_target()}: {exc}. "
                "Verify NEO4J_USER and NEO4J_PASSWORD."
            )
            logger.error(last_message)
            return False, last_message

        except ConfigurationError as exc:
            last_message = (
                f"Neo4j configuration is invalid for {_safe_target()}: {exc}. "
                "Verify the NEO4J_URI scheme (neo4j+s:// for Aura) and driver options."
            )
            logger.error(last_message)
            return False, last_message

        except Exception as exc:
            last_message = f"Neo4j connectivity check failed for {_safe_target()}: {exc}"
            logger.error(last_message)
            return False, last_message

    return False, last_message


@contextmanager
def get_graph_session():
    """
    Context manager yielding a Neo4j session bound to NEO4J_DATABASE.

    Yields None when Neo4j is unavailable, so callers can simply do:

        with get_graph_session() as session:
            if session is None:
                return fallback_result()
    """
    session = None
    driver = get_driver()

    if driver is not None:
        try:
            if settings.NEO4J_DATABASE:
                session = driver.session(database=settings.NEO4J_DATABASE)
            else:
                session = driver.session()
        except Exception as exc:
            logger.error("Could not open Neo4j session on %s: %s", _safe_target(), exc)
            session = None

    try:
        yield session
    finally:
        if session is not None:
            try:
                session.close()
            except Exception as exc:
                logger.warning("Error closing Neo4j session: %s", exc)


def close_driver() -> None:
    """Close the shared driver on application shutdown. Never raises."""
    global _driver, _driver_init_failed

    if _driver is None:
        return

    try:
        _driver.close()
        logger.info("Neo4j driver closed for %s", _safe_target())
    except Exception as exc:
        logger.warning("Error closing Neo4j driver: %s", exc)
    finally:
        _driver = None
        _driver_init_failed = False
