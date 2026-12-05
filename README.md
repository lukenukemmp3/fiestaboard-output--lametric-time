# fiestaboard-output--lametric-time

[Deutsch](README.de.md)

An output plugin for [FiestaBoard](https://fiestaboard.app): shows your FiestaBoard pages on a **LaMetric TIME** over your local network.

> Status: 0.3.0 (beta). Per-preset icons follow.

## What it shows

The LaMetric's local API does not draw single pixels. A page is sent as text, which the clock draws in its own font (white) and scrolls when it is too long.

- The board is **1 row × 9 characters** (FiestaBoard's 3×5 font on the 37 × 8 matrix). Longer text is cut off by FiestaBoard.
- Colour tiles become spaces. Pixelart cannot be shown.
- **Notification:** each page pops up on the clock. Each new page dismisses the previous notification of this board; a blank page only dismisses.
- **App:** the page is the content of a **My Data DIY** app on the clock (set to HTTP Push), which runs in the rotation like any other app.

## What FiestaBoard shows as "currently displayed"

The plugin asks the clock every 30 seconds what it shows:

- this board's notification or app: the page FiestaBoard sent;
- another notification: its text;
- the clock app: the current time; any other app: its name (centred, as on the clock).

When the clock shows something else, FiestaBoard marks the board as changed by another app. With **Restore automatically** on, FiestaBoard then sends the page again, which brings a notification back every time. For the "Notification" target, turn **Restore automatically** off.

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
| Target | `Notification` or `App`. |
| Priority | `Info` waits its turn and is hidden during the screensaver. `Warning` interrupts info notifications. `Critical` interrupts everything and is shown during the screensaver. |
| Repeats | Notification only. How often the notification plays. `0` keeps it until the next page or until you dismiss it on the clock. |
| App push URL | App only. The push URL of your My Data DIY app (see below), or just its last part. |
| Show on change | App only. Switch the clock to the app whenever its page changes. |

Priority is for notifications only as well.

## Setting up the app (target "App")

1. In the LaMetric app, add the **My Data DIY** app to your clock.
2. In its settings, choose **HTTP Push**. The app shows a push URL.
3. Copy that URL into **App push URL** and set **Target** to `App`.

The plugin sends the page in LaMetric's frames format with the device API key. **Test connection** then also checks that the app is on the clock.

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
