# fiestaboard-output--lametric-time

[English](README.md)

Ein Ausgabe-Plugin für [FiestaBoard](https://fiestaboard.app): zeigt deine FiestaBoard-Seiten im lokalen Netz auf einer **LaMetric TIME**.

> Stand: 0.2.0 (Beta). Icons pro Preset folgen.

## Was angezeigt wird

Die lokale LaMetric-API kann keine einzelnen Pixel zeichnen. Eine Seite wird als Text gesendet, den die Uhr in ihrer eigenen Schrift (weiß) darstellt und bei Überlänge durchlaufen lässt.

- Das Board hat **1 Zeile × 9 Zeichen** (FiestaBoards 3×5-Schrift auf der 37 × 8-Matrix). Längerer Text wird von FiestaBoard abgeschnitten.
- Farbkacheln werden zu Leerzeichen. Pixelart kann nicht angezeigt werden.
- **Notification:** Jede Seite wird auf der Uhr eingeblendet. Eine neue Seite entfernt die vorherige Benachrichtigung dieses Boards; eine leere Seite entfernt nur.
- **App:** Die Seite ist der Inhalt deiner eigenen Indicator-App, die wie jede andere App in der Rotation der Uhr läuft.

## Installation

In FiestaBoard unter **Displays → Marketplace → Bring your own display** (oder **Integrations → Marketplace → Add from Git**) eintragen:

```
https://github.com/lukenukemmp3/fiestaboard-output--lametric-time
```

Für den neuesten Stand den Branch `beta` angeben. Danach unter **Displays → Add a display** ein Display mit **LaMetric TIME** anlegen.

## Einstellungen

| Einstellung | Bedeutung |
|---|---|
| Clock address | IP-Adresse der Uhr (LaMetric-App → Gerät → WLAN). |
| API key | LaMetric-App → Gerät → Einstellungen → Device API Key. |
| Target | `Notification` oder `App`. |
| Priority | `Info` wartet, bis es dran ist, und erscheint nicht im Bildschirmschoner. `Warning` unterbricht Info-Meldungen. `Critical` unterbricht alles und erscheint auch im Bildschirmschoner. |
| Repeats | Nur Notification. Wie oft die Meldung abgespielt wird. `0` lässt sie stehen, bis die nächste Seite kommt oder du sie an der Uhr wegdrückst. |
| App push URL | Nur App. Die Local-Push-URL deiner Indicator-App (siehe unten). |
| App access token | Nur App. Der Access-Token deiner Indicator-App. |
| Show on change | Nur App. Die Uhr wechselt bei jeder neuen Seite zur App. |

Auch Priority gilt nur für Notifications.

## App einrichten (Ziel „App“)

1. Auf [developer.lametric.com](https://developer.lametric.com) anmelden und eine **Indicator app** anlegen.
2. Einen Text-Frame anlegen (beliebiger Platzhaltertext und Icon) und als Kommunikationsart **Push** wählen.
3. Als **private** App veröffentlichen und dann mit der LaMetric-App auf der Uhr installieren.
4. **Local-Push-URL** und **Access-Token** von der App-Seite auf developer.lametric.com in die Display-Einstellungen kopieren.

**Test connection** prüft dann auch, ob die App auf der Uhr installiert ist.

**Test connection** prüft Adresse, API-Key und ob das Gerät eine LaMetric TIME ist (eine LaMetric SKY wird abgelehnt).

## Technisches

- Lokale API `https://<uhr>:4343/api/v2`, HTTP Basic `dev:<API-Key>`; das Zertifikat der Uhr ist selbst signiert und wird nicht geprüft.
- Unterstützte Modelle: `LM 37X8` (TIME vor 2022) und `sa8` (TIME ab 2022).

## Tests

```
./run_tests.sh /pfad/zu/FiestaBoard
```

Testet gegen eine simulierte Uhr auf Loopback, einschließlich FiestaBoards Output-Conformance-Suite.

## Lizenz

MIT © lukenukem.mp3
