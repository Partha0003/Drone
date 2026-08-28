const els = {
  badge:          document.getElementById('system-badge'),
  badgeText:      document.getElementById('system-status-text'),
  statusCard:     document.getElementById('status-card'),
  iconWrap:       document.getElementById('status-icon-wrap'),
  iconClear:      document.getElementById('icon-clear'),
  iconSurvivor:   document.getElementById('icon-survivor'),
  iconFire:       document.getElementById('icon-fire'),
  iconSmoke:      document.getElementById('icon-smoke'),
  statusLabel:    document.getElementById('status-label'),
  statusSub:      document.getElementById('status-sub'),
  detList:        document.getElementById('det-list'),
  countSurvivors: document.getElementById('count-survivors'),
  countFire:      document.getElementById('count-fire'),
  countSmoke:     document.getElementById('count-smoke'),
  subSurvivors:   document.getElementById('sub-survivors'),
  subFire:        document.getElementById('sub-fire'),
  subSmoke:       document.getElementById('sub-smoke'),
  fpsDisplay:     document.getElementById('fps-display'),
  feedTime:       document.getElementById('feed-time'),
  alertOverlay:   document.getElementById('alert-overlay'),
  alertBanner:    document.getElementById('alert-banner'),
  alertText:      document.getElementById('alert-text'),
  previewWrap:    document.getElementById('sample-preview-wrap'),
  previewImg:     document.getElementById('sample-preview-img'),
  testStatusMsg:  document.getElementById('test-status-msg'),
  telemGps:       document.getElementById('telem-gps'),
  telemAlt:       document.getElementById('telem-alt'),
  telemSpeed:     document.getElementById('telem-speed'),
  telemHeading:   document.getElementById('telem-heading'),
  telemImu:       document.getElementById('telem-imu'),
  telemSource:    document.getElementById('telemetry-source'),
  mapDronePos:    document.getElementById('map-drone-pos'),
  mapDroneAlt:    document.getElementById('map-drone-alt'),
  riskBadge:      document.getElementById('risk-badge'),
  riskScore:      document.getElementById('risk-score'),
  riskMeterFill:  document.getElementById('risk-meter-fill'),
  riskReason:     document.getElementById('risk-reason'),
  riskFactorsChips: document.getElementById('risk-factors-chips'),
  priorityBadge:  document.getElementById('priority-badge'),
  priorityTier:   document.getElementById('priority-tier'),
  priorityScore:  document.getElementById('priority-score'),
  priorityActionLabel: document.getElementById('priority-action-label'),
  priorityMeterFill: document.getElementById('priority-meter-fill'),
  priorityReason: document.getElementById('priority-reason'),
  incidentCountBadge: document.getElementById('incident-count-badge'),
  incidentsList: document.getElementById('incidents-list'),
};

let isPreviewMode = false;

