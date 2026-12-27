/* MAKRadar Apps Script patch — add verified branch feed
 *
 * 1. In route_(action, params), add this case before `default:`:
 *
 *    case 'getBranches': return getRows_(CONFIG.PUBLIC_SHEETS.branches)
 *      .filter(r => String(r.status).trim().toLowerCase() === 'active' && isTrue_(r.location_verified));
 *
 * 2. Add the helper below anywhere at top level in Code.gs.
 * 3. Save and deploy the existing Web App as a NEW VERSION.
 *
 * This deliberately exposes only active branches whose location_verified
 * field is TRUE / yes / 1. Pending or unverified branch locations stay private.
 */

function isTrue_(value) {
  return value === true || value === 1 ||
    ['true', 'yes', 'y', '1', 'verified'].includes(String(value).trim().toLowerCase());
}
