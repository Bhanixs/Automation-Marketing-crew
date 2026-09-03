"""
Centralized application configuration.

All settings are loaded from environment variables (or a local .env file) and
validated by Pydantic. Import the singleton ``settings`` object anywhere in the
codebase instead of reading os.environ directly:

    from app.core.config import settings
    print(settings.LLM_MODEL)

Fields that are only needed by later phases (MongoDB URI, LLM keys) are
optional so the application can boot during early development. Each feature is
responsible for asserting that its required key is present before using it
(see ``require_llm_api_key`` and ``require_mongodb_uri``).
"""

from __future__ import annotations

import os
from functools import lru_cache
from typing import Literal, Optional

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# Disable CrewAI's interactive tracing prompt + telemetry by default so a server
# request never blocks waiting for a [y/N] answer. Can be overridden in .env.
os.environ.setdefault("CREWAI_TRACING_ENABLED", "false")
os.environ.setdefault("CREWAI_TELEMETRY_OPT_OUT", "true")
os.environ.setdefault("OTEL_SDK_DISABLED", "true")

# Supported LLM providers. Adding a new provider only requires extending this
# literal and the mapping in app/core/llm.py.
# Note: 'groq' (Groq, fast inference) is different from 'grok' (xAI).
LLMProvider = Literal["gemini", "openai", "anthropic", "groq", "grok"]


