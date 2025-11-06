const API_BASE = "http://127.0.0.1:8000";

function setText(id, value) {
  document.getElementById(id).textContent = value ?? "-";
}

function setRisk(score) {
  const bar = document.querySelector("#riskBar span");
  const riskElement = document.getElementById("risk");
  
  riskElement.textContent = score;
  bar.style.width = `${score}%`;
  
  // Set colors based on risk level
  if (score >= 80) {
    bar.style.backgroundColor = '#ff0000';  // Critical - Red
    riskElement.style.color = '#ff0000';
  } else if (score >= 60) {
    bar.style.backgroundColor = '#ff4444';  // High - Orange-Red
    riskElement.style.color = '#ff4444';
  } else if (score >= 40) {
    bar.style.backgroundColor = '#ffaa44';  // Medium - Orange
    riskElement.style.color = '#ffaa44';
  } else if (score >= 20) {
    bar.style.backgroundColor = '#88ff44';  // Low - Light Green
    riskElement.style.color = '#88ff44';
  } else {
    bar.style.backgroundColor = '#44ff44';  // Safe - Green
    riskElement.style.color = '#44ff44';
  }
}

function setFindings(findings) {
  const ul = document.getElementById("findings");
  ul.innerHTML = "";
  if (!findings || findings.length === 0) {
    const li = document.createElement("li");
    li.textContent = "No issues detected";
    ul.appendChild(li);
    return;
  }
  findings.forEach((f) => {
    const li = document.createElement("li");
    li.textContent = f;
    ul.appendChild(li);
  });
}

async function refresh() {
  const mainCard = document.getElementById('mainCard');
  const cardOverlay = document.getElementById('cardOverlay');
  const networkStatus = document.getElementById('networkStatus');
  const refreshButton = document.getElementById('refresh');
  
  try {
    // Show loading state
    mainCard.classList.add('loading');
    cardOverlay.style.display = 'flex';
    networkStatus.style.display = 'block';
    networkStatus.classList.remove('error', 'warning');
    networkStatus.textContent = 'Scanning WiFi networks...';
    refreshButton.disabled = true;
    
    const res = await fetch(`${API_BASE}/api/status`);
    if (!res.ok) throw new Error("Failed to fetch status");
    const data = await res.json();
    
    // Update main network info
    setText("ssid", data.ssid);
    setText("bssid", data.bssid);
    setText("signal", data.signal !== null ? `${data.signal}%` : "-");
    setText("auth", data.authentication);
    
    // Update risk score and visualization
    setRisk(data.risk_score);
    setFindings(data.findings);
    
    // Update available networks list
    const networkList = document.getElementById("networkList");
    networkList.innerHTML = "";
    
    if (data.available_networks && data.available_networks.length > 0) {
        networkStatus.textContent = `Found ${data.available_networks.length} networks`;
        networkStatus.classList.remove('error', 'warning');
        
        data.available_networks.forEach(network => {
            const li = document.createElement("li");
            li.innerHTML = `
                <span>
                    <strong>${network.ssid || "Hidden Network"}</strong> 
                    (${network.bssid || "Unknown"})
                    - ${network.signal}% Signal
                    - ${network.authentication || "Unknown"} Security
                </span>
            `;
            networkList.appendChild(li);
        });
    } else {
        networkStatus.textContent = 'No WiFi networks found';
        networkStatus.classList.add('warning');
        
        const li = document.createElement("li");
        li.textContent = "No networks found";
        networkList.appendChild(li);
    }
    
    return data;
  } catch (err) {
    console.error(err);
    networkStatus.textContent = 'Error: Failed to scan networks. Make sure the backend is running with admin privileges.';
    networkStatus.classList.add('error');
    throw err;
  } finally {
    // Remove loading state
    mainCard.classList.remove('loading');
    cardOverlay.style.display = 'none';
    refreshButton.disabled = false;
  }
}

async function saveToDb() {
  const status = await refresh();
  if (!status) return;
  try {
    const res = await fetch(`${API_BASE}/api/log`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        ssid: status.ssid,
        bssid: status.bssid,
        risk_score: status.risk_score,
        findings: status.findings || [],
      }),
    });
    if (!res.ok) throw new Error("Failed to save");
    await loadHistory();
    alert("Saved");
  } catch (err) {
    console.error(err);
    alert("Save failed");
  }
}

document.getElementById("refresh").addEventListener("click", refresh);
document.getElementById("save").addEventListener("click", saveToDb);

async function loadHistory() {
  try {
    const res = await fetch(`${API_BASE}/api/logs?limit=20`);
    if (!res.ok) throw new Error("Failed to fetch history");
    const items = await res.json();
    const ul = document.getElementById("history");
    ul.innerHTML = "";
    if (!items || items.length === 0) {
      const li = document.createElement("li");
      li.textContent = "No saved scans yet";
      ul.appendChild(li);
      return;
    }
    items.forEach((it) => {
      const li = document.createElement("li");
      const when = it.created_at ? new Date(it.created_at).toLocaleString() : "";
      li.textContent = `${when} — SSID: ${it.ssid ?? "-"}, Risk: ${it.risk_score}, Findings: ${it.findings ?? "-"}`;
      ul.appendChild(li);
    });
  } catch (e) {
    console.error(e);
  }
}

(async () => {
  await refresh();
  await loadHistory();
  // Wire up export link
  const exportLink = document.getElementById("export");
  if (exportLink) exportLink.href = `${API_BASE}/api/logs.csv?limit=100`;

  // Auto-refresh toggle
  let intervalId = null;
  const checkbox = document.getElementById("autoRefresh");
  if (checkbox) {
    checkbox.addEventListener("change", async (e) => {
      if (e.target.checked) {
        intervalId = setInterval(async () => {
          await refresh();
          await loadHistory();
        }, 5000);
      } else if (intervalId) {
        clearInterval(intervalId);
        intervalId = null;
      }
    });
  }
})();


