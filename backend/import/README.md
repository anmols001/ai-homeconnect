# Importing real homes

Fill in `real_homes_template.csv` (open it in Excel or Google Sheets, export as CSV), then upload it on the Admin page.
The file is a header only, on purpose: nothing in it can be imported by accident. **Only enter homes that really exist.**

| Column | What to put | Example |
|---|---|---|
| `mode` | `rent` or `buy` | `rent` |
| `city` | One of the cities below, spelled exactly | `Noida` |
| `locality` | One of the localities below for that city, spelled exactly | `Sector 137` |
| `price` | Rupees. Rent per month, or the full price if buying | `24000` |
| `bhk` | 1 to 10 | `2` |
| `area` | Square feet, 100 to 20000 | `1050` |
| `furnishing` | `unfurnished`, `semi` or `full` | `semi` |
| `possession` | `ready` or `under_construction`. Blank means ready. Rent is always ready | `ready` |
| `amenities` | Names from the list below joined with `\|`. Blank for none | `lift\|parking\|power_backup` |
| `bachelors_ok`, `veg_only`, `pets_ok` | `yes` or `no`. Blank means the default (bachelors yes, veg only no, pets yes) | `no` |
| `gate_closes` | 24-hour time `HH:MM`, or blank if no curfew | `23:00` |
| `lat`, `lng` | **Optional.** The home's real position (Google Maps: right-click the spot, click the numbers to copy). Give both or neither | `28.6270`, `77.3649` |
| `schools`, `safety`, `transit`, `green`, `lifestyle` | **Optional.** Your own whole-number rating of the locality, 0 to 10. Each can be left blank on its own | `8` |

Example row (format only, not a real home), leaving the optional columns blank:
`rent,Noida,Sector 137,24000,2,1050,semi,ready,lift|parking|power_backup,yes,no,yes,23:00,,,,,,,`

Bad rows are not imported. The page lists each one with its line number and reason, so fix those and upload again.
Rows that were already imported would be added a second time, so remove them from the file before re-uploading.

## Cities and localities

- **Bengaluru**: Electronic City, HSR Layout, Hebbal, Koramangala, Whitefield
- **Delhi**: Dwarka, Laxmi Nagar, Rohini, Saket, Vasant Kunj
- **Faridabad**: NIT, Neharpar, Sector 21
- **Ghaziabad**: Indirapuram, Raj Nagar Extension, Vaishali
- **Gurugram**: DLF Phase 3, Golf Course Extension, Sector 56, Sohna Road
- **Hyderabad**: Banjara Hills, Gachibowli, Kondapur, Kukatpally, Miyapur
- **Noida**: Noida Extension, Sector 137, Sector 50, Sector 62

## Amenities

`gym`, `pool`, `parking`, `lift`, `security`, `power_backup`, `clubhouse`, `park`, `metro_nearby`

## Real figures, and what happens when you leave them blank

A blank optional cell falls back to the **made-up sample average** for that locality. Only fill a cell when the number is
your own observation or comes from a source you can name in the report. Rate every locality the same way for all homes,
and write the method down (for example: schools = how many good schools within 2 km, scaled to 0-10), so you can explain it in the viva.

## Known limits

- A locality that is not in the list is rejected, because each home still takes its price growth figure from its locality.
  To add one, the seed data has to change first.
- Editing a home later on the site keeps its real position and ratings as long as its city and locality stay the same.
