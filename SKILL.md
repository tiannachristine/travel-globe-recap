---
name: travel-globe-recap
description: Turn flight logs, Passport screenshots, or ordered airport routes into a vertical travel recap with an animated satellite globe, route trails, a moving airplane, and country or territory flags. Use for year-in-travel reels and map-based trip animations.
---

# Travel Globe Recap

1. Read the supplied flight log or screenshots. Record the airport codes in order. Exclude visibly canceled flights and collapse overlapping screenshot rows only when they refer to the same entry. Preserve intentional repeats unless the user asks to remove them. Use the source order for legs on the same day. Flag ambiguous entries and gaps. Avoid inserting flights to connect gaps.
2. Apply the requested omissions. Create a private working CSV with the header `origin,destination` and one row per flight leg. Use three-letter IATA codes. The renderer uses the order of those rows and displays country or territory labels and flags. It omits city names and travel dates.
3. Use a 2:1 equirectangular Earth image, an airport CSV with `iata_code,latitude_deg,longitude_deg,iso_country`, and a country CSV with `code,name`. Prefer authorized user assets or the public sources below. Keep the inputs local to the working environment.
4. Install Pillow, NumPy, FFmpeg with libx264, and Noto Color Emoji. Run from the skill directory. The supplied fixture uses fictional trip data.

```sh
python scripts/render.py --routes assets/demo-routes.csv \
  --airports assets/demo-airports.csv --countries assets/demo-countries.csv \
  --earth /path/to/earth.jpg --output /path/to/recap.mp4
```

Use `--speed 1.25` for a faster recap, `--width 540` for a quick review, and `--title` for the opening and closing text. Use `--font` and `--emoji-font` when the fonts are outside the renderer’s default paths. The export is silent so the user can choose audio where they publish.

5. Confirm the processed leg count, playback, vertical dimensions, flag legibility, route persistence, and privacy settings. Explain that drawn connections represent great-circle routes between airports. Share the resulting MP4 only with the intended audience.

## Data and imagery

- Use NASA’s [Blue Marble Next Generation](https://science.nasa.gov/earth/earth-observatory/blue-marble-next-generation/base-topography/) for the globe texture.
- Use the matching airport and country files from [OurAirports](https://ourairports.com/data/) for geographic data. Keep Hong Kong and other territories identified separately where the source data and the user's preferences call for it.
- Use synthetic routes for public demos. Keep raw flight logs, screenshot exports, travel dates, private filenames, and personal renders outside any public package unless explicitly authorized.
