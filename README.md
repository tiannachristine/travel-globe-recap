# Travel Globe Recap

An agent skill for turning flight logs into vertical videos with a satellite globe, an animated airplane, and country flags. By Tianna Christine.

The project began with a creative brief for a year-end travel Reel. The reusable workflow has two parts. A multimodal AI assistant reads the screenshots and helps organize the itinerary. A Python renderer turns the selected airport pairs into a video with repeatable camera movement, route trails, and a consistent visual style. You decide what travel information to share.

[Watch the demo](examples/demo.mp4). The example itinerary is fictional.

## Use with an agent

Make the folder available as a skill to an agent that supports `SKILL.md`, then ask it to turn your flight log into a vertical travel recap. You can specify which legs to remove, how fast to move, and what title to display.

## Run the demo locally

Use Python 3.10+, NumPy, Pillow, FFmpeg with libx264, DejaVu Sans Bold, and Noto Color Emoji. Set `--font` and `--emoji-font` to local font files if your installation uses different paths. Download a 2:1 equirectangular world texture from [NASA Blue Marble](https://science.nasa.gov/earth/earth-observatory/blue-marble-next-generation/base-topography/).

```sh
python -m pip install numpy pillow
python scripts/render.py --routes assets/demo-routes.csv \
  --airports assets/demo-airports.csv --countries assets/demo-countries.csv \
  --earth /path/to/earth.jpg --output demo.mp4
```

Use `--width 540` for a quick preview or `--speed 1.25` for a faster edit. The output is a silent 9:16 MP4 with country or territory labels. Flight lines are estimated great-circle paths between airport coordinates.

For a new itinerary, use an ordered CSV with `origin,destination` as its header and one pair of IATA codes per row. Use the airport and country tables from [OurAirports](https://ourairports.com/data/). Keep personal input and exports in a private local folder when sharing demo code.

## Credits

Satellite imagery from NASA Blue Marble. Airport data from OurAirports. Emoji flags are drawn using the locally installed Noto Color Emoji font.