function setStatus(status, dets = []) {
  const isSurvivorOnly = status === 'survivor';
  const isFireState    = status === 'fire';
  const isSmokeState   = status === 'smoke';
  const isCritical     = status === 'hazard_near_survivor';
  const isClear        = status === 'clear' || status === 'monitoring';

  // Header badge
  let badgeClass = 'header-badge';
  let badgeLabel = 'Monitoring';

  if (isCritical) {
    badgeClass += ' critical';
    badgeLabel = 'SURVIVOR NEAR HAZARD';
  } else if (isSurvivorOnly) {
    badgeClass += ' survivor';
    badgeLabel = 'Potential Survivor Detected';
  } else if (isFireState) {
    badgeClass += ' fire';
    badgeLabel = 'Fire Threat Detected';
  } else if (isSmokeState) {
    badgeClass += ' smoke';
    badgeLabel = 'Smoke Presence';
  }

  els.badge.className = badgeClass;
  els.badgeText.textContent = badgeLabel;

  // Status card theme
  let cardClass = 'card status-card';
  let iconClass = 'status-icon-wrap';
  if (isCritical) {
    cardClass += ' critical';
    iconClass += ' critical';
  } else if (isSurvivorOnly) {
    cardClass += ' survivor';
    iconClass += ' survivor';
  } else if (isFireState) {
    cardClass += ' fire';
    iconClass += ' fire';
  } else if (isSmokeState) {
    cardClass += ' smoke';
    iconClass += ' smoke';
  }

  els.statusCard.className = cardClass;
  els.iconWrap.className   = iconClass;

  // Status icons
  els.iconClear.style.display    = isClear        ? 'block' : 'none';
  els.iconSurvivor.style.display = (isSurvivorOnly || isCritical) ? 'block' : 'none';
  els.iconFire.style.display     = (isFireState && !isCritical)   ? 'block' : 'none';
  els.iconSmoke.style.display    = (isSmokeState && !isCritical)  ? 'block' : 'none';

  // Status text
  if (isCritical) {
    els.statusLabel.className = 'status-label critical';
    els.statusLabel.textContent = 'CRITICAL: Survivor Near Hazard';
    els.statusSub.textContent = 'High priority: Potential survivor in vicinity of active fire/smoke';
  } else if (isSurvivorOnly) {
    els.statusLabel.className = 'status-label survivor';
    els.statusLabel.textContent = 'Potential Survivor Detected';
    els.statusSub.textContent = 'Human presence detected via on-device AI';
  } else if (isFireState) {
    els.statusLabel.className = 'status-label fire';
    els.statusLabel.textContent = 'Fire Threat Detected';
    els.statusSub.textContent = 'Active wildfire combustion detected';
  } else if (isSmokeState) {
    els.statusLabel.className = 'status-label smoke';
    els.statusLabel.textContent = 'Smoke Hazard Detected';
    els.statusSub.textContent = 'Atmospheric smoke plume detected';
  } else {
    els.statusLabel.className = 'status-label';
    els.statusLabel.textContent = 'All Clear';
    els.statusSub.textContent = 'No threats or survivors detected';
  }

  // Alert overlay on video feed
  if (isCritical) {
    els.alertOverlay.classList.add('visible');
    els.alertBanner.className = 'alert-banner critical-alert';
    els.alertText.textContent = 'CRITICAL: SURVIVOR & HAZARD DETECTED';
  } else if (isSurvivorOnly) {
    els.alertOverlay.classList.add('visible');
    els.alertBanner.className = 'alert-banner survivor-alert';
    els.alertText.textContent = 'POTENTIAL SURVIVOR DETECTED';
  } else if (isFireState) {
    els.alertOverlay.classList.add('visible');
    els.alertBanner.className = 'alert-banner fire-alert';
    els.alertText.textContent = 'FIRE DETECTED';
  } else if (isSmokeState) {
    els.alertOverlay.classList.add('visible');
    els.alertBanner.className = 'alert-banner smoke-alert';
    els.alertText.textContent = 'SMOKE DETECTED';
  } else {
    els.alertOverlay.classList.remove('visible');
  }
}

function renderDetections(dets) {
  if (!dets || dets.length === 0) {
    els.detList.innerHTML = '<li class="det-empty">No active detections (conf ≥ 50%)</li>';
    return;
  }

  els.detList.innerHTML = dets.map(d => {
    const isSurvivor = d.class === 'potential_survivor';
    const isFire = d.class === 'fire';
    const isSmoke = d.class === 'smoke';

    const displayName = isSurvivor
      ? 'POTENTIAL SURVIVOR'
      : isFire ? 'FIRE' : 'SMOKE';

    const icon = isSurvivor ? '👤' : isFire ? '🔥' : '💨';
    const badgeClass = isSurvivor ? 'survivor' : isFire ? 'fire' : 'smoke';

    return `
      <li class="det-item ${badgeClass}">
        <div class="det-left">
          <span class="det-icon">${icon}</span>
          <span class="det-name">${displayName}</span>
        </div>
        <span class="det-conf">${Math.round(d.conf * 100)}% conf</span>
      </li>
    `;
  }).join('');
}

function updateClock() {
  const now = new Date();
  els.feedTime.textContent = now.toLocaleTimeString('en-US', { hour12: false });
}

function updateTelemetry(telem) {
  if (!telem) return;
  if (els.telemGps && telem.gps) {
    els.telemGps.textContent = `${telem.gps.latitude.toFixed(4)}, ${telem.gps.longitude.toFixed(4)}`;
  }
  if (els.telemAlt && telem.gps) {
    els.telemAlt.textContent = `${telem.gps.altitude.toFixed(1)} m`;
  }
  if (els.telemSpeed && telem.motion) {
    els.telemSpeed.textContent = `${telem.motion.speed.toFixed(1)} m/s`;
  }
  if (els.telemHeading && telem.motion) {
    els.telemHeading.textContent = `${Math.round(telem.motion.heading)}°`;
  }
  if (els.telemImu && telem.imu) {
    els.telemImu.textContent = `${Math.round(telem.imu.roll)}° / ${Math.round(telem.imu.pitch)}° / ${Math.round(telem.imu.yaw)}°`;
  }
  if (els.telemSource && telem.source) {
    els.telemSource.textContent = telem.source.toUpperCase();
  }
}

