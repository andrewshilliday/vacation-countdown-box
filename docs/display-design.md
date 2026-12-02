# Display design — Classic Departures

Approved concept: one predefined airport-style layout (Option A), not a layout editor. 792 × 272 landscape. E Ink header remains NEXT DEPARTURE. Physical enclosure has separate mechanical characters; the SVGs here depict E Ink only. Monochrome, high contrast; four gray levels only if verified, with strict black/white fallback. Illustrative sample travel data is not a real booking.

## Visual references

### Flight mode
![Classic Departures flight](assets/classic-flight.svg)

### Custom information mode
![Classic Departures custom](assets/classic-custom.svg)

### None mode
![Classic Departures no transportation](assets/classic-none.svg)

### Active vacation
![Classic Departures active vacation](assets/classic-active.svg)

### Unplanned
![Classic Departures unplanned](assets/classic-unplanned.svg)

The approved visual grammar is the same across states. These SVGs recreate the agreed concept, not pixel-perfect production rasters or final artwork; the live renderer and device demo use the current `TIME` label and configurable 12/24-hour format. Browser SVG antialiasing does not represent physical panel levels. Final rendering must quantize to verified display palette.

## Layout coordinates (proposal based on approved mockup)

| Region | Coordinates (native pixels) | Content |
|---|---|---|
| Header | x=0–791, y=0–43 | Black bar, white airplane motif, NEXT DEPARTURE on left, status on right |
| Destination | x=20–550, y=55–180 | Small uppercase label, large bold condensed destination, optional uppercase subtitle |
| Artwork | x≈570–772, y=54–181 | Monochrome destination icon/landmark; independent of transportation |
| Divider | x=20–772, y=191 | Horizontal rule |
| Date | x=20–276, y=201–258 | Small label, DD MON YYYY |
| Time | x=291–459, y=201–258 | TIME, 12- or 24-hour according to settings |
| Route | x=474–631, y=201–258 | Flight mode only; codes e.g. PHL–FCO |
| Flight | x=646–772, y=201–258 | Flight mode only; e.g. AA 718 |
| Custom | x=474–772, y=201–258 | User-defined label and value, merges route/flight |
| None | entire bottom row split between date/time | Reallocate width, no transportation label |

Keep a clear text/artwork boundary. Use actual glyph metrics to fit text, selecting the largest available size and applying an ellipsis only when the smallest supported size still cannot fit. Optional subtitle, icon and transportation fields should collapse gracefully. Prototype no-trip placeholders and recovery wording may be simple fixed copy. For active vacation preserve destination/route/date/artwork; change status to BON VOYAGE by default. Trip duration is required for lifecycle, not necessarily a visible field.

## Palette and typography

Use pure black and white for the prototype. Barlow Condensed is the primary Classic Departures font; IBM Plex Mono is used for flight information and other structured travel data. The desktop preview embeds the regular and bold TTF files from `assets/fonts/` with their OFL license files. The MicroPython renderer uses converted bitmap fonts; it will not load TTF files directly. Bundle the required redistributable font files and glyphs, including dash and placeholder characters, and record their licenses. Preview must match final pixels, not just resemble the SVG. User-uploaded art is converted to a bounded 203 × 128 black-and-white PBM bitmap; grayscale remains deferred. Built-in monochrome icons (generic travel, tropical, mountains, city, road trip, cruise etc.) remain a small prototype asset pack; exact contents may grow later. Physical special-character sticker designs are not tied to this icon library.

## Status copy (provisional)

- Unplanned: AWAITING DEPARTURE; WHERE TO NEXT? / TIME TO PLAN AN ADVENTURE.
- Scheduled: ON SCHEDULE; DEPARTURE SOON within seven days; PREPARE FOR BOARDING in final day (exact thresholds/copy TBD).
- Active: BON VOYAGE.
- Optional custom status override. Resolve whether overrides persist through unplanned state; recommend unplanned message takes precedence.

No actual flight status service. Preserve fixed style; no arbitrary layouts, custom fonts or drag-and-drop tools.
