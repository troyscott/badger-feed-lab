# Grid Card on a physical Badger

[Back to the README](README.md) · [Network and developer notes](docs/how-it-works.md)

## Install Grid Card

If your badge already has the current app, skip to [Start the demo](#start-the-demo).

1. Save your Wi-Fi settings on the badge. Connect it to your computer with a USB data cable. Leave Wi-Fi credentials on the badge.
2. Enter disk mode and wait for the **BADGER** drive to appear. On macOS, you can use the following commands with uv. Check the port in the first command and substitute your device's port in the second.

   ```sh
   uvx mpremote connect list
   uvx mpremote connect /dev/cu.usbmodem101 exec 'import powman; powman.reset_into_msc()'
   ```

   Switching modes disconnects serial. If the command reports a disconnect, check whether **BADGER** mounted before trying again.

3. Create `apps/grid_card/` on **BADGER**. Copy these three files from [badge/grid_card](badge/grid_card/) into it. For an upgrade, back up the existing app first and replace just these files.

   ```text
   BADGER/
   └── apps/
       └── grid_card/
           ├── __init__.py
           ├── transport.py
           └── icon.png
   ```

   The app discovers the address and port over Wi-Fi. It ignores any old `local_config.py`. Leave the badge's other apps and system files alone.
4. Safely eject **BADGER** before disconnecting USB. For a battery check, unplug the cable, power on the badge and open Grid Card.

## Start the demo

Use one feed on a trusted Wi-Fi network. From the project folder on your computer, run the following command.

```sh
uv run python bench_feed.py --studio
```

Open [Studio](http://127.0.0.1:8770/) on that computer. In Grid Card, **UNKNOWN** can appear briefly before **CURRENT**. Send a short greeting and watch for an envelope. Try **Clear** while the badge is online to see the note disappear.

| Button | Action |
| --- | --- |
| UP | Show the session heartbeat count and last successful response time in milliseconds. Press again to return. Polling continues. |
| SELECT | Ask for an immediate check. |
| HOME | Exit Grid Card. |

## Read the screen

**DEMO-017** identifies the fictional job. **HALCYON** is a demo label on every computer. Its number changes about every four seconds and wraps from 99 to 01. **Last update** counts seconds since the badge accepted a reply. It can reset before the number changes.

| Display | Meaning |
| --- | --- |
| UNKNOWN | No valid update has arrived since opening the app. |
| CURRENT | The job is on schedule. |
| STARTING | A moving bar means the job is getting ready. The feed supplies no percentage. |
| OVERDUE | The job missed a check-in. |
| STOPPED | A red stop sign means the job has stopped. A green heartbeat confirms fresh reports. |
| STALE | Eight seconds have passed without a valid reply. The job's current state is uncertain. |

Watch the trace beside the status. Each accepted report produces one green double pulse and adds one heartbeat to the count, even if the job is overdue or stopped. Two replies can carry the same HALCYON number. A white trace indicates a pending check, amber indicates searching or a failed attempt, and a red flat line means STALE. A dot sweeps across it every two seconds while the app waits. This motion does not count as a heartbeat. An amber clock beside OVERDUE means the job is late. The green heartbeat continues as long as fresh reports arrive. The badge hides the message when the reading goes stale.

## Test an outage

Leave the badge running on battery. In Studio, wait for CURRENT on both displays. Choose **Job overdue** and watch for the clock on each display. Choose **Simulate outage**. The preview goes STALE after six seconds without a fresh report and the badge after eight. Choose **Fresh feed** to recover. Once both show CURRENT, try **Repeat last update**. The server answers, but the badge rejects the old request ID. Choose **Fresh feed** again to finish.

### Optional terminal tests

Studio starts with **Fresh feed** and keeps its choice in memory. To use the file controls below, stop Studio and run `uv run python bench_feed.py` without `--studio`. In a second terminal in the same project folder, run each command separately and watch the screen between steps.

| Command | Expected result |
| --- | --- |
| `echo overdue > .bench-state` | OVERDUE with a changing signal |
| `echo offline > .bench-state` | STALE eight seconds after the last valid update |
| `echo current > .bench-state` | CURRENT returns without pressing SELECT |
| `echo delay > .bench-state` | Replies take four seconds. Try SELECT and HOME while the badge waits. |
| `echo current > .bench-state` | Normal responses resume. Reopen the app if you exited. |

The feed reads `.bench-state` beside `bench_feed.py` on each request. The file survives restarts. Leave it set to `current` when finished. A missing file also means `current`.

To test a normal session timeout, start a feed with `uv run python bench_feed.py --studio --seconds 90`. After it ends, wait for STALE. Leave Grid Card open and restart the same command. With Wi-Fi still connected, the updated badge retries the last working feed even if announcements arrive late.

To test rediscovery, press **Ctrl+C** in the feed terminal, wait for STALE, then run `uv run python bench_feed.py --studio --port 8878`. Watch the badge recover on the new feed port. Studio stays at port 8770. A new session starts without a message.

## Troubleshooting

| Symptom | First check |
| --- | --- |
| Studio won't open | Check the terminal for the Studio URL. The session expires after 25 minutes. Restart with `--studio` and reload the page. |
| No message box | Open port 8770 on the host computer. Port 8767 is the standalone simulator. |
| Finding demo feed | Use the same Wi-Fi on both devices. Guest networks may block broadcasts or connections between devices. Check the [port list](docs/how-it-works.md#network-ports). |
| Wrong network selected | Restart with `--bind` followed by your computer's private Wi-Fi IPv4 address. Restart after changing networks. |
| STALE persists | Check the feed terminal and Wi-Fi. Choose **Fresh feed** in Studio. For a feed running without Studio, use `echo current > .bench-state`. |
| Updates arrive but the note is missing | Close the quick guide with UP, check **On the feed**, and make sure only one feed is running. Older badge versions need both updated Python files. |
| Address already in use | Stop the earlier instance in its terminal. Changing `--port` changes only the physical feed port. |