class Settings(BaseSettings):
    """Strongly-typed application settings loaded from the environment."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore",
    )

    # --- Application -------------------------------------------------------
    APP_NAME: str = "Cravent AI Marketing OS"
    APP_ENV: Literal["development", "staging", "production"] = "development"
    DEBUG: bool = True
    API_V1_PREFIX: str = "/api/v1"
    LOG_LEVEL: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"
    # Comma-separated list of allowed frontend origins in production,
    # e.g. "https://cravent-dashboard.vercel.app,https://app.cravent.in"
    ALLOWED_ORIGINS: str = ""

    # --- Database ---------------------------------------------------------
    MONGODB_URI: Optional[str] = None
    MONGODB_DB_NAME: str = "cravent"

    # --- LLM provider selection ------------------------------------------
    LLM_PROVIDER: LLMProvider = "gemini"
    LLM_MODEL: str = "gemini-2.0-flash"
    LLM_TEMPERATURE: float = Field(default=0.2, ge=0.0, le=2.0)
    # Cap on output tokens per call. Keeps requests under tight free-tier
    # per-minute token budgets (e.g. Groq free = 12k TPM).
    LLM_MAX_TOKENS: int = Field(default=3000, ge=256, le=32000)
    # Delay between LLM stages in the full pipeline, to spread token usage under
    # tight per-minute budgets. Set to 0 on paid tiers for speed.
    PIPELINE_STAGE_DELAY_SECONDS: float = Field(default=25.0, ge=0.0, le=120.0)

    # --- LLM API keys (only the active provider's key is required) --------
    GEMINI_API_KEY: Optional[str] = None
    OPENAI_API_KEY: Optional[str] = None
    ANTHROPIC_API_KEY: Optional[str] = None
    GROQ_API_KEY: Optional[str] = None
    XAI_API_KEY: Optional[str] = None

    # --- Web search -------------------------------------------------------
    TAVILY_API_KEY: Optional[str] = None

    # --- Email sending (Resend HTTP API) ----------------------------------
    # Switched from SMTP: Railway (and most PaaS hosts) block outbound SMTP
    # ports 25/587 by default, so smtplib sends failed with
    # "[Errno 101] Network is unreachable" in production. Resend sends over
    # HTTPS instead, which isn't affected by that block.
    EMAIL_SENDING_ENABLED: bool = False          # master on/off switch
    RESEND_API_KEY: Optional[str] = None
    RESEND_FROM_EMAIL: str = "onboarding@resend.dev"  # sandbox sender until a real domain is verified in Resend
    EMAIL_FROM_NAME: str = "Cravent"
    # Legacy SMTP settings, unused now but kept so old .env files don't error.
    SMTP_HOST: str = "smtp.gmail.com"
    SMTP_PORT: int = 587
    SMTP_USERNAME: Optional[str] = None
    SMTP_PASSWORD: Optional[str] = None
    EMAIL_FROM: Optional[str] = None

    # --- Cravent business details (used in proposals & emails) -----------
    COMPANY_NAME: str = "Cravent"
    CEO_NAME: str = "Vigneshwar"
    CEO_WHATSAPP: Optional[str] = None
    COMPANY_LOCATION: str = "Puducherry, India"
    COMPANY_WEBSITE: str = "www.cravent.in"
    COMPANY_GST_NUMBER: Optional[str] = None
    DEFAULT_GST_PERCENTAGE: float = Field(default=18.0, ge=0.0, le=100.0)

    # --- Auth (Clerk) -------------------------------------------------------
    # Every /api/v1/* route requires a valid Clerk session JWT. We verify it
    # ourselves against Clerk's public JWKS (no Clerk backend SDK / secret key
    # needed just to authenticate requests).
    #   CLERK_ISSUER   e.g. https://useful-possum-1774.clerk.accounts.dev
    #   CLERK_JWKS_URL e.g. https://useful-possum-1774.clerk.accounts.dev/.well-known/jwks.json
    CLERK_ISSUER: Optional[str] = None
    CLERK_JWKS_URL: Optional[str] = None
    # Comma-separated Clerk user IDs (user_xxx) granted the "admin" role
    # (Phase 3 config panel). Everyone else with a valid token is "operator".
    CLERK_ADMIN_USER_IDS: str = ""

    # --- Twenty CRM sync (Phase 3b) -----------------------------------------
    # Optional: if unset, sync is a no-op (leads still work, just not mirrored
    # into the CRM UI). Never let Twenty being down block our own pipeline.
    TWENTY_API_URL: Optional[str] = None
    TWENTY_API_KEY: Optional[str] = None

    # --- WhatsApp (Meta Cloud API direct, Phase 4 — switched from Gupshup
    # 2026-08-19 once a healthy, ad-spending Business Portfolio was available;
    # no BSP middleman needed) --------------------------------------------
    # Mirrors the EMAIL_SENDING_ENABLED convention: sends must be explicitly
    # turned on, and only APPROVED drafts can go out (see communication_service.py).
    WHATSAPP_SENDING_ENABLED: bool = False
    META_WHATSAPP_ACCESS_TOKEN: Optional[str] = None  # permanent token from a System User
    META_WHATSAPP_PHONE_NUMBER_ID: Optional[str] = None  # from WhatsApp Manager > API Setup
    META_WHATSAPP_BUSINESS_ACCOUNT_ID: Optional[str] = None  # WABA ID (template management)
    META_APP_SECRET: Optional[str] = None  # App dashboard > Settings > Basic; verifies webhook signatures
    META_GRAPH_API_VERSION: str = "v21.0"
    # Value you set as the webhook "Verify Token" in the Meta App dashboard —
    # returned on the GET verification handshake, distinct from the shared
    # secret below which authenticates each subsequent POST.
    WHATSAPP_WEBHOOK_VERIFY_TOKEN: Optional[str] = None

    # --- Postiz (Phase 7.2, scheduling/publishing) ---------------------------
    # Already deployed self-hosted in the ai-crew Railway project (found
    # 2026-09-02, not something this codebase provisioned) — reused rather
    # than deploying Mixpost as a second scheduler. Optional: if unset,
    # publishing is a no-op (drafts still generate/approve, just don't go
    # out) — same "never let the external tool block our own pipeline"
    # convention as Twenty CRM above.
    POSTIZ_API_URL: Optional[str] = None  # full base incl. /public/v1 — verify once, see postiz_client.py
    POSTIZ_API_KEY: Optional[str] = None
    # The connected LinkedIn "integration" id within that Postiz instance —
    # set once, after connecting Cravent's LinkedIn page in Postiz's own UI.
    POSTIZ_LINKEDIN_INTEGRATION_ID: Optional[str] = None

    # --- Validation -------------------------------------------------------
    @field_validator("MONGODB_URI", "GEMINI_API_KEY", "OPENAI_API_KEY",
                     "ANTHROPIC_API_KEY", "GROQ_API_KEY", "XAI_API_KEY",
                     "TAVILY_API_KEY", "CEO_WHATSAPP", "COMPANY_GST_NUMBER",
                     "SMTP_USERNAME", "SMTP_PASSWORD", "EMAIL_FROM", "RESEND_API_KEY",
                     "CLERK_ISSUER", "CLERK_JWKS_URL",
                     "TWENTY_API_URL", "TWENTY_API_KEY",
                     "META_WHATSAPP_ACCESS_TOKEN", "META_WHATSAPP_PHONE_NUMBER_ID",
                     "META_WHATSAPP_BUSINESS_ACCOUNT_ID", "META_APP_SECRET",
                     "WHATSAPP_WEBHOOK_VERIFY_TOKEN",
                     "POSTIZ_API_URL", "POSTIZ_API_KEY", "POSTIZ_LINKEDIN_INTEGRATION_ID",
                     mode="before")
    @classmethod
    def _empty_string_to_none(cls, value: object) -> object:
        """Treat blank env values ("") as unset so Optional defaults apply."""
        if isinstance(value, str) and value.strip() == "":
            return None
        return value

    # --- Convenience properties / guards ---------------------------------
    @property
    def is_production(self) -> bool:
        return self.APP_ENV == "production"

    @property
    def allowed_origins_list(self) -> list[str]:
        return [origin.strip() for origin in self.ALLOWED_ORIGINS.split(",") if origin.strip()]

    @property
    def clerk_admin_user_ids(self) -> set[str]:
        return {uid.strip() for uid in self.CLERK_ADMIN_USER_IDS.split(",") if uid.strip()}

    def require_clerk_config(self) -> None:
        """Ensure Clerk verification is configured before the app serves any request."""
        missing = [
            name for name, value in (
                ("CLERK_ISSUER", self.CLERK_ISSUER),
                ("CLERK_JWKS_URL", self.CLERK_JWKS_URL),
            ) if not value
        ]
        if missing:
            raise RuntimeError(
                f"Auth requires {', '.join(missing)} in .env — copy them from your "
                f"Clerk dashboard (API Keys / Show JWKS URL)."
            )

    @property
    def active_llm_api_key(self) -> Optional[str]:
        """Return the API key for the currently selected LLM provider."""
        return {
            "gemini": self.GEMINI_API_KEY,
            "openai": self.OPENAI_API_KEY,
            "anthropic": self.ANTHROPIC_API_KEY,
            "groq": self.GROQ_API_KEY,
            "grok": self.XAI_API_KEY,
        }[self.LLM_PROVIDER]

    def require_llm_api_key(self) -> str:
        """Return the active LLM key or raise a clear error if missing."""
        key = self.active_llm_api_key
        if not key:
            raise RuntimeError(
                f"No API key configured for LLM_PROVIDER='{self.LLM_PROVIDER}'. "
                f"Set the matching key in your .env file."
            )
        return key

    def require_mongodb_uri(self) -> str:
        """Return the MongoDB URI or raise a clear error if missing."""
        if not self.MONGODB_URI:
            raise RuntimeError(
                "MONGODB_URI is not set. Add your MongoDB Atlas connection "
                "string to the .env file."
            )
        return self.MONGODB_URI

    def require_tavily_key(self) -> str:
        """Return the Tavily API key or raise a clear error if missing."""
        if not self.TAVILY_API_KEY:
            raise RuntimeError(
                "TAVILY_API_KEY is not set. Get a free key at "
                "https://app.tavily.com and add it to the .env file."
            )
        return self.TAVILY_API_KEY

    @property
    def email_from(self) -> Optional[str]:
        """The 'From' address used in outbound emails."""
        return self.RESEND_FROM_EMAIL

    def require_resend(self) -> None:
        """Ensure Resend is configured before attempting to send mail."""
        if not self.RESEND_API_KEY:
            raise RuntimeError(
                "Email sending requires RESEND_API_KEY in .env — get a free "
                "key at https://resend.com/api-keys."
            )

    def require_meta_whatsapp(self) -> None:
        """Ensure the Meta Cloud API is configured before sending WhatsApp."""
        missing = [
            name for name, value in (
                ("META_WHATSAPP_ACCESS_TOKEN", self.META_WHATSAPP_ACCESS_TOKEN),
                ("META_WHATSAPP_PHONE_NUMBER_ID", self.META_WHATSAPP_PHONE_NUMBER_ID),
            ) if not value
        ]
        if missing:
            raise RuntimeError(
                f"WhatsApp sending requires {', '.join(missing)} in .env."
            )


@lru_cache
def get_settings() -> Settings:
    """Return a cached Settings instance (parsed once per process)."""
    return Settings()


# Import-friendly singleton.
settings = get_settings()
