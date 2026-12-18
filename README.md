# Baltic AIS 2.0 — portal and map

Public website: https://ais-baltyk.l-krzysiek.workers.dev/

The Cloudflare Workers static-assets build serves the portal at / and the existing Leaflet AIS application at /map. Other public pages: /ports, /weather, /ice and /about. HTML extensions are redirected to their extensionless URLs by Cloudflare's auto-trailing-slash behavior.

The portal is plain HTML/CSS with no third-party requests until the map or external links are opened. Existing map features and data sources remain in map.html. Its URL supports latitude, longitude and integer zoom query parameters; port links use approximate locations. The manifest launches the map directly, retaining the existing PWA identity and scope.

## AIS data sources
- Digitraffic / Fintraffic (MQTT + REST): main feed, strongest in the northern Baltic.
- Open Waters AIS (https://openwaters.io/ais/), anonymous `/v1/stream` over Server-Sent Events, no key: adds ships anywhere in Europe (and worldwide) for the area in view. Anonymous subscriptions are limited to 100 sq°, so the box follows the map (padded view, shrunk to 96 sq° when zoomed out; when a zoomed-out view includes the Baltic it uses 53.5–59.5°N, 9.5–24.5°E). It reconnects only when the view leaves the box, at most once per 8 s. Free for non-commercial use. If it fails, the map keeps running on Digitraffic and retries in the background. In Ship Eco the stream is opened once a minute (and after a pan) only long enough to receive the area snapshot (`snapshot=1`), then closed.
- aisstream.io is not used: it stopped issuing keys and shuts down on 31 December 2026.

## Deployment and testing
- Branch: ais-v2. Keep main unchanged.
- Cloudflare Workers static assets, using the existing wrangler.jsonc. No Vercel or new paid services.
- Check the home page, /map, port map links, mobile layout, Eco mode, weather and Ice panel. Check /robots.txt and /sitemap.xml on the deployed host.
- After deployment, verify the preferred URL and submit the sitemap in Google Search Console from the verified property. The sitemap and metadata do not guarantee indexing.
- The app is informational only, not for navigation. Review provider terms before any commercial use.
