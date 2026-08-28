/**
 * ResQ-AI: Rescue Coordinator Incident Dashboard Client Logic (STEP 14)
 * ---------------------------------------------------------------------
 * Handles:
 * 1. Periodic fetching (every 3s) from GET /api/incidents.
 * 2. Dynamic aggregation for Summary Metric Cards (Total, Critical, P1, New).
 * 3. Strict Operational Priority Sorting (P1 -> P2 -> P3 -> P4, then Criticality, then Time).
 * 4. Multi-criteria Filtering (Priority, Risk Level, Status, Search).
 * 5. Interactive Leaflet Operational Mission Map with P1 pulsing indicators.
 * 6. Detailed Incident Packet Modal viewer with explainable risk/priority reasons.
 */

// State
let allIncidents = [];
let filteredIncidents = [];
let activeIncidentModal = null;
let rescuerMap = null;
let mapMarkers = {};
let isMapInitialized = false;

// Priority & Risk Rank Weights for strict urgency sorting
const PRIORITY_WEIGHTS = { 'P1': 4, 'P2': 3, 'P3': 2, 'P4': 1 };
const RISK_WEIGHTS = { 'CRITICAL': 4, 'HIGH': 3, 'MEDIUM': 2, 'LOW': 1 };

document.addEventListener('DOMContentLoaded', () => {
  initMap();
  setupFilterListeners();
  setupModalListeners();
  fetchIncidents();
  setInterval(fetchIncidents, 3000);
});

// ---------------- Leaflet Operational Map ---------------- //

function initMap() {
  const mapContainer = document.getElementById('rescuer-map');
  if (!mapContainer || isMapInitialized) return;

  // Default coordinate: Chennai rescue corridor (13.0827, 80.2707)
  rescuerMap = L.map('rescuer-map', {
    center: [13.0827, 80.2707],
    zoom: 14,
    zoomControl: true,
    attributionControl: false
  });

  // Dark-themed CartoDB tile layer
  L.tileLayer('https://{s}.basemaps.cartocdn.com/dark_all/{z}/{x}/{y}{r}.png', {
    maxZoom: 19,
    subdomains: 'abcd',
  }).addTo(rescuerMap);

  isMapInitialized = true;
}

function updateMapMarkers(incidents) {
  if (!rescuerMap) return;

  const currentIds = new Set(incidents.map(i => i.incident_id));

  // Remove stale markers
  Object.keys(mapMarkers).forEach(id => {
    if (!currentIds.has(id)) {
      rescuerMap.removeLayer(mapMarkers[id]);
      delete mapMarkers[id];
    }
  });

  if (incidents.length === 0) return;

  const latLngs = [];

  incidents.forEach(inc => {
    const loc = inc.location || {};
    const lat = parseFloat(loc.latitude);
    const lon = parseFloat(loc.longitude);

    if (isNaN(lat) || isNaN(lon)) return;
    latLngs.push([lat, lon]);

    const isP1 = inc.priority && inc.priority.priority === 'P1';
    const hasSurvivor = inc.detection && inc.detection.classes && inc.detection.classes.includes('potential_survivor');
    const hasFire = inc.detection && inc.detection.classes && inc.detection.classes.includes('fire');

    let markerColor = '#38bdf8'; // Default blue
    if (hasSurvivor && hasFire) markerColor = '#ef4444'; // Red for survivor + fire
    else if (hasSurvivor) markerColor = '#00e673'; // Green
    else if (hasFire) markerColor = '#ff4b2b'; // Orange-red
    else markerColor = '#94a3b8'; // Gray

    const iconHtml = `
      <div class="map-marker-pin ${isP1 ? 'marker-p1-glow' : ''}" style="background-color: ${markerColor};">
        <span class="marker-pin-inner"></span>
      </div>
    `;

    const customIcon = L.divIcon({
      html: iconHtml,
      className: 'rescuer-map-icon',
      iconSize: [24, 24],
      iconAnchor: [12, 12]
    });

    const popupContent = `
      <div class="map-popup-card">
        <div class="popup-header">
          <strong>${inc.incident_id}</strong>
          <span class="badge-priority badge-${(inc.priority ? inc.priority.priority : 'P4').toLowerCase()}">${inc.priority ? inc.priority.priority : 'P4'}</span>
        </div>
        <div class="popup-body">
          <div><strong>Risk:</strong> <span class="risk-text-${(inc.risk ? inc.risk.risk_level : 'LOW').toLowerCase()}">${inc.risk ? inc.risk.risk_level : 'LOW'}</span></div>
          <div><strong>Classes:</strong> ${(inc.detection ? inc.detection.classes : []).join(', ') || 'None'}</div>
          <div><strong>Coordinates:</strong> ${lat.toFixed(4)}, ${lon.toFixed(4)}</div>
          <div><strong>Status:</strong> ${inc.status || 'NEW'}</div>
        </div>
        <button class="btn-popup-details" onclick="openIncidentModal('${inc.incident_id}')">View Details</button>
      </div>
    `;

    if (mapMarkers[inc.incident_id]) {
      mapMarkers[inc.incident_id].setLatLng([lat, lon]);
      mapMarkers[inc.incident_id].setPopupContent(popupContent);
    } else {
      const marker = L.marker([lat, lon], { icon: customIcon }).addTo(rescuerMap);
      marker.bindPopup(popupContent);
      mapMarkers[inc.incident_id] = marker;
    }
  });

  if (latLngs.length > 0 && !window._userHasPannedMap) {
    try {
      rescuerMap.fitBounds(L.latLngBounds(latLngs), { padding: [30, 30], maxZoom: 15 });
    } catch (e) {}
  }
}

