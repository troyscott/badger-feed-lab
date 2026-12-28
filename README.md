# Badger Feed Lab

Send a short message from your computer to a GitHub Badger over Wi-Fi. **Grid Card** is the badge app. **Grid Card Studio** is the local web app that sends the message with each heartbeat from a fictional background job.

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

### How long does it run?

Studio, discovery and the feed stop together after **25 minutes**. Closing the browser tab leaves them running. Press **Ctrl+C** in the terminal to stop early. Run the command again to start a new session with an empty message. The badge reconnects automatically if Grid Card stays open.

For a 10-minute session, run `uv run python bench_feed.py --studio --seconds 600`. The allowed range is 1 to 1,800 seconds. To run only the physical feed, omit `--studio`.

## Try the simulator

[See all six buttons in action](docs/simulator-guide.md) with screenshots, examples and the expected timer behavior.

You can explore the states without a badge. If Studio is open, scroll down to **Browser only**. Otherwise run the standalone simulator and open [the preview](http://127.0.0.1:8767/). It runs until you press **Ctrl+C**.

```sh
uv run python server.py
```

1. Choose **Job overdue**. The job missed a check-in, but fresh reports keep arriving. Watch the update timer reset.
2. Choose **Simulate outage**. After six seconds without a fresh report, the card shows **STALE**. The job could still be running.
3. Choose **Fresh feed** to recover. Try **Repeat last update** to see why receiving the same old report also leads to **STALE**.

The scenario buttons affect only the browser preview. The physical badge waits eight seconds before showing **STALE**. See [physical outage and recovery checks](BADGER-BENCH.md#test-an-outage) to try this on hardware.

## Project guides

- [Physical Badger walkthrough](BADGER-BENCH.md) covers installation, buttons, battery operation and troubleshooting.
- [How it works](docs/how-it-works.md) covers discovery, network ports, message validation and automated tests.

## License

[MIT](LICENSE) © 2026 Troy Scott
