# ADR 0003 — Server-Sent Events (Not WebSockets)

**Status:** Accepted  
**Date:** 2024

## Context

The browser needs to receive a stream of events as LLM tokens and job state changes arrive. Two protocols considered: WebSockets (bidirectional, full-duplex) and Server-Sent Events (unidirectional, server → browser).

## Decision

Use Server-Sent Events (SSE) over a persistent HTTP connection.

## Consequences

- **Simplicity:** SSE is unidirectional — exactly what is needed. The browser never sends data over the stream; all user actions are separate HTTP requests.
- **No handshake:** SSE works over plain HTTP/1.1. No upgrade negotiation, no `Upgrade: websocket` header.
- **Native browser support:** The browser `EventSource` API handles reconnection automatically.
- **Proxy-friendly:** SSE traffic passes through most HTTP proxies and load balancers without special configuration.
- **Tradeoff:** If bidirectional streaming were ever needed (e.g. streaming user input back to the server), WebSockets would be required. That is not a current requirement.
