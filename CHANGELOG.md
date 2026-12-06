# Changelog

## 0.5.3

- Icons: a Preset Manager preset's LaMetric icon goes with its page; otherwise the new "Default icon" setting.

## 0.5.2

- Lock to this app works: unlock → switch → lock (kiosk mode locks the app on screen), checked about every 30 s and locked again when needed; switching the option off sets the clock back to automatic rotation.
- Find my apps and the preview use the names from the LaMetric app.

## 0.5.1

- Find my apps works before an app is chosen (the App setting is no longer required by the form; Test connection still asks for it).

## 0.5.0

- The "App" setting picks the My Data DIY app with **Find my apps** (or takes the widget ID); old push-URL settings keep working.
- Test connection shows the device API version and warns when kiosk mode needs a newer one.

## 0.4.0 — beta

- App only: the "Notification" target, priority and repeats are gone; pages always go to the My Data DIY app.
- New "Lock to this app": switch the clock to the app and lock it there (kiosk mode).
- "Show on change" is on by default.
- New "Display time" (frame duration, 1–10 s).

## 0.3.0 — beta

- Read-back: FiestaBoard's "currently displayed" follows the clock (own page, other notifications' text, the clock app's time, other apps' names).

## 0.2.1 — beta

- Target "App" now uses a local **My Data DIY** app (HTTP Push, device API key) instead of a developer-portal indicator app; the access-token setting is gone.

## 0.2.0 — beta

- Target setting: "Notification" (as before) or "App", optional switch to the app on change.
- Test connection checks that the app is installed.

## 0.1.1 — beta

- Display picker shows only "LaMetric TIME" (no manufacturer/model line).

## 0.1.0

- LaMetric TIME as a FiestaBoard display (37 × 8, one row of 9 characters).
- Pages are sent as notifications (priority and repeats configurable); each new page dismisses the previous one.
- Test connection: address, API key, model (TIME yes, SKY no).
