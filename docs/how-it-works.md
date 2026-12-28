# How Badger Feed Lab works

[README](../README.md) · [Hardware walkthrough](../BADGER-BENCH.md) · [Simulator guide](simulator-guide.md)

## Follow one message

1. In Studio, **Send to badge** posts a short note to the local web server. The server checks the request origin and accepts up to 24 printable ASCII characters. It trims leading and trailing spaces and holds one message in memory. **Clear** sets it to an empty string.
2. The computer announces the feed every two seconds. The announcement contains the protocol, mode and TCP port. It carries no message text.
3. Grid Card listens for `GRID-CARD/1 PAPER <port>` and uses the packet's private IPv4 source address. It requests `/grid-card.json?nonce=<request-id>` about every 2.3 seconds. Each request includes a new random identifier.
4. The feed returns the fictional job state, signal, message and echoed request ID. The badge checks the HTTP response, size, protocol version, demo mode, request ID and field values. A valid reply resets the age timer. Older feeds can omit the message.
5. After a failed request the badge listens for announcements while retrying the last address that returned a valid report. If a burst of announcements arrives, it tries the last one in the batch. Losing Wi-Fi clears the remembered address. Initial startup and moving the feed to a new address still require discovery. It displays UNKNOWN before the first valid reply and STALE after eight seconds without a fresh one. A valid update restores the display automatically.

The badge polls for each heartbeat. The server has no delivery acknowledgement. The echoed ID helps reject old replies but provides no sender authentication. Use one feed on a trusted LAN, keep messages non-sensitive and avoid port forwarding.

## Network ports

| Port | Scope | Purpose |
| --- | --- | --- |
| TCP 8767 | Computer only | Standalone simulator started by `server.py` |
| TCP 8768 | Private LAN | Read-only badge feed. Override with `bench_feed.py --port`. |
| UDP 8769 | Local broadcast | Feed announcements received by the badge |
| TCP 8770 | Computer only | Studio message editor and shared scenario controls |

The browser servers bind to `127.0.0.1`. With `--studio`, the browser preview and physical feed share one in-memory scenario. Studio checks the local origin for both message and scenario changes. The LAN endpoint remains read-only. Each Studio session starts with **Fresh feed** and ignores `.bench-state`. Running the feed without Studio retains file controls. The standalone simulator has its own scenario.

**Simulate outage** returns HTTP 503. **Repeat last update** reuses the previous browser revision and the last badge sample with its original request ID. Grid Card rejects the old ID. Until a badge sample exists, replay returns HTTP 503 to the badge. Neither failure advances the heartbeat count. A preview with a previous reading goes STALE after six seconds and the badge after eight. **Fresh feed** resumes normal replies, including any queued message.

## Commands

Run these from the project root. Choose one physical feed command at a time.

| Command | Purpose |
| --- | --- |
| `uv run python bench_feed.py --studio` | Start the badge feed, discovery and local editor for 25 minutes |
| `uv run python bench_feed.py` | Start the badge feed and discovery only |
| `uv run python bench_feed.py --studio --seconds 300` | Run a five-minute Studio session |
| `uv run python server.py` | Run the standalone simulator until interrupted |
| `uv run python bench_feed.py --studio --verbose` | Show each discovery announcement and heartbeat |
| `uv run python bench_feed.py --studio --quiet` | Show only warnings and errors |
| `uv run python bench_feed.py --help` | List the available feed flags |

With a suitable Python already installed, `uv run --offline python bench_feed.py --studio` lets uv use local resources. The Python process still communicates over Wi-Fi. You can also use `python3` in place of `uv run python`.

## Reading the terminal

The [activity log](../README.md#is-the-badge-checking-in) goes to standard error. A separate writer keeps blocked terminal output from pausing discovery, HTTP requests or session expiry. The queue holds up to 64 lines. If it fills, new log lines are discarded until space is available. After the first well-formed feed request, eight seconds without another triggers a single inactivity warning. A simulated outage can still receive requests and return HTTP 503. In this case the terminal reports the error while the badge independently ages its last successful reading. A successful write indicates that the server sent a response. Only the badge can confirm that it accepted and displayed the sample.

## Verification

Use Python 3.11 or newer and a recent Node.js with the built-in test runner. The integration tests open temporary loopback sockets. They need no badge or active Studio session.

```sh
uv run python -m unittest -v
node --test test_card.js
```

The tests cover the browser states, HTTP parsing, old responses, discovery, changed addresses, message validation, clearing and recovery. The badge loop test substitutes a clock, display and network client. Use the [battery and outage checks](../BADGER-BENCH.md#test-an-outage) to verify the physical screen and Wi-Fi.

Keep device credentials, `local_config.py`, `.bench-state`, virtual environments and Python caches out of distributions. The [MIT license](../LICENSE) covers the project code and documentation.