// ---------------- Leaflet Mission Map (STEP 8) ---------------- //
let missionMap = null;
let droneMarker = null;
const incidentMarkers = {}; // id -> L.marker
let currentDroneCoords = [13.0827, 80.2707];

function initMissionMap(initialLat = 13.0827, initialLon = 80.2707) {
  const mapContainer = document.getElementById('mission-map');
  if (!mapContainer || missionMap) return;

  currentDroneCoords = [initialLat, initialLon];

  missionMap = L.map('mission-map', {
    zoomControl: true,
    attributionControl: false
  }).setView(currentDroneCoords, 16);

  // OpenStreetMap tile layer
  L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png', {
    maxZoom: 19
  }).addTo(missionMap);

  // Drone marker (pulsing blue radar pin)
  const droneIcon = L.divIcon({
    className: 'custom-drone-icon-wrap',
    html: `
      <div class="drone-pin-marker">
        <div class="drone-pulse-ring"></div>
        <div class="drone-core-dot">🛸</div>
      </div>
    `,
    iconSize: [36, 36],
    iconAnchor: [18, 18]
  });

  droneMarker = L.marker(currentDroneCoords, { icon: droneIcon, zIndexOffset: 1000 }).addTo(missionMap);
  droneMarker.bindPopup(`
    <div class="map-popup drone-popup">
      <div class="popup-title">🔵 DRONE PLATFORM</div>
      <div class="popup-row"><span>Position:</span> <strong>${initialLat.toFixed(4)}° N, ${initialLon.toFixed(4)}° E</strong></div>
      <div class="popup-row"><span>Altitude:</span> 120.0 m AGL</div>
      <div class="popup-note">Location Mode: Simulated GPS Reference</div>
    </div>
  `);

  setTimeout(() => {
    if (missionMap) missionMap.invalidateSize();
  }, 400);
}

function updateDronePosition(gps, motion) {
  if (!gps) return;

  const lat = gps.latitude;
  const lon = gps.longitude;
  const alt = gps.altitude;
  currentDroneCoords = [lat, lon];

  if (!missionMap) {
    initMissionMap(lat, lon);
  }

  if (droneMarker) {
    droneMarker.setLatLng(currentDroneCoords);

    const heading = motion ? Math.round(motion.heading) : '--';
    const speed = motion ? motion.speed.toFixed(1) : '--';

    droneMarker.setPopupContent(`
      <div class="map-popup drone-popup">
        <div class="popup-title">🔵 DRONE PLATFORM</div>
        <div class="popup-row"><span>Location:</span> <strong>${lat.toFixed(4)}, ${lon.toFixed(4)}</strong></div>
        <div class="popup-row"><span>Altitude:</span> <strong>${alt.toFixed(1)} m</strong></div>
        <div class="popup-row"><span>Source:</span> <strong>Simulated GPS</strong></div>
        <div class="popup-row"><span>Speed:</span> ${speed} m/s | <span>Heading:</span> ${heading}°</div>
        <div class="popup-note">Current Mission Position (Drone Reference)</div>
      </div>
    `);
  }

  if (els.mapDronePos) {
    els.mapDronePos.textContent = `${lat.toFixed(4)}° N, ${lon.toFixed(4)}° E`;
  }
  if (els.mapDroneAlt) {
    els.mapDroneAlt.textContent = `${alt.toFixed(1)} m`;
  }
}

