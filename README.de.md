# fiestaboard-output--lametric-time

[English](README.md)

Ein Ausgabe-Plugin für [FiestaBoard](https://fiestaboard.app): zeigt deine FiestaBoard-Seiten im lokalen Netz auf einer **LaMetric TIME**, in einer **My Data DIY**-App auf der Uhr. Was die App zeigt, bestimmen FiestaBoards Zeitplan und Kalender.

> Stand: 0.5.3.

## Was angezeigt wird

Die lokale LaMetric-API kann keine einzelnen Pixel zeichnen. Eine Seite wird als Text gesendet, den die Uhr in ihrer eigenen Schrift darstellt (weiß, zentriert) und bei Überlänge durchlaufen lässt.

- Das Board hat **1 Zeile × 9 Zeichen** (FiestaBoards 3×5-Schrift auf der 37 × 8-Matrix). Längerer Text wird von FiestaBoard abgeschnitten.
- Farbkacheln werden zu Leerzeichen. Pixelart kann nicht angezeigt werden.

## App auf der Uhr einrichten

1. In der LaMetric-App die App **My Data DIY** zur Uhr hinzufügen.
2. In ihren Einstellungen **HTTP Push** wählen. Die App zeigt dann eine Push-URL an.
3. Im Display neben **App** auf **Find my apps** drücken und sie auswählen (oder den letzten Teil der Push-URL eintippen).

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
| App | Deine My Data DIY-App: **Find my apps** listet die Apps auf der Uhr; oder die Widget-ID (letzter Teil der Push-URL) eintippen. |
| Lock to this app | Sperrt die Uhr auf die App (Kiosk-Modus): Sie zeigt immer FiestaBoard, fremde Notifications werden abgelehnt. Das Plugin prüft die Sperre etwa alle 30 Sekunden und sperrt bei Bedarf neu. Ausschalten stellt die Uhr wieder auf automatische Rotation. |
| Show on change | Wenn nicht gesperrt: Die Uhr wechselt bei jeder neuen Seite zur App. Aus: Die App wartet, bis sie in der Rotation dran ist. |
| Default icon | Optionales LaMetric-Icon neben dem Text, z. B. `i2867`, `a1234` (animiert) oder `2867` ([Icon-Galerie](https://developer.lametric.com/icons)). |
| Display time | Sekunden pro Frame (1–10, nur für Text, der nicht durchläuft). Leer: Standard der Uhr. |

**Test connection** prüft Adresse, API-Key, ob das Gerät eine LaMetric TIME ist (eine SKY wird abgelehnt) ob die App auf der Uhr ist, und zeigt die Version der Geräte-API (Kiosk-Modus braucht 2.3.1).

## Icons pro Preset

Mit dem [Preset Manager](https://github.com/lukenukemmp3/fiestaboard-plugin--preset-manager) (ab 0.5.2) kann ein Preset für das Gerät **LaMetric TIME** ein eigenes **LaMetric icon** haben. Zeigt die Uhr dieses Preset, wird sein Icon verwendet, sonst das **Default icon** des Displays (oder keins).

## Was FiestaBoard als „Wird gerade angezeigt“ zeigt

Das Plugin fragt die Uhr alle 30 Sekunden, was sie zeigt:

- die App: die Seite, die FiestaBoard geschickt hat;
- eine Notification: ihren Text;
- die Uhr-App: die aktuelle Uhrzeit; jede andere App: ihren Namen aus der LaMetric-App (zentriert wie auf der Uhr).

Zeigt die Uhr eine andere App, markiert FiestaBoard das Board als „von einer anderen App geändert“. Ist **Automatisch wiederherstellen** an, schickt FiestaBoard die Seite dann erneut – mit **Show on change** oder **Lock to this app** springt die Uhr damit auch zur App zurück.

## Technisches

- Lokale API `https://<uhr>:4343`, HTTP Basic `dev:<API-Key>`; das Zertifikat der Uhr ist selbst signiert und wird nicht geprüft.
- Push: `POST /api/v2/widget/update/com.lametric.diy.devwidget/<widget>` mit LaMetrics Frames-JSON. Wechseln: `PUT /api/v2/device/apps/<package>/widgets/<widget>/activate`. Sperren: `mode: auto` → aktivieren → `PUT /api/v2/device` `{"mode": "kiosk"}` (API 2.3.1); der Kiosk-Modus sperrt die App, die gerade sichtbar ist.
- Unterstützte Modelle: `LM 37X8` (TIME vor 2022) und `sa8` (TIME ab 2022).

## Tests

```
./run_tests.sh /pfad/zu/FiestaBoard
```

Testet gegen eine simulierte Uhr auf Loopback, einschließlich FiestaBoards Output-Conformance-Suite.

## Lizenz

MIT © lukenukem.mp3
