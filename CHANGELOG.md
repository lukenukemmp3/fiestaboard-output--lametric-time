# Changelog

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
