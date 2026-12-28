# Badger Feed Lab

[![Latest release](https://img.shields.io/github/v/release/troyscott/badger-feed-lab)](https://github.com/troyscott/badger-feed-lab/releases/latest)
[![Tests](https://github.com/troyscott/badger-feed-lab/actions/workflows/tests.yml/badge.svg?branch=main)](https://github.com/troyscott/badger-feed-lab/actions/workflows/tests.yml)
[![Python 3.11 or newer](https://img.shields.io/badge/python-3.11%2B-3776AB)](pyproject.toml)
[![MIT license](https://img.shields.io/github/license/troyscott/badger-feed-lab)](LICENSE)

**Is the job late, or did the updates stop?** Badger Feed Lab is a hands-on demo of heartbeat monitoring. Try all six scenarios in a browser or watch them play out on a physical badge.

Send a short message from your computer to a GitHub Badger over Wi-Fi. **Grid Card** is the badge app. **Grid Card Studio** sends the message with each fresh heartbeat from a fictional background job. Its six buttons control the preview and every Badger on that feed.

[Set up a Badger](BADGER-BENCH.md) · [Try the simulator](#try-the-simulator) · [How it works](docs/how-it-works.md) · [MIT license](LICENSE)

## Send your first message

You'll need Python 3.11 or newer, a browser and a Badger with [Grid Card installed](BADGER-BENCH.md#install-grid-card). Connect both devices to the same trusted Wi-Fi network. Run commands from the project folder.

1. Start Studio, the demo feed and automatic discovery together. Leave the terminal open.

   ```sh
   uv run python bench_feed.py --studio
   ```

   If you don't use uv, run `python3 bench_feed.py --studio`. The Python services use only the standard library.

2. Open [Grid Card Studio](http://127.0.0.1:8770/) on the computer running the command. Launch **Grid Card** on the badge. It finds the feed automatically. Look for **CURRENT** and a changing **HALCYON** number.
3. Type `Hello, Badger!` and choose **Send to badge**. Look for an envelope and your note in the [Studio simulator](docs/simulator-guide.md#preview-a-message-in-studio) and on the badge. Each displays the note on its next fresh update. Choose **Clear** to remove it on the next update.

![Grid Card Studio showing Hello, Badger! on the feed, with Send to badge and Clear controls](docs/grid-card-studio.png)

**Use demo text only.** The message can contain up to 24 printable ASCII characters. Anyone who can reach the feed can read it. The same note goes to every connected badge until you replace it, clear it or stop the feed. **On the feed** confirms the computer accepted the note. Check the badge for delivery.

### Is the badge checking in?

Watch the terminal where you started Studio. A typical session looks like this.

```text
20:15:00 WAIT  Waiting for a feed request. Open Grid Card on your Badger.
20:15:04 OK    First feed request from 192.168.1.42
20:15:04 OK    First heartbeat served (current)
20:16:12 INFO  Message updated (14 characters)
20:16:14 OK    Heartbeat served with updated message
20:18:30 WARN  No feed requests for 8 seconds. Check Grid Card and Wi-Fi.
20:18:36 OK    Feed requests resumed from 192.168.1.42
```

**WAIT** means the server is ready. If it stays there, check that Grid Card is open on the same Wi-Fi network. **OK** confirms activity on the feed. Check the badge itself to confirm what appeared on screen. The log counts all clients together, including manual requests to the feed. Opening the Studio page alone does not count.

Normal output stays quiet between changes. For a continuous view of heartbeats and discovery announcements, add `--verbose`. For warnings and errors only, use `--quiet`.

```sh
uv run python bench_feed.py --studio --verbose
```

The log shows local IP addresses and message lengths. It omits message text and request IDs. Set `NO_COLOR=1` to disable terminal colours. Sessions longer than a minute warn once with 60 seconds remaining.

### How long does it run?

Studio, discovery and the feed stop together after **25 minutes**. Closing the browser tab leaves them running. Press **Ctrl+C** in the terminal to stop early. Run the command again to start a new session with an empty message. The badge reconnects automatically if Grid Card stays open.

For a 10-minute session, run `uv run python bench_feed.py --studio --seconds 600`. The allowed range is 1 to 1,800 seconds. To run only the physical feed, omit `--studio`.

## Try the simulator

Try **Job overdue**, then **Simulate outage**. The amber clock means the job is late. Each green double flash counts as one fresh report, even when the job is late or stopped. After six seconds without a fresh report, the simulator shows **STALE**. The moving dot on the red flat line means the app is still waiting. Choose **Fresh feed** to recover.

[See all six buttons in action](docs/simulator-guide.md) with screenshots, examples and the expected timer behavior.

In **Studio** on port 8770, look for **Simulator + Badger**. Changes reach Grid Card on its next poll, usually within 2.3 seconds. Upgrading from v1.2.0? Restart Studio and reload the page. You can keep the installed Grid Card app.

For **Browser only**, run the independent simulator and open [the preview](http://127.0.0.1:8767/). It runs until you press **Ctrl+C**.

```sh
uv run python server.py
```

1. Choose **Job overdue**. The job missed a check-in, but fresh reports keep arriving. Watch the update timer reset.
2. Choose **Simulate outage**. After six seconds without a fresh report, the card shows **STALE**. The job could still be running.
3. Choose **Fresh feed** to recover. Try **Repeat last update** to see why receiving the same old report also leads to **STALE**.

Only the standalone simulator on port 8767 leaves the badge feed unchanged. The physical badge waits eight seconds before showing **STALE**. See [physical outage and recovery checks](BADGER-BENCH.md#test-an-outage) to try this on hardware.

## Project guides

- [Physical Badger walkthrough](BADGER-BENCH.md) covers installation, buttons, battery operation and troubleshooting.
- [How it works](docs/how-it-works.md) covers discovery, network ports, message validation and automated tests.

## License

[MIT](LICENSE) © 2026 Troy Scott
