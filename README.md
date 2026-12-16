# Baltic AIS 2.0 — portal and map

Public website: https://ais-baltyk.l-krzysiek.workers.dev/

The Cloudflare Workers static-assets build serves the portal at / and the existing Leaflet AIS application at /map. Other public pages: /ports, /weather, /ice and /about. HTML extensions are redirected to their extensionless URLs by Cloudflare's auto-trailing-slash behavior.

The portal is plain HTML/CSS with no third-party requests until the map or external links are opened. Existing map features and data sources remain in map.html. Its URL supports latitude, longitude and integer zoom query parameters; port links use approximate locations. The manifest launches the map directly, retaining the existing PWA identity and scope.

## Deployment and testing
- Branch: ais-v2. Keep main unchanged.
- Cloudflare Workers static assets, using the existing wrangler.jsonc. No Vercel or new paid services.
- Check the home page, /map, port map links, mobile layout, Eco mode, weather and Ice panel. Check /robots.txt and /sitemap.xml on the deployed host.
- After deployment, verify the preferred URL and submit the sitemap in Google Search Console from the verified property. The sitemap and metadata do not guarantee indexing.
- The app is informational only, not for navigation. Review provider terms before any commercial use.
