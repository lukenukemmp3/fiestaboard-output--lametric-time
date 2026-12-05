# fiestaboard-output--lametric-time

[Deutsch](README.de.md)

An output plugin for [FiestaBoard](https://fiestaboard.app): shows your FiestaBoard pages on a **LaMetric TIME** over your local network.

> Status: 0.1.1 (beta). Pages are sent as notifications. The "App" target and per-preset icons follow.

## What it shows

The LaMetric's local API does not draw single pixels. A page is sent as text, which the clock draws in its own font (white) and scrolls when it is too long.

- The board is **1 row × 9 characters** (FiestaBoard's 3×5 font on the 37 × 8 matrix). Longer text is cut off by FiestaBoard.
- Colour tiles become spaces. Pixelart cannot be shown.
- Each new page dismisses the previous notification of this board. A blank page only dismisses.

## Install

In FiestaBoard, open **Displays → Marketplace → Bring your own display** (or **Integrations → Marketplace → Add from Git**) and enter:

```
https://github.com/lukenukemmp3/fiestaboard-output--lametric-time
```

Use the branch `beta` for the latest changes. Then add a display under **Displays → Add a display** and choose **LaMetric TIME**.

## Settings

| Setting | Meaning |
|---|---|
| Clock address | IP address of the clock (LaMetric app → device → Wi-Fi). |
| API key | LaMetric app → Device → Settings → Device API Key. |
| Priority | `Info` waits its turn and is hidden during the screensaver. `Warning` interrupts info notifications. `Critical` interrupts everything and is shown during the screensaver. |
| Repeats | How often the notification plays. `0` keeps it until the next page or until you dismiss it on the clock. |

**Test connection** checks address, API key and that the device is a LaMetric TIME (a LaMetric SKY is refused).

## Technical notes

- Local API `https://<clock>:4343/api/v2`, HTTP Basic `dev:<API key>`; the clock's certificate is self-signed and is not verified.
- Supported models: `LM 37X8` (TIME before 2022) and `sa8` (TIME from 2022).

## Tests

```
./run_tests.sh /path/to/FiestaBoard
```

Runs the tests against a mock clock on loopback, including FiestaBoard's output conformance suite.

## Licence

MIT © lukenukem.mp3