// ---------------- API Fetch & Urgency Sorting ---------------- //

async function fetchIncidents() {
  try {
    const res = await fetch('/api/incidents');
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    const data = await res.json();
    allIncidents = data.incidents || [];

    updateSummaryMetrics(allIncidents);
    updateCriticalBanner(allIncidents);
    applyFiltersAndRender();
  } catch (err) {
    console.error('Failed to fetch incidents:', err);
  }
}

function updateSummaryMetrics(incidents) {
  const total = incidents.length;
  let criticalCount = 0;
  let p1Count = 0;
  let newCount = 0;
  let ackCount = 0;
  let assignedCount = 0;
  let inProgressCount = 0;

  incidents.forEach(inc => {
    if (inc.risk && inc.risk.risk_level === 'CRITICAL') criticalCount++;
    if (inc.priority && inc.priority.priority === 'P1') p1Count++;
    const st = (inc.status || 'NEW').toUpperCase();
    if (st === 'NEW') newCount++;
    if (st === 'ACKNOWLEDGED') ackCount++;
    if (st === 'ASSIGNED') assignedCount++;
    if (st === 'RESCUE_IN_PROGRESS') inProgressCount++;
  });

  const elTotal = document.getElementById('metric-total');
  const elCrit = document.getElementById('metric-critical');
  const elP1 = document.getElementById('metric-p1');
  const elNew = document.getElementById('metric-new');
  const elAck = document.getElementById('metric-ack');
  const elAssigned = document.getElementById('metric-assigned');
  const elInProgress = document.getElementById('metric-in-progress');

  if (elTotal) elTotal.textContent = total;
  if (elCrit) elCrit.textContent = criticalCount;
  if (elP1) elP1.textContent = p1Count;
  if (elNew) elNew.textContent = newCount;
  if (elAck) elAck.textContent = ackCount;
  if (elAssigned) elAssigned.textContent = assignedCount;
  if (elInProgress) elInProgress.textContent = inProgressCount;
}

function updateCriticalBanner(incidents) {
  const p1Incidents = incidents.filter(i => i.priority && i.priority.priority === 'P1');
  const banner = document.getElementById('critical-alert-banner');
  const bannerText = document.getElementById('critical-alert-text');

  if (p1Incidents.length > 0) {
    banner.className = 'critical-banner banner-active';
    bannerText.innerHTML = `<strong>🚨 CRITICAL INCIDENTS REQUIRE ATTENTION</strong> — ${p1Incidents.length} P1 incident(s) require immediate rescue response.`;
  } else {
    banner.className = 'critical-banner banner-idle';
    bannerText.innerHTML = `<strong>No critical incidents requiring immediate response.</strong> Monitoring active queue.`;
  }
}

// Strict Urgency Comparator: P1 -> P2 -> P3 -> P4, then CRITICAL -> HIGH -> MEDIUM -> LOW, then newest
function sortIncidentsByUrgency(incidents) {
  return incidents.slice().sort((a, b) => {
    const pA = (a.priority && a.priority.priority) || 'P4';
    const pB = (b.priority && b.priority.priority) || 'P4';
    const wA = PRIORITY_WEIGHTS[pA] || 0;
    const wB = PRIORITY_WEIGHTS[pB] || 0;
    if (wA !== wB) return wB - wA;

    const rA = (a.risk && a.risk.risk_level) || 'LOW';
    const rB = (b.risk && b.risk.risk_level) || 'LOW';
    const rwA = RISK_WEIGHTS[rA] || 0;
    const rwB = RISK_WEIGHTS[rB] || 0;
    if (rwA !== rwB) return rwB - rwA;

    // Newest observation time
    return (b.last_seen || '').localeCompare(a.last_seen || '');
  });
}

// ---------------- Filtering & Queue Rendering ---------------- //

