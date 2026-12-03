"""Unified server manager for gnomAD Link."""

from __future__ import annotations

import asyncio
import signal
from collections.abc import Callable
from contextlib import asynccontextmanager
from typing import Any, cast

import structlog
import uvicorn
from asgi_correlation_id import CorrelationIdMiddleware
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastmcp import FastMCP
from fastmcp.server.http import HostOriginGuardMiddleware

from gnomad_link import __version__
from gnomad_link.api.client import UnifiedGnomadClient
from gnomad_link.config import ServerConfig, settings
from gnomad_link.exceptions import ConfigurationError, MCPIntegrationError, StartupError
from gnomad_link.logging_config import configure_logging
from gnomad_link.mcp.facade import create_gnomad_mcp
from gnomad_link.services.frequency_service import FrequencyService


class UnifiedServerManager:
    def __init__(self) -> None:
        self.app: FastAPI | None = None
        self.mcp: FastMCP | None = None
        self.shutdown_event = asyncio.Event()
        self.logger: Any = None
        self._current_transport = "unknown"

    # ---------------- service factory helpers ----------------

    def _create_frequency_service(self) -> FrequencyService:
        api_client = UnifiedGnomadClient()
        return FrequencyService(
            client=api_client,
            cache_size=settings.CACHE_SIZE,
            cache_ttl_minutes=settings.CACHE_TTL_MINUTES,
            gene_search_cache_ttl_minutes=settings.GENE_SEARCH_CACHE_TTL_MINUTES,
        )

    # ---------------- FastAPI host (health only) ----------------

    async def _create_fastapi_app(self, config: ServerConfig) -> FastAPI:
        @asynccontextmanager
        async def lifespan(app: FastAPI):
            self.logger.info("Starting gnomAD Link host application...")
            service = self._create_frequency_service()
            app.state.frequency_service = service
            self.logger.info("Service ready")
            try:
                yield
            finally:
                self.logger.info("Shutting down host application...")
                # Close the persistent gql session cleanly to avoid leaked sockets.
                try:
                    await service.close()
                except Exception:  # best-effort teardown
                    self.logger.debug("service close raised during shutdown", exc_info=True)

        app = FastAPI(
            title="gnomAD Link MCP Host",
            description="Thin FastAPI host that exposes /health and mounts the MCP HTTP app at /mcp.",
            version=__version__,
            lifespan=lifespan,
            docs_url=None,
            redoc_url=None,
            openapi_url=None,
        )
        app.add_middleware(CorrelationIdMiddleware)
        cors_origins = settings.cors_origins_list
        app.add_middleware(
            CORSMiddleware,
            allow_origins=cors_origins,
            # Never send credentials with a wildcard origin: the browser rejects
            # `Access-Control-Allow-Credentials: true` paired with `*`, and doing
            # so would also be unsafe. Credentials stay enabled for an explicit
            # allow-list (e.g. localhost dev).
            allow_credentials=cors_origins != ["*"],
            allow_methods=["*"],
            allow_headers=["*"],
        )
        # Added AFTER CORSMiddleware (Starlette middleware wraps LIFO) so the
        # Host/Origin guard is outermost and rejects disallowed origins on
        # preflight OPTIONS before CORSMiddleware can emit ACAO headers.
        app.add_middleware(
            HostOriginGuardMiddleware,
            allowed_hosts=config.allowed_hosts,
            allowed_origins=config.allowed_origins,
            mode="strict",
        )

        @app.get("/health")
        async def health() -> dict[str, str]:
            return {
                "status": "healthy",
                "version": __version__,
                "transport": "streamable-http-stateless",
            }

        return app

    # ---------------- MCP creation ----------------

    def _create_mcp_server(self, service_factory: Callable[[], FrequencyService]) -> FastMCP:
        try:
            mcp = create_gnomad_mcp(service_factory=service_factory)
            self.logger.info("MCP facade created")
            return mcp
        except Exception as e:
            raise MCPIntegrationError(f"Failed to create MCP server: {e}", "mcp") from e

    async def _create_unified_app(self, config: ServerConfig) -> FastAPI:
        """Create the FastAPI host and mount the strictly guarded MCP app."""
        self.app = await self._create_fastapi_app(config)

        def service_factory() -> FrequencyService:
            if self.app is None:
                raise RuntimeError("FastAPI host not initialized")
            return cast(FrequencyService, self.app.state.frequency_service)

        self.mcp = self._create_mcp_server(service_factory)
        mcp_http_app = self.mcp.http_app(
            path=config.mcp_path,
            stateless_http=True,
            json_response=True,
            host_origin_protection=True,
            allowed_hosts=config.allowed_hosts,
            allowed_origins=config.allowed_origins,
        )
        self._compose_lifespan(self.app, mcp_http_app)
        self.app.mount("/", mcp_http_app)
        return self.app

    @staticmethod
    def _compose_lifespan(app: FastAPI, mcp_app: Any) -> None:
        fastapi_lifespan = app.router.lifespan_context
        mcp_lifespan = mcp_app.lifespan

        @asynccontextmanager
        async def combined(parent_app: FastAPI):
            async with fastapi_lifespan(parent_app):
                async with mcp_lifespan(mcp_app):
                    yield

        app.router.lifespan_context = combined

    # ---------------- signal handlers ----------------

    def _setup_signal_handlers(self) -> None:
        def handler(signum, _frame) -> None:
            self.logger.info(f"Received signal {signum}; shutting down...")
            self.shutdown_event.set()

        signal.signal(signal.SIGTERM, handler)
        signal.signal(signal.SIGINT, handler)

    # ---------------- entry points ----------------

    async def start_unified_server(self, config: ServerConfig, *, dev: bool = False) -> None:
        try:
            self._current_transport = "unified"
            log_format = "console" if dev else settings.LOG_FORMAT
            configure_logging(config.log_level, log_format)
            self.logger = structlog.get_logger("gnomad_link")

            self.app = await self._create_unified_app(config)

            self.logger.info(f"MCP HTTP at http://{config.host}:{config.port}{config.mcp_path}")
            self.logger.info(f"Health at http://{config.host}:{config.port}/health")

            self._setup_signal_handlers()

            uvicorn_config = uvicorn.Config(
                app=self.app,
                host=config.host,
                port=config.port,
                log_level=config.log_level.lower(),
                access_log=True,
            )
            await uvicorn.Server(uvicorn_config).serve()
        except Exception as e:
            raise StartupError(f"Failed to start unified server: {e}", "unified") from e

    async def start_server(self, config: ServerConfig, *, dev: bool = False) -> None:
        if config.transport in {"unified", "http"}:
            await self.start_unified_server(config, dev=dev)
        else:
            raise ConfigurationError(f"Unknown transport: {config.transport}")
