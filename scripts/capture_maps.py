from pathlib import Path
import os
from playwright.sync_api import sync_playwright

root = Path(__file__).resolve().parent.parent
maps_dir = root / 'outputs' / 'maps'
screenshots_dir = root / 'docs' / 'screenshots'
screenshots_dir.mkdir(exist_ok=True)

maps = [
    ('gis-demand-heatmap.png', maps_dir / 'demand_heatmap.html'),
    ('gis-congestion-hotspots.png', maps_dir / 'congestion_hotspots.html'),
    ('gis-od-flows.png', maps_dir / 'od_flows.html'),
]

with sync_playwright() as p:
    browser = p.chromium.launch(headless=True)
    page = browser.new_page(viewport={'width': 1440, 'height': 900})
    for output_name, html_file in maps:
        page.goto('file://' + os.path.abspath(str(html_file)), wait_until='load')
        page.screenshot(path=str(screenshots_dir / output_name), full_page=True)
    browser.close()