function setupFilterListeners() {
  const priorityFilter = document.getElementById('filter-priority');
  const riskFilter = document.getElementById('filter-risk');
  const statusFilter = document.getElementById('filter-status');
  const searchInput = document.getElementById('filter-search');

  if (priorityFilter) priorityFilter.addEventListener('change', applyFiltersAndRender);
  if (riskFilter) riskFilter.addEventListener('change', applyFiltersAndRender);
  if (statusFilter) statusFilter.addEventListener('change', applyFiltersAndRender);
  if (searchInput) searchInput.addEventListener('input', applyFiltersAndRender);
}

function applyFiltersAndRender() {
  const priorityVal = document.getElementById('filter-priority')?.value || 'ALL';
  const riskVal = document.getElementById('filter-risk')?.value || 'ALL';
  const statusVal = document.getElementById('filter-status')?.value || 'ALL';
  const query = (document.getElementById('filter-search')?.value || '').trim().toLowerCase();

  let list = allIncidents.filter(inc => {
    if (priorityVal !== 'ALL' && inc.priority?.priority !== priorityVal) return false;
    if (riskVal !== 'ALL' && inc.risk?.risk_level !== riskVal) return false;
    const st = (inc.status || 'NEW').toUpperCase();
    if (statusVal !== 'ALL' && st !== statusVal) return false;
    if (query) {
      const matchId = (inc.incident_id || '').toLowerCase().includes(query);
      const matchClasses = (inc.detection?.classes || []).some(c => c.toLowerCase().includes(query));
      if (!matchId && !matchClasses) return false;
    }
    return true;
  });

  filteredIncidents = sortIncidentsByUrgency(list);
  renderIncidentQueue(filteredIncidents);
  updateMapMarkers(filteredIncidents);

  const countBadge = document.getElementById('queue-count-badge');
  if (countBadge) {
    countBadge.textContent = `Showing ${filteredIncidents.length} of ${allIncidents.length}`;
  }
}

