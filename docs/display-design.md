# E Ink display specification

The device uses one fixed Classic Departures layout at native **792 × 272
pixels**, landscape orientation, with a pure black-and-white palette. The
mechanical split-flap drums are separate from the E Ink artwork.

The authoritative visual output is the shared `firmware/epaper.py` renderer.
The simulator exposes the same pixels through `/api/epaper.png`; browser SVG
concept mockups are not maintained separately.

## Layout

| Region | Native bounds | Content |
|---|---:|---|
| Header | x=0–791, y=0–43 | Black bar, `NEXT DEPARTURE`, status |
| Destination | x=20–550, y=55–180 | Destination label, destination and optional subtitle |
| Artwork | x=570–772, y=54–181 | Built-in or uploaded 203 × 128 monochrome artwork |
| Trip prompt artwork | x=535–737, y=94–221 | Static invitation artwork centered below the header and beside the invitation text |
| Divider | x=20–772, y=191 | Horizontal rule |
| Date | x=20–276, y=201–258 | `DEPARTURE DATE` and `DD MON YYYY` |
| Time | x=291–459, y=201–258 | `TIME` and configured 12/24-hour value |
| Flight route | x=474–631, y=201–258 | `ROUTE` and airport-code route |
| Flight number | x=646–772, y=201–258 | `FLIGHT` and flight number |
| Custom transport | x=474–772, y=201–258 | Custom heading and value |

When transportation is `none`, the bottom region omits transportation details
and uses the available space for the date/time presentation.

## Typography and fitting

- Barlow Condensed is the primary font for branding, destination and subtitle.
- IBM Plex Mono is used for labels, dates, times, routes and flight data.
- Desktop previews use the bundled TTF files and the device uses generated
  bitmap fonts. The device never parses TTF files.
- The renderer measures text and selects the largest available bitmap size
  that fits the region. It truncates with an ellipsis only at the smallest
  supported size.
- The font assets include the glyphs needed for destinations such as Malmö,
  including accented characters.

## Content behavior

Unplanned/completed states show the invitation to plan a trip and blank drums.
The prompt artwork region alternates every 10 seconds between the static
invitation artwork and a bundled QR code for `http://vacation-countdown.local/`.
Scheduled states show the destination, optional subtitle, artwork, departure
date/time and transportation details. Active states preserve the trip details
and use `BON VOYAGE` unless a valid status override is configured.

Artwork is either a catalog PBM asset or a user upload converted to a bounded
203 × 128 one-bit PBM. Artwork does not depend on transportation mode.

## Recovery display

When valid time is unavailable, the device does not display a potentially
incorrect countdown. While the setup AP is active, the E Ink display shows:

- `CONNECT TO WI-FI`
- SSID `vacation-countdown-setup`
- `OPEN SETTINGS`
- `http://192.168.4.1/settings`
- equally sized QR codes for the open Wi-Fi network and settings URL

The simulator preview is available at `/clock?recovery=1` and uses the same
bitmap renderer.
