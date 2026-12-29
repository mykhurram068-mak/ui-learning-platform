/* MAKRadar frontend — vanilla JS, read-only Google Apps Script API. */
'use strict';

const GOOGLE_SCRIPT_URL = 'https://script.google.com/macros/s/AKfycbxHY3kLD1g_q8SdQaENtBlcwC_e5hJMH5Wij5CYhDeGpfePsPDmOj4gafyRcnM1pV8smA/exec';
const CACHE_KEY = 'makradar_deals_v1';
const TODAY_SHORT = new Date().toLocaleDateString('en-US', { weekday: 'short' });
const $ = id => document.getElementById(id);
const safeHttpUrl = value => {
  const raw = String(value ?? '').trim();
  if (!raw) return '';
  try {
    const u = new URL(raw, window.location.href);
    return ['http:', 'https:'].includes(u.protocol) ? u.href : '';
  } catch (_) {
    return '';
  }
};
const escapeHTML = value => String(value ?? '').replace(/[&<>"']/g, ch => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[ch]));
const asNumber = value => value === '' || value == null ? null : Number(value);
const parseDays = value => {
  if (Array.isArray(value)) return value.map(String).map(x => x.trim()).filter(Boolean);
  if (!value) return [];
  const raw = String(value).trim();
  if (/^(all|daily|every day)$/i.test(raw)) return ['ALL'];
  return raw.split(/[,;|]/).map(x => x.trim()).filter(Boolean);
};

const state = {
  deals: safeJSON(localStorage.getItem(CACHE_KEY), []),
  banks: [], categories: [], restaurants: [], branches: [], areas: [],
  sector: localStorage.getItem('makradar_area') || 'ALL',
  selectedBrand: 'ALL', selectedWallets: safeJSON(localStorage.getItem('makradar_banks'), []),
  category: 'ALL', payMode: 'ALL', sortBy: 'BEST_CARD', search: '', todayOnly: false,
  savedIds: safeJSON(localStorage.getItem('makradar_saved'), []), userCoords: null
};
function safeJSON(value, fallback) { try { return value ? JSON.parse(value) : fallback; } catch (_) { return fallback; } }

function showToast(message) {
  const toast = $('toast'); if (!toast) return;
  toast.textContent = message; toast.classList.add('show');
  window.setTimeout(() => toast.classList.remove('show'), 2400);
}
function timeAgo(value) {
  if (!value) return 'Verification date unavailable';
  const date = new Date(value); if (Number.isNaN(date.getTime())) return 'Verified';
  const mins = Math.max(0, Math.floor((Date.now() - date.getTime()) / 60000));
  if (mins < 60) return `Verified ${Math.max(1, mins)}m ago`;
  if (mins < 1440) return `Verified ${Math.floor(mins / 60)}h ago`;
  return `Verified ${Math.floor(mins / 1440)}d ago`;
}
function haversineKm(lat1, lon1, lat2, lon2) {
  const rad = d => d * Math.PI / 180, R = 6371;
  const dLat = rad(lat2-lat1), dLon = rad(lon2-lon1);
  const a = Math.sin(dLat/2)**2 + Math.cos(rad(lat1))*Math.cos(rad(lat2))*Math.sin(dLon/2)**2;
  return 2 * R * Math.atan2(Math.sqrt(a), Math.sqrt(1-a));
}
function normalizeDeal(row) {
  const original = asNumber(row.original_price), discounted = asNumber(row.discounted_price);
  const pct = asNumber(row.discount_percentage);
  const bankName = String(row.bank_name || '').trim();
  const eligible = String(row.eligible_card || '').trim();
  const isBankDeal = Boolean(bankName || row.bank_id || eligible || /bank|card/i.test(String(row.deal_type || '')));
  const banks = bankName ? [bankName] : [];
  if (!isBankDeal) banks.push('Walk-In');
  // A blank branch_id means the deal is available at every active, verified
  // branch belonging to this restaurant. A populated branch_id stays branch-specific.
  const branchLocations = row.branch_id
    ? state.branches.filter(branch => branch.id === String(row.branch_id))
    : state.branches.filter(branch => branch.restaurantId === String(row.restaurant_id || ''));
  const primaryBranch = branchLocations[0] || null;
  const area = [row.area || primaryBranch?.area, row.branch_name || primaryBranch?.name].filter(Boolean).join(' · ') || row.city || primaryBranch?.city || 'Twin Cities';
  const location = [row.address || primaryBranch?.address, row.area || primaryBranch?.area, row.city || primaryBranch?.city].filter(Boolean).join(', ');
  const title = row.deal_title || row.restaurant_name || 'Verified offer';
  let badge = pct != null && pct > 0 ? `${pct}% OFF` : (discounted != null ? `Rs. ${discounted.toLocaleString('en-PK')} DEAL` : 'VERIFIED DEAL');
  if (original != null && discounted != null && original > discounted && !pct) badge = `SAVE Rs. ${(original-discounted).toLocaleString('en-PK')}`;
  const cashText = discounted != null ? `Rs. ${discounted.toLocaleString('en-PK')}` : (original != null ? `Rs. ${original.toLocaleString('en-PK')} standard price` : (isBankDeal ? 'Full menu price' : 'Offer price'));
  const cardText = isBankDeal ? `${pct != null ? `${pct}% off` : badge}${eligible ? ` · ${eligible}` : ''}` : (discounted != null ? cashText : 'See offer terms');
  const validDays = parseDays(row.valid_days);
  const sourceUrl = row.source_url || '';
  const mapsUrl = row.google_maps_url || (location ? `https://www.google.com/maps/search/?api=1&query=${encodeURIComponent(location)}` : `https://www.google.com/maps/search/?api=1&query=${encodeURIComponent((row.restaurant_name || '') + ' Islamabad Rawalpindi')}`);
  return {
    id: String(row.deal_id || ''), restaurantId: row.restaurant_id || '', branchId: row.branch_id || '',
    merchant: row.restaurant_name || title, title, description: row.deal_description || '',
    category: (state.categories.find(c => c.category_id === row.category_id)?.category_name) || row.category_name || row.category_id || 'Other', categoryId: row.category_id || '',
    sector: row.area || primaryBranch?.area || '', area, city: row.city || primaryBranch?.city || '', address: row.address || primaryBranch?.address || '',
    branchLocations,
    latitude: asNumber(row.latitude) ?? primaryBranch?.latitude ?? null,
    longitude: asNumber(row.longitude) ?? primaryBranch?.longitude ?? null,
    badge, discountValue: pct || (original && discounted != null && original > 0 ? Math.round((original-discounted)/original*100) : 0),
    originalPrice: original, discountedPrice: discounted, cashOffer: cashText, cardOffer: cardText,
    cardAdvantageScore: isBankDeal ? (pct || 0) : 0, banks, eligibleCard: eligible,
    validDays, expiresOn: row.valid_until || '', validFrom: row.valid_from || '',
    terms: row.conditions || row.deal_description || 'Please confirm offer conditions with the restaurant or issuing bank before payment.',
    sourceUrl: safeHttpUrl(sourceUrl), lastCheckedAt: row.verified_at || row.updated_at || '', mapsUrl: safeHttpUrl(mapsUrl),
    mapsQuery: location || `${row.restaurant_name || ''} ${row.city || 'Islamabad'}`,
    isBankDeal, featured: String(row.featured).toLowerCase() === 'yes'
  };
}
function getBrand(deal) { return deal.merchant || 'Other'; }
function isDealValidToday(deal) { return !deal.validDays.length || deal.validDays.includes('ALL') || deal.validDays.includes(TODAY_SHORT); }
function nearestBranchForDeal(deal) {
  const branches = Array.isArray(deal.branchLocations) ? deal.branchLocations : [];
  if (!branches.length) return null;
  if (!state.userCoords) return branches[0];
  return branches.reduce((best, branch) => {
    if (!Number.isFinite(branch.latitude) || !Number.isFinite(branch.longitude)) return best;
    const distance = haversineKm(state.userCoords.lat, state.userCoords.lng, branch.latitude, branch.longitude);
    return !best || distance < best.distance ? { branch, distance } : best;
  }, null)?.branch || branches[0];
}
function dealDistance(deal) {
  if (!state.userCoords) return null;
  const branches = Array.isArray(deal.branchLocations) ? deal.branchLocations : [];
  const distances = branches
    .filter(branch => Number.isFinite(branch.latitude) && Number.isFinite(branch.longitude))
    .map(branch => haversineKm(state.userCoords.lat, state.userCoords.lng, branch.latitude, branch.longitude));
  if (distances.length) return Math.min(...distances);
  if (!Number.isFinite(deal.latitude) || !Number.isFinite(deal.longitude)) return null;
  return haversineKm(state.userCoords.lat, state.userCoords.lng, deal.latitude, deal.longitude);
}
function matchesArea(deal) {
  if (state.sector === 'ALL') return true;
  const target = state.sector.toLowerCase();
  const branchMatches = (deal.branchLocations || []).some(branch =>
    [branch.city, branch.area, branch.address, branch.name].some(value => String(value || '').toLowerCase().includes(target)));
  return branchMatches || [deal.sector, deal.area, deal.address].some(v => String(v || '').toLowerCase().includes(target));
}
function cashCard(deal) {
  return { cashText: deal.cashOffer, cardText: deal.cardOffer, extraCardGain: deal.cardAdvantageScore || 0 };
}

async function api(action) {
  const response = await fetch(`${GOOGLE_SCRIPT_URL}?action=${encodeURIComponent(action)}`, { method: 'GET', cache: 'no-store', redirect: 'follow' });
  if (!response.ok) throw new Error(`API returned HTTP ${response.status}`);
  const payload = await response.json();
  if (!payload || payload.ok !== true) throw new Error(payload?.error || 'Unexpected API response');
  return payload.data;
}
async function syncLiveData() {
  $('syncStatus').textContent = 'Syncing…';
  try {
    const [dealRows, bankRows, categoryRows, restaurantRows, branchRows] = await Promise.all([
      api('getDeals'), api('getBanks'), api('getCategories'), api('getRestaurants'), api('getBranches')
    ]);
    if (![dealRows, bankRows, categoryRows, restaurantRows, branchRows].every(Array.isArray)) throw new Error('API returned an unexpected data shape');
    state.banks = bankRows; state.categories = categoryRows;
    state.restaurants = restaurantRows; state.branches = branchRows.map(normalizeBranch);
    populateAreasFromBranches();
    state.deals = dealRows.map(normalizeDeal).filter(d => d.id);
    localStorage.setItem(CACHE_KEY, JSON.stringify(state.deals));
    renderDynamicFilters(); renderBrands(); renderWallets(); renderDeals(); renderRestaurants();
    const newest = state.deals.map(d => d.lastCheckedAt).filter(Boolean).sort().pop();
    $('syncStatus').textContent = `Live · ${state.deals.length} verified deal${state.deals.length === 1 ? '' : 's'}`;
    if (newest) $('syncStatus').title = `Most recent verification: ${new Date(newest).toLocaleString()}`;
  } catch (error) {
    console.error('MAKRadar sync failed:', error);
    $('syncStatus').textContent = state.deals.length ? 'Offline cache' : 'Feed unavailable';
    if (!state.deals.length) renderDeals();
    renderRestaurants();
  }
}
function renderDynamicFilters() {
  const tabs = $('categoryTabs');
  const fixed = `<button class="tab active" data-cat="ALL" type="button">All</button>`;
  const categoryTabs = state.categories.map(c => `<button class="tab" data-cat="${escapeHTML(c.category_id)}" type="button">${escapeHTML(c.category_name)}</button>`).join('');
  tabs.innerHTML = fixed + categoryTabs + `<button class="tab" data-cat="SAVED" type="button">⭐ Saved</button>`;
  tabs.querySelectorAll('[data-cat]').forEach(tab => tab.addEventListener('click', () => {
    tabs.querySelectorAll('.tab').forEach(t => t.classList.toggle('active', t === tab));
    state.category = tab.dataset.cat; renderDeals();
  }));
  // Keep the curated fallback areas, and append verified branch areas from Sheets.
  const areaSelect = $('sectorSelect');
  areaSelect.value = [...areaSelect.options].some(o => o.value === state.sector) ? state.sector : 'ALL';
  state.sector = areaSelect.value;
}
function normalizeBranch(row) {
  const latitude = asNumber(row.latitude), longitude = asNumber(row.longitude);
  const location = [row.address, row.area, row.city].filter(Boolean).join(', ');
  const fallbackMap = location ? `https://www.google.com/maps/search/?api=1&query=${encodeURIComponent(location)}` : '';
  return {
    id: String(row.branch_id || ''), restaurantId: String(row.restaurant_id || ''),
    name: String(row.branch_name || row.area || 'Branch'), city: String(row.city || ''),
    area: String(row.area || ''), address: String(row.address || ''),
    latitude, longitude, mapsUrl: safeHttpUrl(row.google_maps_url) || fallbackMap,
    phone: String(row.phone || '')
  };
}
function populateAreasFromBranches() {
  const select = $('sectorSelect');
  const known = new Set([...select.options].map(option => option.value.toLowerCase()));
  const groups = new Map();
  state.branches.forEach(branch => {
    const area = branch.area.trim();
    if (!area || known.has(area.toLowerCase())) return;
    const city = branch.city || 'Other locations';
    if (!groups.has(city)) groups.set(city, []);
    groups.get(city).push(area);
    known.add(area.toLowerCase());
  });
  groups.forEach((areas, city) => {
    let group = [...select.querySelectorAll('optgroup')].find(item => item.label.toLowerCase() === city.toLowerCase());
    if (!group) { group = document.createElement('optgroup'); group.label = city; select.appendChild(group); }
    [...new Set(areas)].sort().forEach(area => {
      const option = document.createElement('option'); option.value = area; option.textContent = area; group.appendChild(option);
    });
  });
}
function renderRestaurants() {
  const host = $('restaurantGrid');
  if (!host) return;
  const query = state.search.toLowerCase().trim();
  const visible = state.restaurants.filter(restaurant => {
    const branches = state.branches.filter(branch => branch.restaurantId === String(restaurant.restaurant_id || ''));
    const text = [restaurant.restaurant_name, restaurant.cuisine_primary, restaurant.description,
      ...branches.flatMap(branch => [branch.city, branch.area, branch.address])].join(' ').toLowerCase();
    return (!query || text.includes(query)) && (state.sector === 'ALL' || branches.some(branch =>
      [branch.city, branch.area, branch.address].some(value => String(value || '').toLowerCase().includes(state.sector.toLowerCase()))));
  });
  $('restaurantCount').textContent = `${visible.length} restaurant${visible.length === 1 ? '' : 's'}`;
  if (!visible.length) {
    host.innerHTML = '<div class="empty-box"><h3>No matching restaurants</h3><p>Try a different search or area. Restaurant listings appear independently of deal availability.</p></div>';
    return;
  }
  host.innerHTML = visible.map(restaurant => {
    const id = String(restaurant.restaurant_id || '');
    const branches = state.branches.filter(branch => branch.restaurantId === id);
    const website = safeHttpUrl(restaurant.website_url);
    const branchMarkup = branches.length ? branches.map(branch =>
      `<li><span><strong>${escapeHTML(branch.name)}</strong><small>${escapeHTML([branch.area, branch.city].filter(Boolean).join(' · ') || branch.address || 'Verified location')}</small></span>${branch.mapsUrl ? `<a href="${escapeHTML(branch.mapsUrl)}" target="_blank" rel="noopener noreferrer">Map ↗</a>` : ''}</li>`
    ).join('') : '<li class="branch-pending">Branch locations are awaiting verification.</li>';
    const statusText = String(restaurant.status || '').toLowerCase() === 'active_candidate' ? 'Restaurant listing · candidate' : 'Restaurant listing';
    return `<article class="restaurant-card"><div class="restaurant-card-top"><div><span class="restaurant-status">${escapeHTML(statusText)}</span><h3>${escapeHTML(restaurant.restaurant_name || 'Restaurant')}</h3><p>${escapeHTML(restaurant.cuisine_primary || 'Restaurant')}</p></div><span class="branch-count">${branches.length} verified branch${branches.length === 1 ? '' : 'es'}</span></div>${restaurant.description ? `<p class="restaurant-description">${escapeHTML(restaurant.description)}</p>` : ''}<ul class="branch-list">${branchMarkup}</ul><div class="restaurant-actions">${website ? `<a class="act-btn primary" href="${escapeHTML(website)}" target="_blank" rel="noopener noreferrer">Official website ↗</a>` : '<span class="restaurant-no-link">Official website not listed</span>'}</div></article>`;
  }).join('');
}

function renderBrands() {
  const counts = {};
  state.deals.forEach(d => { const brand = getBrand(d); counts[brand] = (counts[brand] || 0) + 1; });
  $('brandBar').innerHTML = Object.keys(counts).sort((a,b) => counts[b]-counts[a]).map(brand =>
    `<button class="chip ${state.selectedBrand === brand ? 'active' : ''}" data-brand="${escapeHTML(brand)}" type="button"><span>${escapeHTML(brand)}</span><span class="count-pill">${counts[brand]}</span></button>`).join('');
  $('brandBar').querySelectorAll('[data-brand]').forEach(btn => btn.addEventListener('click', () => {
    state.selectedBrand = state.selectedBrand === btn.dataset.brand ? 'ALL' : btn.dataset.brand; renderBrands(); renderDeals();
  }));
}
function renderWallets() {
  const banks = state.banks.length ? state.banks.map(b => ({id:b.bank_name, name:b.bank_name})) : [];
  $('walletBar').innerHTML = banks.map(bank => `<button class="chip ${state.selectedWallets.includes(bank.id) ? 'active' : ''}" data-wallet="${escapeHTML(bank.id)}" type="button"><span class="dot" style="background:var(--emerald)"></span><span>${escapeHTML(bank.name)}</span></button>`).join('');
  $('walletBar').querySelectorAll('[data-wallet]').forEach(btn => btn.addEventListener('click', () => {
    const id = btn.dataset.wallet;
    state.selectedWallets = state.selectedWallets.includes(id) ? state.selectedWallets.filter(x => x !== id) : [...state.selectedWallets, id];
    localStorage.setItem('makradar_banks', JSON.stringify(state.selectedWallets)); renderWallets(); renderDeals();
  }));
}
function renderDeals() {
  const query = state.search.toLowerCase().trim();
  $('clearSearchBtn').classList.toggle('show', Boolean(query));
  const today = new Date(); today.setHours(0,0,0,0);
  const enriched = state.deals.filter(d => {
    const expiry = d.expiresOn ? new Date(d.expiresOn) : null;
    const notExpired = !expiry || Number.isNaN(expiry.getTime()) || expiry >= today;
    const categoryMatch = state.category === 'ALL' || (state.category === 'SAVED' ? state.savedIds.includes(d.id) : d.categoryId === state.category || d.category === state.category);
    const bankMatch = !state.selectedWallets.length || d.banks.some(b => state.selectedWallets.includes(b));
    const paymentMatch = state.payMode === 'ALL' || (state.payMode === 'CARD_ONLY' && d.isBankDeal) || (state.payMode === 'CASH_OK' && !d.isBankDeal);
    const branchSearchText = (d.branchLocations || []).flatMap(branch => [branch.name, branch.city, branch.area, branch.address]);
    const searchMatch = !query || [d.merchant,d.title,d.area,d.address,d.terms,d.category,d.city,...branchSearchText,...d.banks].join(' ').toLowerCase().includes(query);
    return notExpired && matchesArea(d) && (state.selectedBrand === 'ALL' || getBrand(d) === state.selectedBrand) && categoryMatch && bankMatch && paymentMatch && (!state.todayOnly || isDealValidToday(d)) && searchMatch;
  }).map(d => ({...d, _nearestBranch:nearestBranchForDeal(d), _distanceKm:dealDistance(d), _payCompare:cashCard(d)}));
  enriched.sort((a,b) => {
    if (state.sortBy === 'NEAREST') return (a._distanceKm ?? Infinity) - (b._distanceKm ?? Infinity);
    if (state.sortBy === 'RECENT') return new Date(b.lastCheckedAt || 0) - new Date(a.lastCheckedAt || 0);
    if (state.sortBy === 'HIGHEST_OFF') return b.discountValue - a.discountValue;
    return b._payCompare.extraCardGain - a._payCompare.extraCardGain;
  });
  $('resultsMeta').innerHTML = `Showing <strong>${enriched.length}</strong> deal${enriched.length === 1 ? '' : 's'}`;
  renderRestaurants();
  if (!enriched.length) {
    $('dealGrid').innerHTML = `<div class="empty-box"><h3>No verified deals to show yet</h3><p>Try another area or clear your filters. New offers appear here after they are verified and published.</p></div>`;
    return;
  }
  $('dealGrid').innerHTML = enriched.map(deal => {
    const saved = state.savedIds.includes(deal.id), days = deal.validDays.length ? (deal.validDays.includes('ALL') ? 'All week' : deal.validDays.join(', ')) : 'Check offer days';
    const distance = deal._distanceKm == null ? '' : `<span class="distance-badge">📍 ${deal._distanceKm.toFixed(1)} km</span>`;
    const displayBranch = deal._nearestBranch;
    const displayArea = displayBranch ? [displayBranch.name, displayBranch.area, displayBranch.city].filter(Boolean).join(' · ') : deal.area;
    const mapsUrl = displayBranch?.mapsUrl || deal.mapsUrl;
    const shareText = `MAKRadar deal: ${deal.title} at ${deal.merchant}. ${deal.badge}. ${displayArea}. ${deal.terms} ${window.location.href}`;
    const sourceLink = deal.sourceUrl ? `<a href="${escapeHTML(deal.sourceUrl)}" target="_blank" rel="noopener noreferrer" class="act-btn primary">Official ↗</a>` : `<span class="act-btn" aria-label="No public source link">Source on file</span>`;
    const bankTags = deal.banks.map(bank => `<span class="bank-tag ${state.selectedWallets.includes(bank) ? 'match' : ''}">${escapeHTML(bank)}</span>`).join('');
    return `<article class="deal-card"><div><div class="card-top"><div class="badge-group"><span class="badge">${escapeHTML(deal.badge)}</span>${distance}</div><button class="save-btn ${saved ? 'saved' : ''}" data-save="${escapeHTML(deal.id)}" aria-label="${saved ? 'Remove saved deal' : 'Save deal'}">${saved ? '★' : '☆'}</button></div>
      <h2 class="merchant-title">${escapeHTML(deal.merchant)}</h2><div class="merchant-sub"><span class="cat-pill">${escapeHTML(deal.category)}</span><span>• ${escapeHTML(displayArea)}</span></div>
      <p class="deal-description">${escapeHTML(deal.title)}</p>
      <div class="pay-compare"><div class="pay-box"><span class="pay-box-label">💵 Offer / Cash</span><span class="pay-box-val">${escapeHTML(deal._payCompare.cashText)}</span></div><div class="pay-box card-win"><span class="pay-box-label">💳 Bank / Card</span><span class="pay-box-val">${escapeHTML(deal._payCompare.cardText)}</span></div></div>
      <div class="terms-box">${escapeHTML(deal.terms)}<div class="terms-meta"><span>● ${escapeHTML(days)}</span><span class="verified-stamp">✓ ${escapeHTML(timeAgo(deal.lastCheckedAt))}</span>${deal.expiresOn ? `<span>Ends ${escapeHTML(String(deal.expiresOn).slice(0,10))}</span>` : ''}</div></div></div>
      <div><div class="banks-list">${bankTags || '<span class="bank-tag">Restaurant offer</span>'}</div><div class="actions-row"><a href="${escapeHTML(mapsUrl)}" target="_blank" rel="noopener noreferrer" class="act-btn">📍 Map</a>${sourceLink}<a href="https://wa.me/?text=${encodeURIComponent(shareText)}" target="_blank" rel="noopener noreferrer" class="act-btn">📲 Share</a></div></div></article>`;
  }).join('');
  $('dealGrid').querySelectorAll('[data-save]').forEach(btn => btn.addEventListener('click', () => {
    const id = btn.dataset.save;
    state.savedIds = state.savedIds.includes(id) ? state.savedIds.filter(x => x !== id) : [...state.savedIds,id];
    localStorage.setItem('makradar_saved', JSON.stringify(state.savedIds)); renderDeals();
    showToast(state.savedIds.includes(id) ? 'Deal saved on this device' : 'Removed from saved deals');
  }));
}
function toggleNearMe(force) {
  const enable = typeof force === 'boolean' ? force : !state.userCoords;
  if (!enable) {
    state.userCoords = null; state.sortBy = 'BEST_CARD'; $('sortSelect').value = 'BEST_CARD';
    $('nearMeBtn').classList.remove('active'); $('nearMeLabel').textContent = 'Near Me';
    $('sectorBox').classList.remove('hidden'); $('locationBanner').classList.remove('show'); renderDeals(); return;
  }
  if (!navigator.geolocation) { showToast('Location is not supported in this browser.'); return; }
  $('nearMeLabel').textContent = 'Locating…';
  navigator.geolocation.getCurrentPosition(position => {
    state.userCoords = {lat:position.coords.latitude,lng:position.coords.longitude};
    state.sortBy = 'NEAREST'; $('sortSelect').value = 'NEAREST'; $('nearMeBtn').classList.add('active');
    $('nearMeLabel').textContent = 'Near Me: ON'; $('sectorBox').classList.add('hidden'); $('locationBanner').classList.add('show');
    renderDeals();
    if (!state.deals.some(d => Number.isFinite(d.latitude) && Number.isFinite(d.longitude))) showToast('Branch coordinates are not yet available.');
    else showToast('Nearest verified branches are shown first.');
  }, () => { $('nearMeLabel').textContent = 'Near Me'; showToast('Location permission not granted. Choose an area instead.'); }, {enableHighAccuracy:false,timeout:10000,maximumAge:60000});
}
function bindEvents() {
  $('themeToggle').addEventListener('click', () => {
    const dark = document.documentElement.classList.toggle('dark'); localStorage.setItem('mak_theme',dark?'dark':'light'); $('themeToggle').textContent = dark?'☀':'☾';
  });
  $('themeToggle').textContent = document.documentElement.classList.contains('dark')?'☀':'☾';
  $('nearMeBtn').addEventListener('click',()=>toggleNearMe()); $('disableGpsBtn').addEventListener('click',()=>toggleNearMe(false));
  $('sectorSelect').value = state.sector;
  $('sectorSelect').addEventListener('change',e=>{state.sector=e.target.value;localStorage.setItem('makradar_area',state.sector);renderDeals();});
  $('searchInput').addEventListener('input',e=>{state.search=e.target.value;renderDeals();});
  $('clearSearchBtn').addEventListener('click',()=>{$('searchInput').value='';state.search='';renderDeals();});
  $('todayToggle').addEventListener('click',e=>{state.todayOnly=!state.todayOnly;e.currentTarget.classList.toggle('active',state.todayOnly);renderDeals();});
  $('payModeSelect').addEventListener('change',e=>{state.payMode=e.target.value;renderDeals();});
  $('sortSelect').addEventListener('change',e=>{state.sortBy=e.target.value;if(state.sortBy==='NEAREST'&&!state.userCoords){toggleNearMe(true);return;}renderDeals();});
  $('resetBrandsBtn').addEventListener('click',()=>{state.selectedBrand='ALL';renderBrands();renderDeals();});
  $('resetWalletsBtn').addEventListener('click',()=>{state.selectedWallets=[];localStorage.setItem('makradar_banks','[]');renderWallets();renderDeals();});
}
function setupInstallPrompt() {
  const button = $('installAppBtn'); let promptEvent = null;
  const standalone = window.matchMedia('(display-mode: standalone)').matches || window.navigator.standalone === true;
  const ios = /iphone|ipad|ipod/i.test(navigator.userAgent);
  if (standalone) return;
  window.addEventListener('beforeinstallprompt', event => {event.preventDefault();promptEvent=event;button.classList.add('visible');});
  if (ios) button.classList.add('visible');
  button.addEventListener('click',async()=>{
    if(promptEvent){promptEvent.prompt();const choice=await promptEvent.userChoice;if(choice.outcome==='accepted'){button.classList.remove('visible');showToast('Installing MAKRadar…');}promptEvent=null;}
    else if(ios) showToast("Tap Safari's Share icon, then choose Add to Home Screen.");
  });
  window.addEventListener('appinstalled',()=>{button.classList.remove('visible');showToast('MAKRadar installed.');});
}

bindEvents(); setupInstallPrompt();
renderBrands(); renderWallets(); renderDeals(); renderRestaurants();
syncLiveData();