function renderIncidentQueue(incidents) {
  const queueList = document.getElementById('incident-queue-list');
  const emptyState = document.getElementById('incident-empty-state');

  if (!queueList) return;

  if (incidents.length === 0) {
    queueList.innerHTML = '';
    if (emptyState) emptyState.style.display = 'block';
    return;
  }

  if (emptyState) emptyState.style.display = 'none';

  queueList.innerHTML = incidents.map(inc => {
    const pCode = (inc.priority?.priority || 'P4').toUpperCase();
    const pLabel = inc.priority?.priority_label || 'LOW';
    const rLevel = (inc.risk?.risk_level || 'LOW').toUpperCase();
    const isP1 = pCode === 'P1';
    const st = (inc.status || 'NEW').toUpperCase();

    // Format confidence breakdown
    const dets = inc.detection?.detections || [];
    const confBadges = dets.map(d => {
      const cName = formatClassName(d.class);
      const confPct = Math.round((d.conf || 0) * 100);
      return `<span class="det-conf-pill">${cName} — <strong>${confPct}%</strong></span>`;
    }).join(' ');

    const lat = inc.location?.latitude ? Number(inc.location.latitude).toFixed(4) : '--';
    const lon = inc.location?.longitude ? Number(inc.location.longitude).toFixed(4) : '--';
    const alt = inc.location?.altitude ? Number(inc.location.altitude).toFixed(1) : '--';

    let lifecycleHtml = '';
    let actionHtml = '';

    if (st === 'NEW') {
      lifecycleHtml = `<div class="lifecycle-badge lifecycle-new">🟡 Awaiting coordinator acknowledgement</div>`;
      actionHtml = `<button class="btn-acknowledge" id="btn-ack-${inc.incident_id}" onclick="acknowledgeIncident('${inc.incident_id}')"><span>⚡ ACKNOWLEDGE INCIDENT</span></button>`;
    } else if (st === 'ACKNOWLEDGED') {
      lifecycleHtml = `<div class="lifecycle-badge lifecycle-ack">🟢 Coordinator acknowledged</div>`;
      actionHtml = `<div style="display:flex; align-items:center; gap:8px;">
        <div class="ack-audit-badge">✓ Ack by: <strong>${inc.acknowledged_by || 'rescuer'}</strong> (${inc.acknowledged_at || '--'})</div>
        <button class="btn-assign-team" id="btn-assign-${inc.incident_id}" onclick="openAssignModal('${inc.incident_id}')"><span>🚀 ASSIGN RESCUE TEAM</span></button>
      </div>`;
    } else if (st === 'ASSIGNED') {
      lifecycleHtml = `<div class="lifecycle-badge lifecycle-assigned">🔵 Team Assigned: ${inc.assigned_team_name}</div>`;
      actionHtml = `<div style="display:flex; align-items:center; justify-content:space-between; gap:10px; flex-wrap:wrap; width:100%;">
        <div class="assigned-audit-box" style="margin-top:0; flex:1; min-width:200px;">
          <div>✓ Assigned: <strong style="color:#ffffff;">${inc.assigned_team_name}</strong> <span style="font-size:10px; color:#93c5fd;">(${inc.assigned_team_type || 'GROUND_RESPONSE'})</span></div>
          <div style="margin-top:2px;">⏱️ ETA: <strong style="color:#fbbf24;">~${inc.estimated_arrival_minutes} mins</strong> (Estimated) | By: <strong>${inc.assigned_by || 'rescuer'}</strong> (${inc.assigned_at || '--'})</div>
        </div>
        <button class="btn-start-rescue" id="btn-start-${inc.incident_id}" onclick="openStartRescueModal('${inc.incident_id}')"><span>🚑 START RESCUE</span></button>
      </div>`;
    } else if (st === 'RESCUE_IN_PROGRESS') {
      lifecycleHtml = `<div class="lifecycle-badge lifecycle-in-progress">🟠 RESCUE IN PROGRESS</div>`;
      actionHtml = `<div class="in-progress-audit-box" style="margin-top:0; width:100%;">
        <div>✓ Team: <strong style="color:#ffffff;">${inc.assigned_team_name || 'Ground Response'}</strong> <span style="font-size:10px; color:#fed7aa;">(${inc.assigned_team_type || 'GROUND_RESPONSE'})</span></div>
        <div style="margin-top:2px;">⏱️ ETA: <strong style="color:#fbbf24;">~${inc.estimated_arrival_minutes || '--'} mins</strong> (Estimated) | Assigned by: <strong>${inc.assigned_by || 'rescuer'}</strong></div>
        <div style="margin-top:2px; color:#fdba74;">🚑 <strong>Rescue Started by:</strong> <strong>${inc.rescue_started_by || 'rescuer'}</strong> (${inc.rescue_started_at || '--'})</div>
      </div>`;
    }

    return `
      <div class="incident-card ${isP1 ? 'incident-card-p1' : ''}" id="card-${inc.incident_id}">
        <div class="incident-card-header">
          <div class="incident-id-group">
            <span class="incident-id-badge">${inc.incident_id}</span>
            <span class="status-pill status-${st.toLowerCase()}">${st}</span>
          </div>
          <div class="incident-badges-group">
            <span class="priority-pill priority-${pCode.toLowerCase()}">${pCode} — ${pLabel}</span>
            <span class="risk-pill risk-${rLevel.toLowerCase()}">${rLevel}</span>
          </div>
        </div>

        <div class="incident-card-body">
          ${lifecycleHtml}

          <div class="detections-row">
            ${confBadges || '<span class="text-muted">No raw detections</span>'}
          </div>

          <div class="incident-meta-grid">
            <div class="meta-cell">
              <span class="meta-label">Location (GPS)</span>
              <span class="meta-val mono">📍 ${lat}, ${lon} (${alt}m)</span>
            </div>
            <div class="meta-cell">
              <span class="meta-label">Timeline & Source</span>
              <span class="meta-val mono">⏱️ ${inc.last_seen || inc.timestamp || '--'} • <strong style="color:#38bdf8;">${inc.input_source === 'uploaded_simulated_drone' ? 'SIMULATED DRONE' : 'LIVE CAMERA'}</strong> ${inc.source_filename ? `<span style="color:#94a3b8; font-size:10px;">(${inc.source_filename})</span>` : ''}</span>
            </div>
          </div>

          <div class="incident-reason-preview">
            ${inc.priority?.priority_reason || inc.risk?.risk_reason || 'Incident under monitoring.'}
          </div>
        </div>

        <div class="incident-card-footer" style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:8px;">
          <button class="btn-view-details" onclick="openIncidentModal('${inc.incident_id}')">
            <span>🔍 View Details</span>
          </button>
          ${actionHtml}
        </div>
      </div>
    `;
  }).join('');
}

// ---------------- Acknowledgment Workflow (STEP 15) ---------------- //

async function acknowledgeIncident(incidentId) {
  const btn = document.getElementById(`btn-ack-${incidentId}`);
  if (btn) {
    btn.disabled = true;
    btn.innerHTML = '<span>⏳ Acknowledging...</span>';
  }

  try {
    const res = await fetch(`/api/incidents/${incidentId}/acknowledge`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json'
      }
    });

    const data = await res.json();
    if (!res.ok) {
      alert(`Acknowledgment failed: ${data.error || 'Unknown error'}`);
      if (btn) {
        btn.disabled = false;
        btn.innerHTML = '<span>⚡ ACKNOWLEDGE INCIDENT</span>';
      }
      return;
    }

    // Update local incidents cache
    const updated = data.incident;
    const idx = allIncidents.findIndex(i => i.incident_id === incidentId);
    if (idx !== -1 && updated) {
      allIncidents[idx] = updated;
    }

    // Immediately re-render queue and summary metrics without full page refresh
    updateSummaryMetrics(allIncidents);
    updateCriticalBanner(allIncidents);
    applyFiltersAndRender();

    // If modal is open for this incident, refresh modal view
    const modal = document.getElementById('modal-backdrop');
    if (modal && modal.style.display === 'flex') {
      const currentModalId = document.getElementById('modal-inc-id')?.textContent;
      if (currentModalId === incidentId) {
        openIncidentModal(incidentId);
      }
    }
  } catch (err) {
    console.error('Error acknowledging incident:', err);
    alert(`Network error while acknowledging incident: ${err.message}`);
    if (btn) {
      btn.disabled = false;
      btn.innerHTML = '<span>⚡ ACKNOWLEDGE INCIDENT</span>';
    }
  }
}