function updateIncidentMarkers(incidents) {
  if (!missionMap || !Array.isArray(incidents)) return;

  const incomingIds = new Set();

  incidents.forEach(inc => {
    incomingIds.add(inc.id);
    const loc = inc.location || {};
    const lat = loc.latitude;
    const lon = loc.longitude;
    const alt = loc.altitude;
    const cls = inc.class;
    const conf = Math.round((inc.conf || 0) * 100);

    let symbol = '⚠️';
    let pinClass = 'fire-pin';
    let dispName = 'HAZARD';

    if (cls === 'potential_survivor') {
      symbol = '👤';
      pinClass = 'survivor-pin';
      dispName = 'POTENTIAL SURVIVOR';
    } else if (cls === 'fire') {
      symbol = '🔥';
      pinClass = 'fire-pin';
      dispName = 'WILDFIRE COMBUSTION';
    } else if (cls === 'smoke') {
      symbol = '💨';
      pinClass = 'smoke-pin';
      dispName = 'SMOKE PLUME';
    }

    const pTier = inc.priority || 'P3';
    const pLabel = inc.priority_label || 'NORMAL';

    const popupHtml = `
      <div class="map-popup ${pinClass}">
        <div class="popup-header-row">
          <span class="popup-inc-id">${inc.id || 'INC'}</span>
          <span class="popup-priority-badge ${pTier.toLowerCase()}">${pTier} — ${pLabel}</span>
        </div>
        <div class="popup-title">${symbol} ${dispName}</div>
        <div class="popup-row"><span>Confidence:</span> <strong>${conf}%</strong></div>
        <div class="popup-row"><span>Location:</span> <strong>${lat.toFixed(4)}, ${lon.toFixed(4)}</strong></div>
        <div class="popup-row"><span>Altitude:</span> <strong>${alt ? alt.toFixed(1) + ' m' : '--'}</strong></div>
        <div class="popup-row"><span>Source:</span> <strong>Simulated GPS</strong></div>
        <div class="popup-row"><span>Observations:</span> ${inc.count || 1} frame(s)</div>
        <div class="popup-note">Approximate Detection Location (Drone GPS Reference)</div>
      </div>
    `;

    if (incidentMarkers[inc.id]) {
      // Update existing marker (no duplicate markers created)
      incidentMarkers[inc.id].setLatLng([lat, lon]);
      incidentMarkers[inc.id].setPopupContent(popupHtml);
    } else {
      // Create new marker
      const icon = L.divIcon({
        className: 'custom-incident-icon-wrap',
        html: `<div class="marker-map-pin ${pinClass}">${symbol}</div>`,
        iconSize: [32, 32],
        iconAnchor: [16, 16]
      });

      const marker = L.marker([lat, lon], { icon: icon }).addTo(missionMap);
      marker.bindPopup(popupHtml);
      incidentMarkers[inc.id] = marker;
    }
  });

  // Remove markers no longer in active incidents
  for (const id in incidentMarkers) {
    if (!incomingIds.has(id)) {
      missionMap.removeLayer(incidentMarkers[id]);
      delete incidentMarkers[id];
    }
  }
}

function centerMapOnDrone() {
  if (missionMap && currentDroneCoords) {
    missionMap.panTo(currentDroneCoords, { animate: true, duration: 0.8 });
  }
}

function clearMapIncidents() {
  if (missionMap) {
    for (const id in incidentMarkers) {
      missionMap.removeLayer(incidentMarkers[id]);
      delete incidentMarkers[id];
    }
  }
}

// ---------------- Polling & Event Handlers ---------------- //

// ---------------- Risk Assessment Engine (STEP 9) ---------------- //
function updateRiskAssessment(risk) {
  if (!risk) return;

  const level = (risk.risk_level || 'LOW').toUpperCase();
  const score = Math.max(0, Math.min(100, risk.risk_score || 0));
  const reason = risk.risk_reason || 'No active detections.';
  const factors = risk.factors || [];

  // Update Badge
  if (els.riskBadge) {
    els.riskBadge.textContent = level;
    els.riskBadge.className = `risk-level-badge risk-${level.toLowerCase()}`;
  }

  // Update Score
  if (els.riskScore) {
    els.riskScore.textContent = score;
  }

  // Update Meter Bar
  if (els.riskMeterFill) {
    els.riskMeterFill.style.width = `${score}%`;
    let fillColor = '#38bdf8'; // LOW
    if (level === 'MEDIUM') fillColor = '#f59e0b';
    else if (level === 'HIGH') fillColor = '#ea580c';
    else if (level === 'CRITICAL') fillColor = '#ef4444';
    els.riskMeterFill.style.background = fillColor;
  }

  // Update Reason
  if (els.riskReason) {
    els.riskReason.textContent = reason;
  }

  // Update Factors Chips
  if (els.riskFactorsChips) {
    if (!factors || factors.length === 0) {
      els.riskFactorsChips.innerHTML = '<span class="factor-chip none">None</span>';
    } else {
      els.riskFactorsChips.innerHTML = factors.map(f => {
        if (f === 'potential_survivor') {
          return '<span class="factor-chip survivor">👤 Potential Survivor</span>';
        } else if (f === 'fire') {
          return '<span class="factor-chip fire">🔥 Fire</span>';
        } else if (f === 'smoke') {
          return '<span class="factor-chip smoke">💨 Smoke</span>';
        }
        return `<span class="factor-chip">${f}</span>`;
      }).join('');
    }
  }
}

