# fiestaboard-output--lametric-time

[English](README.md)

Ein Ausgabe-Plugin für [FiestaBoard](https://fiestaboard.app): zeigt deine FiestaBoard-Seiten im lokalen Netz auf einer **LaMetric TIME**.

> Stand: 0.3.0 (Beta). Icons pro Preset folgen.

## Was angezeigt wird

Die lokale LaMetric-API kann keine einzelnen Pixel zeichnen. Eine Seite wird als Text gesendet, den die Uhr in ihrer eigenen Schrift (weiß) darstellt und bei Überlänge durchlaufen lässt.

- Das Board hat **1 Zeile × 9 Zeichen** (FiestaBoards 3×5-Schrift auf der 37 × 8-Matrix). Längerer Text wird von FiestaBoard abgeschnitten.
- Farbkacheln werden zu Leerzeichen. Pixelart kann nicht angezeigt werden.
- **Notification:** Jede Seite wird auf der Uhr eingeblendet. Eine neue Seite entfernt die vorherige Benachrichtigung dieses Boards; eine leere Seite entfernt nur.
- **App:** Die Seite ist der Inhalt einer **My Data DIY**-App auf der Uhr (auf HTTP Push gestellt), die wie jede andere App in der Rotation läuft.

## Was FiestaBoard als „Wird gerade angezeigt“ zeigt

Das Plugin fragt die Uhr alle 30 Sekunden, was sie zeigt:

- die Notification oder App dieses Boards: die Seite, die FiestaBoard geschickt hat;
- eine andere Notification: ihren Text;
- die Uhr-App: die aktuelle Uhrzeit; jede andere App: ihren Namen (zentriert wie auf der Uhr).

Zeigt die Uhr etwas anderes, markiert FiestaBoard das Board als „von einer anderen App geändert“. Ist **Automatisch wiederherstellen** an, schickt FiestaBoard die Seite dann erneut, beim Ziel „Notification“ also jedes Mal eine neue Meldung. Für „Notification“ deshalb **Automatisch wiederherstellen** ausschalten.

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
| App push URL | Nur App. Die Push-URL deiner My Data DIY-App (siehe unten) oder nur ihr letzter Teil. |
| Show on change | Nur App. Die Uhr wechselt bei jeder neuen Seite zur App. |

Auch Priority gilt nur für Notifications.

## App einrichten (Ziel „App“)

1. In der LaMetric-App die App **My Data DIY** zur Uhr hinzufügen.
2. In ihren Einstellungen **HTTP Push** wählen. Die App zeigt dann eine Push-URL an.
3. Diese URL bei **App push URL** eintragen und **Target** auf `App` stellen.

Das Plugin schickt die Seite im LaMetric-Frames-Format mit dem Device-API-Key. **Test connection** prüft dann auch, ob die App auf der Uhr ist.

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