// ---------------- Team Assignment Workflow (STEP 16) ---------------- //

const DEMO_RESCUE_TEAMS = [
  { team_id: "TEAM-001", name: "Ground Team Alpha", type: "GROUND_RESPONSE", description: "Primary ground search and rescue team." },
  { team_id: "TEAM-002", name: "Ground Team Bravo", type: "GROUND_RESPONSE", description: "Secondary ground search and rescue team." },
  { team_id: "TEAM-003", name: "UAV Squad Beta", type: "UAV_RESPONSE", description: "Aerial reconnaissance and rapid assessment team." },
  { team_id: "TEAM-004", name: "Medical Response Team", type: "MEDICAL_RESPONSE", description: "Medical support and casualty response team." },
];

let targetAssignmentIncidentId = null;
let currentSelectedTeamId = "TEAM-001";

function openAssignModal(incidentId) {
  const inc = allIncidents.find(i => i.incident_id === incidentId);
  if (!inc) return;

  targetAssignmentIncidentId = incidentId;
  currentSelectedTeamId = "TEAM-001";

  document.getElementById('assign-modal-inc-id').textContent = inc.incident_id;
  document.getElementById('assign-summary-priority').textContent = `${inc.priority?.priority || 'P1'} (${inc.priority?.priority_label || 'IMMEDIATE'})`;
  document.getElementById('assign-summary-risk').textContent = `${inc.risk?.risk_level || 'CRITICAL'} (${inc.risk?.risk_score ?? '--'})`;
  
  const lat = inc.location?.latitude ? Number(inc.location.latitude).toFixed(4) : '--';
  const lon = inc.location?.longitude ? Number(inc.location.longitude).toFixed(4) : '--';
  document.getElementById('assign-summary-location').textContent = `${lat}, ${lon}`;

  // Render Teams List
  const teamsListEl = document.getElementById('assign-teams-list');
  if (teamsListEl) {
    teamsListEl.innerHTML = DEMO_RESCUE_TEAMS.map(team => `
      <div class="team-card-option ${team.team_id === currentSelectedTeamId ? 'selected' : ''}" id="team-opt-${team.team_id}" onclick="selectTeamOption('${team.team_id}')">
        <input type="radio" name="team_choice" value="${team.team_id}" ${team.team_id === currentSelectedTeamId ? 'checked' : ''} style="margin-top:3px;">
        <div style="flex:1;">
          <div style="display:flex; justify-content:space-between; align-items:center;">
            <strong style="color:#ffffff; font-size:13px;">${team.name}</strong>
            <span class="mono" style="font-size:10px; color:#60a5fa; background:rgba(59,130,246,0.15); padding:2px 6px; border-radius:4px;">${team.type}</span>
          </div>
          <div style="font-size:11.5px; color:#94a3b8; margin-top:2px;">${team.description}</div>
        </div>
      </div>
    `).join('');
  }

  // Set default ETA to 10 mins
  const etaSelect = document.getElementById('assign-eta-select');
  if (etaSelect) etaSelect.value = "10";

  const modal = document.getElementById('assign-modal-backdrop');
  if (modal) modal.style.display = 'flex';
}

function selectTeamOption(teamId) {
  currentSelectedTeamId = teamId;
  DEMO_RESCUE_TEAMS.forEach(t => {
    const el = document.getElementById(`team-opt-${t.team_id}`);
    if (el) {
      if (t.team_id === teamId) {
        el.classList.add('selected');
        const radio = el.querySelector('input[type="radio"]');
        if (radio) radio.checked = true;
      } else {
        el.classList.remove('selected');
      }
    }
  });
}

function closeAssignModal() {
  const modal = document.getElementById('assign-modal-backdrop');
  if (modal) modal.style.display = 'none';
  targetAssignmentIncidentId = null;
}

