# fiestaboard-output--lametric-time

[Deutsch](README.de.md)

An output plugin for [FiestaBoard](https://fiestaboard.app): shows your FiestaBoard pages on a **LaMetric TIME** over your local network, in a **My Data DIY** app on the clock. FiestaBoard's schedule and calendar decide what the app shows.

> Status: 0.5.3.

## What it shows

The LaMetric's local API does not draw single pixels. A page is sent as text, which the clock draws in its own font (white, centred) and scrolls when it is too long.

- The board is **1 row × 9 characters** (FiestaBoard's 3×5 font on the 37 × 8 matrix). Longer text is cut off by FiestaBoard.
- Colour tiles become spaces. Pixelart cannot be shown.

## Set up the app on the clock

1. In the LaMetric app, add the **My Data DIY** app to your clock.
2. In its settings, choose **HTTP Push**. The app shows a push URL.
3. In the display, press **Find my apps** next to **App** and pick it (or type the last part of the push URL).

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
| App | Your My Data DIY app: **Find my apps** lists the ones on the clock; or type its widget ID (the last part of its push URL). |
| Lock to this app | Locks the clock to the app (kiosk mode): it always shows FiestaBoard, and other notifications are refused. The plugin checks the lock about every 30 seconds and locks again if needed. Switching it off sets the clock back to automatic rotation. |
| Show on change | When not locked: switch to the app whenever its page changes. Off, the app waits for its turn in the rotation. |
| Default icon | Optional LaMetric icon next to the text, e.g. `i2867`, `a1234` (animated) or `2867` ([icon gallery](https://developer.lametric.com/icons)). |
| Display time | Seconds each frame stays on screen (1–10, only for text that does not scroll). Empty: the clock's default. |

**Test connection** checks address, API key, that the device is a LaMetric TIME (a SKY is refused) that the app is on the clock, and shows the device API version (kiosk mode needs 2.3.1).

## Icons per preset

With [Preset Manager](https://github.com/lukenukemmp3/fiestaboard-plugin--preset-manager) (0.5.2 or newer), a preset for the device **LaMetric TIME** can have its own **LaMetric icon**. When the clock shows that preset, its icon is used; otherwise the display's **Default icon** (or none).

## What FiestaBoard shows as "currently displayed"

The plugin asks the clock every 30 seconds what it shows:

- the app: the page FiestaBoard sent;
- a notification: its text;
- the clock app: the current time; any other app: the name it has in the LaMetric app (centred, as on the clock).

When the clock shows another app, FiestaBoard marks the board as changed by another app. With **Restore automatically** on, it then sends the page again, which also brings the clock back to the app when **Show on change** or **Lock to this app** is on.

## Technical notes

- Local API `https://<clock>:4343`, HTTP Basic `dev:<API key>`; the clock's certificate is self-signed and is not verified.
- Push: `POST /api/v2/widget/update/com.lametric.diy.devwidget/<widget>` with LaMetric's frames JSON. Switch: `PUT /api/v2/device/apps/<package>/widgets/<widget>/activate`. Lock: `mode: auto` → activate → `PUT /api/v2/device` `{"mode": "kiosk"}` (API 2.3.1); kiosk mode locks whatever app is on screen.
- Supported models: `LM 37X8` (TIME before 2022) and `sa8` (TIME from 2022).

## Tests

```
./run_tests.sh /path/to/FiestaBoard
```

Runs the tests against a mock clock on loopback, including FiestaBoard's output conformance suite.

## Licence

MIT © lukenukem.mp3
