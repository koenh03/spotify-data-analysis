const DEFAULT_Y1 = "{{ default_y1 }}";
const DEFAULT_Y2 = "{{ default_y2 }}";

const PLOTLY_CONFIG = { responsive: true, displayModeBar: false };

// Returns a brand-new layout object for each chart so Plotly never mutates shared axes
function makeLayout(overrides = {}) {
    return {
    paper_bgcolor: "rgba(0,0,0,0)",
    plot_bgcolor: "rgba(0,0,0,0)",
    font: { color: "#b3b3b3", size: 11 },
    margin: { t: 15, r: 15, b: 45, l: 45 },
    ...overrides,
    xaxis: {
        type: "category",
        gridcolor: "#242424",
        ...(overrides.xaxis || {})
    },
    yaxis: {
        gridcolor: "#242424",
        ...(overrides.yaxis || {})
    }
    };
}

function escapeHtml(str) {
    const div = document.createElement("div");
    div.textContent = str ?? "";
    return div.innerHTML;
}

async function switchPeriod(period) {
    document.getElementById("compare-view").classList.add("hidden");
    document.getElementById("single-view").classList.remove("hidden");

    document.querySelectorAll(".tab-btn").forEach(b => b.classList.remove("active"));
    document.getElementById("btn-compare").classList.remove("active");
    const activeBtn = document.getElementById(`tab-${period}`);
    if (activeBtn) activeBtn.classList.add("active");

    const res = await fetch(`/api/report/${period}`);
    const data = await res.json();
    renderSingleReport(data);
}

