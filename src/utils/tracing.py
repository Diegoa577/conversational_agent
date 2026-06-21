from __future__ import annotations

from typing import TYPE_CHECKING

from opentelemetry import trace
from opentelemetry.sdk.resources import SERVICE_NAME, Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor, ConsoleSpanExporter

if TYPE_CHECKING:
    from src.config.settings import Settings


def configure_tracing(settings: Settings | None = None) -> None:
    """Configure the global OpenTelemetry tracer provider."""
    if settings is None:
        from src.config.settings import Settings as _Settings

        settings = _Settings()

    resource = Resource.create({SERVICE_NAME: settings.otel_service_name})
    provider = TracerProvider(resource=resource)

    exporter_name = settings.otel_traces_exporter.lower()
    endpoint = settings.otel_exporter_otlp_endpoint

    if exporter_name == "otlp" and endpoint:
        if endpoint.startswith(("http://", "https://")):
            from opentelemetry.exporter.otlp.proto.http.trace_exporter import (
                OTLPSpanExporter as HttpOTLPSpanExporter,
            )

            exporter = HttpOTLPSpanExporter(endpoint=endpoint)
        else:
            from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import (
                OTLPSpanExporter as GrpcOTLPSpanExporter,
            )

            exporter = GrpcOTLPSpanExporter(endpoint=endpoint)
        provider.add_span_processor(BatchSpanProcessor(exporter))
    elif exporter_name == "console" or settings.otel_log_to_console:
        provider.add_span_processor(BatchSpanProcessor(ConsoleSpanExporter()))
    # If exporter is 'none' and no OTLP endpoint is set, spans are generated but
    # dropped, keeping the app runnable without a collector.

    trace.set_tracer_provider(provider)


def get_tracer(name: str):
    """Return a tracer for the given module name."""
    return trace.get_tracer(name)