async function confirmAssignmentSubmit() {
  if (!targetAssignmentIncidentId) return;

  const etaVal = parseInt(document.getElementById('assign-eta-select')?.value || '10', 10);
  const teamObj = DEMO_RESCUE_TEAMS.find(t => t.team_id === currentSelectedTeamId) || DEMO_RESCUE_TEAMS[0];

  // Human confirmation prompt
  const isConfirmed = window.confirm(
    `Assign ${teamObj.name} to ${targetAssignmentIncidentId} with an estimated arrival of ${etaVal} minutes?`
  );
  if (!isConfirmed) return;

  const confirmBtn = document.getElementById('btn-confirm-assignment');
  if (confirmBtn) {
    confirmBtn.disabled = true;
    confirmBtn.innerHTML = '<span>⏳ Dispatching...</span>';
  }

  try {
    const res = await fetch(`/api/incidents/${targetAssignmentIncidentId}/assign`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json'
      },
      body: JSON.stringify({
        team_id: currentSelectedTeamId,
        estimated_arrival_minutes: etaVal
      })
    });

    const data = await res.json();
    if (!res.ok) {
      alert(`Assignment failed: ${data.error || 'Unknown error'}`);
      if (confirmBtn) {
        confirmBtn.disabled = false;
        confirmBtn.innerHTML = '<span>Confirm Team Assignment</span>';
      }
      return;
    }

    // Update local cache
    const updated = data.incident;
    const idx = allIncidents.findIndex(i => i.incident_id === targetAssignmentIncidentId);
    if (idx !== -1 && updated) {
      allIncidents[idx] = updated;
    }

    closeAssignModal();

    // Re-render UI immediately
    updateSummaryMetrics(allIncidents);
    updateCriticalBanner(allIncidents);
    applyFiltersAndRender();

    // If modal is open for this incident, refresh modal view
    const detailModal = document.getElementById('modal-backdrop');
    if (detailModal && detailModal.style.display === 'flex') {
      const currentModalId = document.getElementById('modal-inc-id')?.textContent;
      if (currentModalId === updated.incident_id) {
        openIncidentModal(updated.incident_id);
      }
    }
  } catch (err) {
    console.error('Error assigning team:', err);
    alert(`Network error while assigning team: ${err.message}`);
    if (confirmBtn) {
      confirmBtn.disabled = false;
      confirmBtn.innerHTML = '<span>Confirm Team Assignment</span>';
    }
  }
}

// ---------------- Start Rescue Workflow (STEP 17) ---------------- //

let targetStartRescueIncidentId = null;

function openStartRescueModal(incidentId) {
  const inc = allIncidents.find(i => i.incident_id === incidentId);
  if (!inc) return;

  targetStartRescueIncidentId = incidentId;

  const incIdEl = document.getElementById('start-rescue-modal-inc-id');
  if (incIdEl) incIdEl.textContent = inc.incident_id;

  const pCode = (inc.priority?.priority || 'P1').toUpperCase();
  const pLabel = inc.priority?.priority_label || 'IMMEDIATE';
  const prioEl = document.getElementById('start-rescue-summary-priority');
  if (prioEl) prioEl.textContent = `${pCode} — ${pLabel}`;

  const rLevel = (inc.risk?.risk_level || 'CRITICAL').toUpperCase();
  const riskEl = document.getElementById('start-rescue-summary-risk');
  if (riskEl) riskEl.textContent = `${rLevel} (${inc.risk?.risk_score ?? '--'})`;

  const teamEl = document.getElementById('start-rescue-summary-team');
  if (teamEl) teamEl.textContent = `${inc.assigned_team_name || 'Ground Response'} (${inc.assigned_team_type || 'GROUND_RESPONSE'})`;

  const etaEl = document.getElementById('start-rescue-summary-eta');
  if (etaEl) etaEl.textContent = `~${inc.estimated_arrival_minutes || 10} minutes`;

  const modal = document.getElementById('start-rescue-modal-backdrop');
  if (modal) modal.style.display = 'flex';
}

function closeStartRescueModal() {
  const modal = document.getElementById('start-rescue-modal-backdrop');
  if (modal) modal.style.display = 'none';
  targetStartRescueIncidentId = null;
}

