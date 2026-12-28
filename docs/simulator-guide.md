# What do the six simulator buttons do?

Imagine a nightly backup. The **job** copies your files. The **feed** reports how the backup is going. A report that says “the backup stopped” tells you something useful. If the reports stop arriving, you have no way to tell what the backup is doing.

Grid Card uses a fictional job called **DEMO-017** to show that difference. No real backup runs. In **Studio**, all six choices apply to the preview and every badge polling this feed. The preview polls every second and the badge about every 2.3 seconds. Allow each display time to catch up.

[Open Studio](http://127.0.0.1:8770/) and look for **Simulator + Badger**, or [start the standalone simulator](../README.md#try-the-simulator).

## Preview a message in Studio

Type `Hello, Badger!` and choose **Send to badge**. The simulator shows the saved note beside an envelope on its next fresh update. Drafts stay in the text box. **Clear** removes the note on the next fresh update.

![The simulator showing an envelope and Hello, Badger! below the job status](studio-preview.png)

Try **Simulate outage**. When the browser reaches STALE, the note disappears from the preview. **Fresh feed** brings the latest saved note back. The badge hides its note after eight seconds without a fresh report. Messages sent during either failure appear on the next fresh update. The preview cannot confirm delivery to a real badge. The standalone simulator on port 8767 has no message source.

## Read the card

- **Heartbeat** flashes green twice for each fresh report. Hover over GRID CARD to see the count while the feed is fresh. Repeated reports do not count. A red flat line means STALE. A dot sweeps across it every two seconds while the app waits. This motion does not count as a heartbeat. An amber clock beside OVERDUE means the job is late. The green heartbeat continues as long as fresh reports arrive. The simulator polls once per second, independently of the physical badge.
- **Large status** tells you what the last reliable report said, or warns that the report is too old.
- **UPDATED** measures time since the browser accepted a fresh report. It says nothing about how long the job has been running.
- **The line under the buttons** tells you whether the feed is supplying new information.

A new simulator server starts with **Fresh feed**. Refreshing the browser keeps the server’s current choice. **DEMO-017** identifies the same fictional job in every scenario. Each choice stays active until you select another. For the two failure scenarios, wait at least six seconds after the last fresh report.

| Choose | What you're testing | What to look for |
| --- | --- | --- |
| [Fresh feed](#fresh-feed) | Can the card receive fresh reports and recover? | CURRENT and a timer near zero |
| [Simulate outage](#simulate-outage) | What if the feed becomes unavailable? | A retry message, then STALE |
| [Repeat last update](#repeat-last-update) | Can the card spot an old report sent again? | A repeated reply, a rising timer, then STALE |
| [Job overdue](#job-overdue) | Can a working feed report a late job? | OVERDUE with a timer near zero |
| [Job starting](#job-starting) | Can the card show a job that is getting ready? | STARTING with fresh reports |
| [Job stopped](#job-stopped) | Can the card distinguish a confirmed stop from silence? | STOPPED with fresh reports |

## Fresh feed

**Use this as your starting point and reset.** Imagine the backup is on schedule and its monitor sends a new report every second. The card turns green and reads **CURRENT** with “Job is on schedule.” The update timer keeps returning to zero. The line below the buttons says “New updates arriving.”

After either failure scenario, choose this again. The next accepted report clears STALE without a page reload.

![Fresh feed selected with CURRENT and an update age of zero seconds](simulator-current.png)

## Simulate outage

**Find out when the card stops trusting its last reading.** Imagine the backup monitor goes offline. The backup could still be running.

The line below the buttons changes to “Feed unavailable · retrying automatically.” The previous status stays visible briefly while the timer climbs. Six seconds after the last fresh report, the preview turns red and reads **STALE** with “Job status may be outdated.” If the page has never received a valid report, it shows **UNKNOWN** instead.

![Simulate outage selected with STALE and a feed unavailable notice](simulator-offline.png)

## Repeat last update

**See why a reply alone is insufficient.** Imagine a monitor that answers every request with yesterday's backup report. The browser still gets replies, but each contains the same reading.

Choose **Fresh feed** first, then **Repeat last update**. Watch for “No new information · timer keeps counting.” The old reading cannot reset the timer. After six seconds, the card shows **STALE**. In Studio, the badge receives a reply with the old request ID and rejects it. Compare the line below the buttons with the outage example above to identify the cause.

![Repeat last update selected with STALE and a no new information notice](simulator-replay.png)

## Job overdue

**Recognize a late job while the connection is healthy.** Imagine the backup missed its scheduled check-in. The monitor can still tell you that it's late.

The card turns amber and reads **OVERDUE** with “Job missed a check-in.” The timer keeps resetting and “New updates arriving” stays visible. Wait longer than six seconds. It remains OVERDUE because each new report confirms the delay.

![Job overdue selected with OVERDUE and a fresh update](simulator-overdue.png)

## Job starting

**Recognize the difference between starting up and having no information.** Imagine the backup is preparing its file list. The monitor already knows about this stage.

The card reads **STARTING** with “Job is starting up.” The moving bar indicates activity without estimating a completion percentage. Fresh reports keep arriving. Unlike UNKNOWN, this is a confirmed job state. The simulator stays here until you choose another option. Choose **Fresh feed** to act out a successful start.

![Job starting selected with STARTING and new updates arriving](simulator-starting.png)

## Job stopped

**See what a confirmed stop looks like.** Imagine the backup has stopped and the monitor is still running. A red stop sign appears beside **STOPPED** with “Job has stopped.” The update timer stays near zero. This report does not tell you whether the job succeeded or failed.

![Job stopped selected with STOPPED and new updates arriving](simulator-stopped.png)

**Try one last comparison.** From **Job stopped**, choose **Simulate outage**. You will briefly see STOPPED with a rising timer. Once STALE appears, all you know is that the job was stopped the last time you heard from it. Choose **Fresh feed** to finish.

The [physical badge](../BADGER-BENCH.md#read-the-screen) uses an eight-second timeout. The standalone simulator on port 8767 is independent and shows **Browser only**.