// ---------------- Priority Engine (STEP 10) ---------------- //
function updatePriorityTriage(priority) {
  if (!priority) return;

  const p = (priority.priority || 'P4').toUpperCase();
  const label = (priority.priority_label || 'LOW').toUpperCase();
  const score = Math.max(0, Math.min(100, priority.priority_score || 0));
  const reason = priority.priority_reason || 'No active detections.';

  if (els.priorityBadge) {
    els.priorityBadge.textContent = `${p} — ${label}`;
    els.priorityBadge.className = `priority-badge ${p.toLowerCase()}`;
  }

  if (els.priorityTier) {
    els.priorityTier.textContent = p;
    els.priorityTier.className = `priority-tier-val tier-${p.toLowerCase()}`;
  }

  if (els.priorityScore) {
    els.priorityScore.textContent = `${score} / 100`;
  }

  if (els.priorityActionLabel) {
    let actionText = 'ROUTINE MONITORING';
    if (p === 'P1') actionText = '🚨 IMMEDIATE ACTION REQUIRED';
    else if (p === 'P2') actionText = '⚡ HIGH PRIORITY DISPATCH';
    else if (p === 'P3') actionText = '📋 NORMAL RESPONSE SCHEDULE';
    els.priorityActionLabel.textContent = actionText;
  }

  if (els.priorityMeterFill) {
    els.priorityMeterFill.style.width = `${score}%`;
    let fillColor = '#38bdf8'; // P4
    if (p === 'P3') fillColor = '#f59e0b';
    else if (p === 'P2') fillColor = '#ea580c';
    else if (p === 'P1') fillColor = '#ef4444';
    els.priorityMeterFill.style.background = fillColor;
  }

  if (els.priorityReason) {
    els.priorityReason.textContent = reason;
  }
}

function updateIncidentRegistry(packets) {
  if (!els.incidentsList) return;

  if (!packets || packets.length === 0) {
    els.incidentsList.innerHTML = '<div class="incident-item-empty">No active incidents in registry</div>';
    if (els.incidentCountBadge) els.incidentCountBadge.textContent = '0 REGISTERED';
    return;
  }

  if (els.incidentCountBadge) {
    els.incidentCountBadge.textContent = `${packets.length} REGISTERED`;
  }

  // Sort descending by priority tier (P1 > P2 > P3 > P4) and score
  const tierWeight = { 'P1': 4, 'P2': 3, 'P3': 2, 'P4': 1 };
  const sorted = [...packets].sort((a, b) => {
    const pA = a.priority ? a.priority.priority : 'P4';
    const pB = b.priority ? b.priority.priority : 'P4';
    const wA = tierWeight[pA] || 0;
    const wB = tierWeight[pB] || 0;
    if (wA !== wB) return wB - wA;
    const sA = a.priority ? (a.priority.priority_score || 0) : 0;
    const sB = b.priority ? (b.priority.priority_score || 0) : 0;
    return sB - sA;
  });

  els.incidentsList.innerHTML = sorted.map(inc => {
    const incId = inc.incident_id || 'INC-???';
    const prio = inc.priority ? inc.priority.priority : 'P4';
    const prioLabel = inc.priority ? inc.priority.priority_label : 'LOW';
    const riskLevel = inc.risk ? inc.risk.risk_level : 'LOW';
    const classes = (inc.detection && inc.detection.classes) ? inc.detection.classes : [];
    const lat = inc.location ? inc.location.latitude.toFixed(4) : '--';
    const lon = inc.location ? inc.location.longitude.toFixed(4) : '--';
    const alt = inc.location ? (inc.location.altitude !== undefined ? inc.location.altitude.toFixed(1) : '120.0') : '120.0';
    const reason = (inc.priority && inc.priority.priority_reason) || (inc.risk && inc.risk.risk_reason) || 'Active incident packet';
    const status = inc.status || 'NEW';
    const obs = inc.observation_count || 1;
    const timeSeen = inc.last_seen || inc.timestamp || '--:--:--';

    const classTags = classes.map(c => {
      let icon = '⚠️';
      let label = c;
      if (c === 'potential_survivor') { icon = '👤'; label = 'Potential Survivor'; }
      else if (c === 'fire') { icon = '🔥'; label = 'Fire'; }
      else if (c === 'smoke') { icon = '💨'; label = 'Smoke'; }
      return `<span class="incident-class-pill ${c.replace('potential_', '')}">${icon} ${label}</span>`;
    }).join('');

    return `
      <div class="incident-card-item prio-border-${prio.toLowerCase()}">
        <div class="incident-card-top">
          <div class="incident-id-badge">${incId}</div>
          <div class="incident-prio-pill prio-${prio.toLowerCase()}">${prio} — ${prioLabel}</div>
          <div class="incident-risk-pill risk-${riskLevel.toLowerCase()}">${riskLevel}</div>
        </div>
        <div class="incident-classes-row">
          ${classTags}
        </div>
        <div class="incident-summary-text">${reason}</div>
        <div class="incident-card-meta">
          <span class="incident-coord-text mono">📍 ${lat}, ${lon} (${alt}m)</span>
          <span class="incident-status-pill status-${status.toLowerCase()}">${status}</span>
          <span class="incident-obs-text mono">${timeSeen} (${obs} obs)</span>
        </div>
      </div>
    `;
  }).join('');
}