async function confirmStartRescueSubmit() {
  if (!targetStartRescueIncidentId) return;

  const confirmBtn = document.getElementById('btn-confirm-start-rescue');
  if (confirmBtn) {
    confirmBtn.disabled = true;
    confirmBtn.innerHTML = '<span>⏳ Starting Rescue...</span>';
  }

  try {
    const res = await fetch(`/api/incidents/${targetStartRescueIncidentId}/start-rescue`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json'
      }
    });

    const data = await res.json();
    if (!res.ok) {
      alert(`Start rescue failed: ${data.error || 'Unknown error'}`);
      if (confirmBtn) {
        confirmBtn.disabled = false;
        confirmBtn.innerHTML = '<span>Start Rescue</span>';
      }
      return;
    }

    // Update local cache
    const updated = data.incident;
    const idx = allIncidents.findIndex(i => i.incident_id === targetStartRescueIncidentId);
    if (idx !== -1 && updated) {
      allIncidents[idx] = updated;
    }

    closeStartRescueModal();

    // Re-render UI immediately without reloading page
    updateSummaryMetrics(allIncidents);
    updateCriticalBanner(allIncidents);
    applyFiltersAndRender();

    // If modal is open for this incident, refresh modal view
    const detailModal = document.getElementById('modal-backdrop');
    if (detailModal && detailModal.style.display === 'flex') {
      const currentModalId = document.getElementById('modal-inc-id')?.textContent;
      if (currentModalId === updated.incident_id) {
        openIncidentModal(updated.incident_id);
      }
    }
  } catch (err) {
    console.error('Error starting rescue operation:', err);
    alert(`Network error while starting rescue: ${err.message}`);
    if (confirmBtn) {
      confirmBtn.disabled = false;
      confirmBtn.innerHTML = '<span>Start Rescue</span>';
    }
  }
}

// Helper: Format class names nicely
function formatClassName(raw) {
  if (raw === 'potential_survivor') return 'Potential Survivor';
  if (raw === 'fire') return 'Fire';
  if (raw === 'smoke') return 'Smoke';
  return raw || 'Unknown';
}

// ---------------- Detailed Incident Modal ---------------- //

function setupModalListeners() {
  const closeBtn = document.getElementById('modal-close-btn');
  const backdrop = document.getElementById('modal-backdrop');
  const assignBackdrop = document.getElementById('assign-modal-backdrop');
  const startRescueBackdrop = document.getElementById('start-rescue-modal-backdrop');

  if (closeBtn) closeBtn.addEventListener('click', closeModal);
  if (backdrop) backdrop.addEventListener('click', closeModal);
  if (assignBackdrop) assignBackdrop.addEventListener('click', closeAssignModal);
  if (startRescueBackdrop) startRescueBackdrop.addEventListener('click', closeStartRescueModal);

  document.addEventListener('keydown', (e) => {
    if (e.key === 'Escape') {
      closeModal();
      closeAssignModal();
      closeStartRescueModal();
    }
  });
}