function renderSingleReport(data) {
    const k = data.kpis;
    document.getElementById("report-title").textContent = data.label;
    document.getElementById("report-subtitle").textContent =
    `Top month: ${k.top_month} (${k.top_month_hours} hrs) • Favorite day: ${k.top_weekday} • Peak hour: ${k.top_hour}`;
    document.getElementById("persona-badge").textContent = `🎧 Persona: ${k.persona}`;

    const kpis = [
    { label: "Listening Time", val: `${k.total_hours.toLocaleString()} hrs`, sub: `${k.daily_avg_minutes} min / calendar day` },
    { label: "Qualified Plays", val: k.qualified_plays.toLocaleString(), sub: "30+ seconds played" },
    { label: "Distinct Tracks", val: k.distinct_tracks.toLocaleString(), sub: `${k.plays_per_track} avg plays/track` },
    { label: "Distinct Artists", val: k.distinct_artists.toLocaleString(), sub: `${k.distinct_albums.toLocaleString()} albums` },
    { label: "Active Days", val: `${k.active_days.toLocaleString()}`, sub: `of ${k.calendar_days.toLocaleString()} covered days` },
    { label: "Shuffle / Skip", val: `${k.shuffle_rate}% / ${k.skip_rate}%`, sub: "Shuffle on / Marked skipped" },
    ];
    document.getElementById("kpi-grid").innerHTML = kpis.map(item => `
    <div class="spotify-card p-4">
        <p class="text-xs text-[#b3b3b3] uppercase tracking-wider">${item.label}</p>
        <p class="text-2xl font-extrabold text-white mt-1">${item.val}</p>
        <p class="text-xs text-[#1DB954] mt-1">${item.sub}</p>
    </div>
    `).join("");

    const discoveryNote = data.year === null
    ? "Total lifetime catalog"
    : (data.is_baseline_year ? "First recorded year baseline" : `${k.new_artist_share}% of artists played in ${data.year}`);

    const deepCards = [
    { title: "Longest Daily Streak", val: `${k.longest_streak_days} days`, desc: "Consecutive days with active streaming" },
    { title: "Peak Listening Day", val: `${k.peak_day_hours} hrs`, desc: `Recorded on ${k.peak_date}` },
    { title: "Artist Discovery", val: `${k.new_artists.toLocaleString()} new`, desc: discoveryNote },
    { title: "Top 5 Artist Loyalty", val: `${k.top5_artist_concentration}%`, desc: "Share of total listening spent on Top 5 artists" },
    ];
    document.getElementById("deep-insights-grid").innerHTML = deepCards.map(c => `
    <div class="spotify-card p-4 border-l-4 border-l-[#1DB954]">
        <p class="text-xs text-[#b3b3b3]">${c.title}</p>
        <p class="text-xl font-bold mt-0.5">${c.val}</p>
        <p class="text-xs text-[#888] mt-1">${c.desc}</p>
    </div>
    `).join("");

    // 1. Monthly Bar Chart
    Plotly.react("chart-monthly", [{
    x: data.charts.monthly.labels,
    y: data.charts.monthly.hours,
    type: "bar",
    marker: { color: "#1DB954" },
    hovertemplate: "%{x}<br><b>%{y} hrs</b><extra></extra>"
    }], makeLayout({ yaxis: { title: "Hours" } }), PLOTLY_CONFIG);

    // 2. Time-of-Day Pie Chart
    Plotly.react("chart-tod", [{
    labels: data.charts.time_of_day.labels,
    values: data.charts.time_of_day.hours,
    type: "pie",
    hole: 0.55,
    marker: { colors: ["#6366f1", "#f59e0b", "#1DB954", "#ec4899"] },
    textinfo: "percent",
    hovertemplate: "%{label}<br><b>%{value} hrs</b><extra></extra>"
    }], {
    paper_bgcolor: "rgba(0,0,0,0)",
    font: { color: "#b3b3b3", size: 11 },
    margin: { t: 10, b: 10, l: 10, r: 10 },
    showlegend: true,
    legend: { orientation: "h", y: -0.05, font: { size: 10 } }
    }, PLOTLY_CONFIG);

    // 3. Weekday Bar Chart
    Plotly.react("chart-weekday", [{
    x: data.charts.weekday.labels,
    y: data.charts.weekday.hours,
    type: "bar",
    marker: { color: "#1DB954" },
    hovertemplate: "%{x}<br><b>%{y} hrs</b><extra></extra>"
    }], makeLayout({ yaxis: { title: "Hours" } }), PLOTLY_CONFIG);

    // 4. Hourly Bar Chart
    Plotly.react("chart-hourly", [{
    x: data.charts.hourly.labels,
    y: data.charts.hourly.hours,
    type: "bar",
    marker: { color: "#1DB954" },
    hovertemplate: "%{x}<br><b>%{y} hrs</b><extra></extra>"
    }], makeLayout({
    xaxis: { tickangle: -45 },
    yaxis: { title: "Hours" }
    }), PLOTLY_CONFIG);

    // 5. Weekday x Hour Heatmap
    Plotly.react("chart-heatmap", [{
    z: data.charts.heatmap.z,
    x: data.charts.heatmap.hours,
    y: data.charts.heatmap.weekdays,
    type: "heatmap",
    colorscale: [
        [0, "#121212"],
        [0.25, "#14532d"],
        [0.6, "#16a34a"],
        [1, "#22c55e"]
    ],
    hovertemplate: "%{y} @ %{x}<br><b>%{z} hrs</b><extra></extra>"
    }], makeLayout({
    margin: { t: 10, r: 20, b: 45, l: 85 },
    yaxis: { type: "category", autorange: "reversed" }
    }), PLOTLY_CONFIG);

    // Leaderboards
    document.getElementById("table-tracks").innerHTML = data.tables.top_tracks.map((t, i) => `
    <div class="flex items-center justify-between text-sm py-1.5 border-b border-[#242424]">
        <div class="truncate pr-2">
        <span class="text-[#888] font-mono mr-2">${i + 1}.</span>
        <span class="font-semibold text-white">${escapeHtml(t.track)}</span>
        <p class="text-xs text-[#b3b3b3] truncate ml-6">${escapeHtml(t.artist)}</p>
        </div>
        <div class="text-right shrink-0">
        <span class="font-bold text-[#1DB954]">${t.plays} plays</span>
        <p class="text-xs text-[#888]">${t.minutes} min</p>
        </div>
    </div>
    `).join("");

    document.getElementById("table-artists").innerHTML = data.tables.top_artists.map((a, i) => `
    <div class="flex items-center justify-between text-sm py-1.5 border-b border-[#242424]">
        <div class="truncate pr-2">
        <span class="text-[#888] font-mono mr-2">${i + 1}.</span>
        <span class="font-semibold text-white">${escapeHtml(a.artist)}</span>
        <p class="text-xs text-[#b3b3b3] ml-6">${a.distinct_tracks} tracks • ${a.skip_rate}% skip</p>
        </div>
        <div class="text-right shrink-0">
        <span class="font-bold text-[#1DB954]">${a.plays} plays</span>
        <p class="text-xs text-[#888]">${a.minutes} min</p>
        </div>
    </div>
    `).join("");

    document.getElementById("table-albums").innerHTML = data.tables.top_albums.map((al, i) => `
    <div class="flex items-center justify-between text-sm py-1.5 border-b border-[#242424]">
        <div class="truncate pr-2">
        <span class="text-[#888] font-mono mr-2">${i + 1}.</span>
        <span class="font-semibold text-white">${escapeHtml(al.album)}</span>
        <p class="text-xs text-[#b3b3b3] truncate ml-6">${escapeHtml(al.artist)}</p>
        </div>
        <div class="text-right shrink-0">
        <span class="font-bold text-[#1DB954]">${al.plays} plays</span>
        <p class="text-xs text-[#888]">${al.minutes} min</p>
        </div>
    </div>
    `).join("");

    document.getElementById("table-least-skipped").innerHTML = data.tables.least_skipped_artists.map(a => `
    <div class="flex justify-between text-xs py-1 border-b border-[#242424]">
        <span class="truncate pr-2 font-medium">${escapeHtml(a.artist)}</span>
        <span class="text-emerald-400 font-bold shrink-0">${a.skip_rate}% (${a.plays} plays)</span>
    </div>
    `).join("") || `<p class="text-xs text-[#777]">Not enough events</p>`;

    document.getElementById("table-most-skipped").innerHTML = data.tables.most_skipped_artists.map(a => `
    <div class="flex justify-between text-xs py-1 border-b border-[#242424]">
        <span class="truncate pr-2 font-medium">${escapeHtml(a.artist)}</span>
        <span class="text-rose-400 font-bold shrink-0">${a.skip_rate}% (${a.events} ev)</span>
    </div>
    `).join("") || `<p class="text-xs text-[#777]">Not enough events</p>`;

    document.getElementById("table-countries").innerHTML = data.tables.countries.map(c => `
    <div class="flex justify-between text-xs py-1 border-b border-[#242424]">
        <span class="font-mono font-bold">${escapeHtml(c.country)}</span>
        <span class="text-[#b3b3b3]">${c.events.toLocaleString()} (${c.share}%)</span>
    </div>
    `).join("");

    document.getElementById("table-reasons").innerHTML = data.tables.reasons.map(r => `
    <div class="flex justify-between text-xs py-1 border-b border-[#242424]">
        <span class="font-mono">${escapeHtml(r.reason)}</span>
        <span class="text-[#b3b3b3]">${r.events.toLocaleString()} (${r.share}%)</span>
    </div>
    `).join("");
}

