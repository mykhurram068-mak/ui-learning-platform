# MAKRadar web app

A mobile-first, vanilla HTML/CSS/JavaScript frontend based on the supplied DealRadar ISB page, retaining its teal/emerald visual identity and dark/light theme.

## Files

- `index.html` — app shell and original layout.
- `makradar.css` — extracted page styles.
- `makradar.js` — MAKRadar UI, API adapter, filters, local saved deals, and browser-only geolocation.
- `manifest.json`, `sw.js`, `icons/` — PWA metadata, offline app-shell cache, and icons.

## Deploy

Upload the complete folder contents to:

`https://makuistudio.com/apps/makradar/`

Keep the files together in the same directory. The app uses relative asset paths.

## Data connection

The frontend is configured to use the current Apps Script Web App deployment:

`https://script.google.com/macros/s/AKfycbxHY3kLD1g_q8SdQaENtBlcwC_e5hJMH5Wij5CYhDeGpfePsPDmOj4gafyRcnM1pV8smA/exec`

It requests these read-only actions:

- `?action=getDeals`
- `?action=getBanks`
- `?action=getCategories`

The expected envelope is `{ "ok": true, "data": [...] }`. Deal rows are adapted from the supplied workbook schema and the joined fields emitted by the Apps Script (`restaurant_name`, `branch_name`, `city`, `area`, `address`, `latitude`, `longitude`, `google_maps_url`, `bank_name`). The API must remain read-only and continue filtering to verified, published, currently valid offers.

## Important data notes

- No demo offers are included. An empty spreadsheet correctly displays an empty state.
- The frontend uses branch latitude/longitude returned by the API for Haversine distance calculations. It does not save visitor GPS coordinates.
- Bank and category chips are populated from the live API. Restaurant cards are populated from `getRestaurants`; verified branch details are joined from `getBranches`. The area dropdown keeps its curated Twin Cities options and appends verified branch areas returned by the API.
- The UI treats offers with a `bank_id`/bank name or eligible-card field as card offers; offers without bank eligibility are treated as restaurant/cash offers. Ensure `bank_id` is populated consistently in the Deals sheet for bank-card discounts.
- The workbook's `valid_days` values should use weekday abbreviations (Mon, Tue, Wed, Thu, Fri, Sat, Sun), comma- or semicolon-separated, or `ALL`.
- `source_url` should be an official/public source URL. The UI only links HTTP(S) sources.
- If a deal applies to multiple banks, the current workbook schema has one `bank_id` per deal. Create one deal row per bank eligibility or extend the API schema before expecting multi-bank chips on one deal.

## Required Apps Script update for this build

The current deployed API already supports `getRestaurants`, `getDeals`, `getBanks`, and `getCategories`. This frontend build additionally requests `getBranches`. Before uploading this frontend, apply the small patch in `APPS_SCRIPT_PATCH.js` to `Code.gs`: add the `getBranches` route case and the `isTrue_` helper, then deploy the existing Web App as a new version. The endpoint intentionally returns only branches whose `status` is `active` and whose `location_verified` field is true. Unverified branch addresses and coordinates are not shown.

If no branch has been verified yet, the directory still lists restaurants but shows that branch locations are awaiting verification. This is expected and does not affect deal publication rules.

## Before going live

1. Add at least one real test deal with a verified source, active restaurant, active branch, active bank/category as applicable, and `verification_status=verified`, `publication_status=published`.
2. Confirm the Apps Script deployment is accessible to anyone who needs to read the public feed, while the spreadsheet itself remains private.
3. Test `getDeals`, `getBanks`, and `getCategories` in a browser. The base `/exec` URL defaults to `getDeals` in the supplied Apps Script.
4. Test GPS on HTTPS and verify branch coordinates before advertising Near Me.
5. Confirm that Apps Script date comparisons use the intended Pakistan timezone and that expiry behavior is correct.
6. Test PWA install and service-worker updates after deployment.

The current API returns an empty array until valid records are entered. That is expected; do not add invented deals to make the interface look populated.