async function poll() {
  try {
    const res = await fetch('/api/state');
    const data = await res.json();

    // Telemetry updates in all modes
    updateTelemetry(data.telemetry);

    // Map & drone position tracking
    if (data.telemetry && data.telemetry.gps) {
      updateDronePosition(data.telemetry.gps, data.telemetry.motion);
    }

    // Update map incident markers (deduplicated)
    if (data.incidents) {
      updateIncidentMarkers(data.incidents);
    }

    // Update Incident Packets / Active Incidents list (STEP 11)
    if (data.incident_packets) {
      updateIncidentRegistry(data.incident_packets);
    }

    if (isPreviewMode) return; // don't override test preview with live camera state

    // Update Risk Assessment (STEP 9)
    if (data.risk) {
      updateRiskAssessment(data.risk);
    }

    // Update Priority Triage (STEP 10)
    if (data.priority) {
      updatePriorityTriage(data.priority);
    }

    setStatus(data.status, data.detections);
    renderDetections(data.detections);

    els.countSurvivors.textContent = data.survivor_count.toLocaleString();
    els.countFire.textContent      = data.fire_count.toLocaleString();
    els.countSmoke.textContent     = data.smoke_count.toLocaleString();

    els.subSurvivors.textContent   = `${data.current_survivors || 0} in view`;
    els.subFire.textContent        = `${data.current_fire || 0} in view`;
    els.subSmoke.textContent       = `${data.current_smoke || 0} in view`;

    els.fpsDisplay.textContent     = `${data.fps} fps`;
  } catch (e) {
    // silently skip network hiccup
  }
}

// Quick Sample Testing Functions
async function runSampleTest(sampleName) {
  els.testStatusMsg.textContent = `Processing ${sampleName} on CPU...`;
  try {
    const res = await fetch(`/api/test_sample/${sampleName}`);
    const data = await res.json();

    if (data.error) {
      els.testStatusMsg.textContent = `Error: ${data.error}`;
      return;
    }

    // Display annotated base64 image in preview overlay
    els.previewImg.src = data.image_b64;
    els.previewWrap.style.display = 'block';
    isPreviewMode = true;

    // Render detections and counts
    renderDetections(data.detections);
    const classes = data.detections.map(d => d.class);
    const n_surv = classes.filter(c => c === 'potential_survivor').length;
    const n_fire = classes.filter(c => c === 'fire').length;
    const n_smoke = classes.filter(c => c === 'smoke').length;

    els.subSurvivors.textContent = `${n_surv} in test`;
    els.subFire.textContent = `${n_fire} in test`;
    els.subSmoke.textContent = `${n_smoke} in test`;

    let status = 'clear';
    if (n_surv > 0 && (n_fire > 0 || n_smoke > 0)) status = 'hazard_near_survivor';
    else if (n_surv > 0) status = 'survivor';
    else if (n_fire > 0) status = 'fire';
    else if (n_smoke > 0) status = 'smoke';

    setStatus(status, data.detections);

    if (data.incident_created && data.incident) {
      const incId = data.incident.incident_id;
      const prio = data.incident.priority?.priority || 'P1';
      const rLevel = data.incident.risk?.risk_level || 'HIGH';
      els.testStatusMsg.innerHTML = `
        <span style="color:#10b981; font-weight:700;">✓ INCIDENT CREATED: ${incId} (${prio} — ${rLevel})</span>
        <span style="color:#94a3b8;"> • AI analysis on CPU (${data.inference_time_ms} ms) • Persisted to SQLite • Available in Rescue Coordinator Dashboard</span>
      `;
    } else {
      els.testStatusMsg.innerHTML = `<span style="color:#cbd5e1;">${data.message || 'No incident created (no detection ≥ 50%)'} (${data.inference_time_ms} ms)</span>`;
    }

    // Update map with new incidents
    if (data.incidents) {
      updateIncidentMarkers(data.incidents);
    }

    // Update Risk Assessment (STEP 9)
    if (data.risk) {
      updateRiskAssessment(data.risk);
    }

    // Update Priority Triage (STEP 10)
    if (data.priority) {
      updatePriorityTriage(data.priority);
    }

    // Update Incident Packets / Active Incidents (STEP 11)
    if (data.incident_packets) {
      updateIncidentRegistry(data.incident_packets);
    }
  } catch (err) {
    els.testStatusMsg.textContent = `Failed to run sample: ${err.message}`;
  }
}