// ================= COMPARE MODE FUNCTIONS =================
function openCompareMode() {
    document.getElementById("single-view").classList.add("hidden");
    document.getElementById("compare-view").classList.remove("hidden");
    document.querySelectorAll(".tab-btn").forEach(b => b.classList.remove("active"));
    document.getElementById("btn-compare").classList.add("active");
    loadComparison();
}

function selectLastYearVsThisYear() {
    document.getElementById("select-y1").value = DEFAULT_Y1;
    document.getElementById("select-y2").value = DEFAULT_Y2;
    loadComparison();
}

function formatDelta(v1, v2, suffix = "") {
    const diff = v2 - v1;
    const sign = diff > 0 ? "+" : "";
    const pct = v1 > 0 ? ` (${sign}${((diff / v1) * 100).toFixed(1)}%)` : "";
    const color = diff > 0 ? "text-[#1DB954]" : (diff < 0 ? "text-rose-400" : "text-[#888]");
    return `<span class="${color} font-semibold">${sign}${Number(diff.toFixed(1)).toLocaleString()}${suffix}${pct}</span>`;
}

async function loadComparison() {
    const y1 = document.getElementById("select-y1").value;
    const y2 = document.getElementById("select-y2").value;
    const res = await fetch(`/api/compare?year1=${y1}&year2=${y2}`);
    const data = await res.json();

    const k1 = data.year1.kpis;
    const k2 = data.year2.kpis;

    const metrics = [
    { label: "Listening Hours", v1: k1.total_hours, v2: k2.total_hours, suffix: "h" },
    { label: "Qualified Plays", v1: k1.qualified_plays, v2: k2.qualified_plays, suffix: "" },
    { label: "Distinct Artists", v1: k1.distinct_artists, v2: k2.distinct_artists, suffix: "" },
    { label: "New Artists Found", v1: k1.new_artists, v2: k2.new_artists, suffix: "" },
    { label: "Daily Avg (Min)", v1: k1.daily_avg_minutes, v2: k2.daily_avg_minutes, suffix: "m" },
    { label: "Skip Rate", v1: k1.skip_rate, v2: k2.skip_rate, suffix: "%" },
    ];

    document.getElementById("compare-kpis").innerHTML = metrics.map(m => `
    <div class="spotify-card p-4">
        <p class="text-xs text-[#b3b3b3] uppercase">${m.label}</p>
        <div class="flex items-baseline justify-between mt-1">
        <span class="text-sm text-[#888]">${y1}: <b>${m.v1.toLocaleString()}${m.suffix}</b></span>
        <span class="text-lg font-extrabold text-white">${y2}: ${m.v2.toLocaleString()}${m.suffix}</span>
        </div>
        <p class="text-xs mt-1.5">${formatDelta(m.v1, m.v2, m.suffix)}</p>
    </div>
    `).join("");

    Plotly.react("chart-compare-monthly", [
    {
        name: y1,
        x: data.year1.charts.calendar_months.labels,
        y: data.year1.charts.calendar_months.hours,
        type: "bar",
        marker: { color: "#52525b" }
    },
    {
        name: y2,
        x: data.year2.charts.calendar_months.labels,
        y: data.year2.charts.calendar_months.hours,
        type: "bar",
        marker: { color: "#1DB954" }
    }
    ], makeLayout({ barmode: "group", legend: { orientation: "h", y: 1.12 } }), PLOTLY_CONFIG);

    Plotly.react("chart-compare-hourly", [
    {
        name: y1,
        x: data.year1.charts.hourly.labels,
        y: data.year1.charts.hourly.hours,
        type: "scatter",
        mode: "lines+markers",
        line: { color: "#a1a1aa", width: 2 }
    },
    {
        name: y2,
        x: data.year2.charts.hourly.labels,
        y: data.year2.charts.hourly.hours,
        type: "scatter",
        mode: "lines+markers",
        line: { color: "#1DB954", width: 3 }
    }
    ], makeLayout({ legend: { orientation: "h", y: 1.12 } }), PLOTLY_CONFIG);

    document.getElementById("compare-risers").innerHTML = data.movers.risers.map(r => `
    <div class="flex justify-between text-sm py-1 border-b border-[#242424]">
        <span class="font-semibold truncate pr-2">${escapeHtml(r.artist)}</span>
        <span class="text-[#1DB954] font-bold shrink-0">+${r.diff_min} min <span class="text-xs text-[#888]">(${r.y1_min}→${r.y2_min})</span></span>
    </div>
    `).join("") || `<p class="text-xs text-[#777]">Same year selected or no risers.</p>`;

    document.getElementById("compare-dropoffs").innerHTML = data.movers.dropoffs.map(r => `
    <div class="flex justify-between text-sm py-1 border-b border-[#242424]">
        <span class="font-semibold truncate pr-2">${escapeHtml(r.artist)}</span>
        <span class="text-amber-400 font-bold shrink-0">${r.diff_min} min <span class="text-xs text-[#888]">(${r.y1_min}→${r.y2_min})</span></span>
    </div>
    `).join("") || `<p class="text-xs text-[#777]">Same year selected or no drop-offs.</p>`;

    document.getElementById("compare-shared").innerHTML = data.movers.shared_top20_artists.map(s => `
    <div class="flex justify-between text-sm py-1 border-b border-[#242424]">
        <span class="font-semibold truncate pr-2">${escapeHtml(s.artist)}</span>
        <span class="text-sky-400 text-xs font-mono shrink-0">${s.y1_min}m / ${s.y2_min}m</span>
    </div>
    `).join("") || `<p class="text-xs text-[#777]">No overlapping Top 20 artists.</p>`;

    document.getElementById("compare-tracks-y1-title").textContent = `${y1} Top 10 Tracks`;
    document.getElementById("compare-tracks-y2-title").textContent = `${y2} Top 10 Tracks`;

    const renderMiniTracks = (tracks) => tracks.slice(0, 10).map((t, i) => `
    <div class="flex justify-between text-sm py-1 border-b border-[#242424]">
        <span class="truncate pr-2"><span class="text-[#777] mr-1.5">${i + 1}.</span><b>${escapeHtml(t.track)}</b> <span class="text-xs text-[#999]">— ${escapeHtml(t.artist)}</span></span>
        <span class="font-mono text-xs text-[#1DB954] shrink-0">${t.plays} plays</span>
    </div>
    `).join("");

    document.getElementById("compare-tracks-y1").innerHTML = renderMiniTracks(data.year1.tables.top_tracks);
    document.getElementById("compare-tracks-y2").innerHTML = renderMiniTracks(data.year2.tables.top_tracks);
}

switchPeriod("all");