function openIncidentModal(incidentId) {
  const inc = allIncidents.find(i => i.incident_id === incidentId);
  if (!inc) return;

  const modal = document.getElementById('modal-backdrop');
  if (!modal) return;

  const st = (inc.status || 'NEW').toUpperCase();

  // Header
  document.getElementById('modal-inc-id').textContent = inc.incident_id;
  document.getElementById('modal-status-badge').textContent = st === 'RESCUE_IN_PROGRESS' ? 'RESCUE IN PROGRESS' : st;
  document.getElementById('modal-status-badge').className = `status-pill status-${st.toLowerCase()}`;

  const pCode = (inc.priority?.priority || 'P4').toUpperCase();
  const pLabel = inc.priority?.priority_label || 'LOW';
  const rLevel = (inc.risk?.risk_level || 'LOW').toUpperCase();

  const pBadge = document.getElementById('modal-priority-badge');
  pBadge.textContent = `${pCode} — ${pLabel}`;
  pBadge.className = `priority-pill priority-${pCode.toLowerCase()}`;

  const rBadge = document.getElementById('modal-risk-badge');
  rBadge.textContent = rLevel;
  rBadge.className = `risk-pill risk-${rLevel.toLowerCase()}`;

  // Metrics
  document.getElementById('modal-priority-score').textContent = `${inc.priority?.priority_score ?? '--'} / 100`;
  document.getElementById('modal-risk-score').textContent = `${inc.risk?.risk_score ?? '--'} / 100`;
  document.getElementById('modal-obs-count').textContent = inc.observation_count ?? 1;
  document.getElementById('modal-loc-source').textContent = (inc.location_source || 'SIMULATED GPS').toUpperCase();
  const modalInputSrc = document.getElementById('modal-input-source');
  if (modalInputSrc) {
    modalInputSrc.textContent = inc.input_source === 'uploaded_simulated_drone' ? 'SIMULATED DRONE CAPTURE' : 'LIVE CAMERA STREAM';
  }
  const modalSrcFile = document.getElementById('modal-source-filename');
  if (modalSrcFile) {
    modalSrcFile.textContent = inc.source_filename || (inc.input_source === 'uploaded_simulated_drone' ? 'uploaded_image.jpg' : 'Live Camera Frame');
  }

  // Detections
  const detList = document.getElementById('modal-detections-list');
  const rawDets = inc.detection?.detections || [];
  if (rawDets.length > 0) {
    detList.innerHTML = rawDets.map(d => `
      <div class="modal-det-item">
        <div class="det-name-col">
          <strong>${formatClassName(d.class)}</strong>
          <span class="mono" style="font-size:11px; color:#94a3b8;">bbox: [${(d.bbox || []).join(', ')}]</span>
        </div>
        <div class="det-conf-col">
          <span class="conf-percentage">${Math.round((d.conf || 0) * 100)}%</span>
        </div>
      </div>
    `).join('');
  } else {
    detList.innerHTML = '<div class="text-muted">No raw detection coordinates recorded.</div>';
  }

  // Location & Telemetry
  document.getElementById('modal-lat').textContent = inc.location?.latitude?.toFixed(6) ?? '--';
  document.getElementById('modal-lon').textContent = inc.location?.longitude?.toFixed(6) ?? '--';
  document.getElementById('modal-alt').textContent = `${inc.location?.altitude?.toFixed(1) ?? '--'} m`;

  const telem = inc.telemetry || {};
  document.getElementById('modal-speed').textContent = `${telem.speed ?? '--'} m/s`;
  document.getElementById('modal-heading').textContent = `${telem.heading ?? '--'}°`;
  document.getElementById('modal-imu').textContent = `Roll: ${telem.roll ?? '--'}°, Pitch: ${telem.pitch ?? '--'}°, Yaw: ${telem.yaw ?? '--'}°`;

  // Timestamps & Acknowledgment Audit
  document.getElementById('modal-first-seen').textContent = inc.first_seen || inc.timestamp || '--';
  document.getElementById('modal-last-seen').textContent = inc.last_seen || inc.timestamp || '--';

  const isAck = st === 'ACKNOWLEDGED' || st === 'ASSIGNED' || st === 'RESCUE_IN_PROGRESS';
  const ackByEl = document.getElementById('modal-ack-by');
  const ackAtEl = document.getElementById('modal-ack-at');
  if (ackByEl) {
    ackByEl.textContent = isAck ? (inc.acknowledged_by || 'rescuer') : 'Awaiting coordinator';
    ackByEl.style.color = isAck ? '#00e673' : '#facc15';
  }
  if (ackAtEl) {
    ackAtEl.textContent = isAck ? (inc.acknowledged_at || '--') : 'Pending review';
    ackAtEl.style.color = isAck ? '#00e673' : '#94a3b8';
  }

  // Team Assignment & Rescue Operation Dispatch Details (STEP 16 & 17)
  const isAssignedOrStarted = st === 'ASSIGNED' || st === 'RESCUE_IN_PROGRESS';
  const isInProgress = st === 'RESCUE_IN_PROGRESS';

  const teamEl = document.getElementById('modal-assigned-team');
  const typeEl = document.getElementById('modal-assigned-type');
  const etaEl = document.getElementById('modal-assigned-eta');
  const byTimeEl = document.getElementById('modal-assigned-by-time');
  const rescueByEl = document.getElementById('modal-rescue-started-by');
  const rescueAtEl = document.getElementById('modal-rescue-started-at');

  if (teamEl) {
    teamEl.textContent = isAssignedOrStarted ? (inc.assigned_team_name || 'Ground Response') : 'None (Unassigned)';
    teamEl.style.color = isAssignedOrStarted ? '#60a5fa' : '#94a3b8';
  }
  if (typeEl) {
    typeEl.textContent = isAssignedOrStarted ? (inc.assigned_team_type || 'GROUND_RESPONSE') : '--';
  }
  if (etaEl) {
    etaEl.textContent = isAssignedOrStarted && inc.estimated_arrival_minutes ? `~${inc.estimated_arrival_minutes} minutes (Estimated)` : '--';
    etaEl.style.color = isAssignedOrStarted ? '#fbbf24' : '#94a3b8';
  }
  if (byTimeEl) {
    byTimeEl.textContent = isAssignedOrStarted && inc.assigned_by ? `${inc.assigned_by} (${inc.assigned_at || '--'})` : '--';
  }
  if (rescueByEl) {
    rescueByEl.textContent = isInProgress && inc.rescue_started_by ? inc.rescue_started_by : '--';
    rescueByEl.style.color = isInProgress ? '#fb923c' : '#94a3b8';
  }
  if (rescueAtEl) {
    rescueAtEl.textContent = isInProgress && inc.rescue_started_at ? inc.rescue_started_at : '--';
    rescueAtEl.style.color = isInProgress ? '#fb923c' : '#94a3b8';
  }

  // Analysis & Reasons
  document.getElementById('modal-priority-reason').textContent = inc.priority?.priority_reason || 'No dispatch justification provided.';
  document.getElementById('modal-risk-reason').textContent = inc.risk?.risk_reason || 'No risk factor analysis available.';

  // Show modal
  modal.style.display = 'flex';
}

function closeModal() {
  const modal = document.getElementById('modal-backdrop');
  if (modal) modal.style.display = 'none';
}