async function handleImageUpload(e) {
  const file = e.target.files[0];
  if (!file) return;

  els.testStatusMsg.textContent = `Uploading and processing ${file.name}...`;
  const formData = new FormData();
  formData.append('image', file);

  try {
    const res = await fetch('/api/upload_image', {
      method: 'POST',
      body: formData
    });
    const data = await res.json();

    if (data.error) {
      els.testStatusMsg.textContent = `Error: ${data.error}`;
      return;
    }

    els.previewImg.src = data.image_b64;
    els.previewWrap.style.display = 'block';
    isPreviewMode = true;

    renderDetections(data.detections);
    const classes = data.detections.map(d => d.class);
    const n_surv = classes.filter(c => c === 'potential_survivor').length;
    const n_fire = classes.filter(c => c === 'fire').length;
    const n_smoke = classes.filter(c => c === 'smoke').length;

    els.subSurvivors.textContent = `${n_surv} in image`;
    els.subFire.textContent = `${n_fire} in image`;
    els.subSmoke.textContent = `${n_smoke} in image`;

    let status = 'clear';
    if (n_surv > 0 && (n_fire > 0 || n_smoke > 0)) status = 'hazard_near_survivor';
    else if (n_surv > 0) status = 'survivor';
    else if (n_fire > 0) status = 'fire';
    else if (n_smoke > 0) status = 'smoke';

    setStatus(status, data.detections);

    if (data.incident_created && data.incident) {
      const incId = data.incident.incident_id;
      const prio = data.incident.priority?.priority || 'P1';
      const rLevel = data.incident.risk?.risk_level || 'HIGH';
      els.testStatusMsg.innerHTML = `
        <span style="color:#10b981; font-weight:700;">✓ INCIDENT CREATED: ${incId} (${prio} — ${rLevel})</span>
        <span style="color:#94a3b8;"> • AI analysis on CPU (${data.inference_time_ms} ms) • Persisted to SQLite • Available in Rescue Coordinator Dashboard</span>
      `;
    } else {
      els.testStatusMsg.innerHTML = `<span style="color:#cbd5e1;">${data.message || 'No incident created (no detection ≥ 50%)'} (${data.inference_time_ms} ms)</span>`;
    }

    // Update map with new incidents
    if (data.incidents) {
      updateIncidentMarkers(data.incidents);
    }

    // Update Risk Assessment (STEP 9)
    if (data.risk) {
      updateRiskAssessment(data.risk);
    }

    // Update Priority Triage (STEP 10)
    if (data.priority) {
      updatePriorityTriage(data.priority);
    }

    // Update Incident Packets / Active Incidents (STEP 11)
    if (data.incident_packets) {
      updateIncidentRegistry(data.incident_packets);
    }
  } catch (err) {
    els.testStatusMsg.textContent = `Upload failed: ${err.message}`;
  }
}

function closeSamplePreview() {
  els.previewWrap.style.display = 'none';
  isPreviewMode = false;
  els.testStatusMsg.textContent = '';
  poll();
}

setInterval(poll, 750);
setInterval(updateClock, 1000);
updateClock();
poll();

