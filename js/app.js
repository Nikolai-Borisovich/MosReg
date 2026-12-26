import { CRITERIA, averageScore, iconSvg, isRated, plural, scoreColor } from "./ratings.js";
import {
  clearCityRating,
  exportRatings,
  getCityRating,
  importRatings,
  loadRatings,
  readRatingsFile,
  upsertCityRating,
} from "./storage.js";

const state = {
  ratings: loadRatings(),
  cities: [],
  layers: new Map(),
  selectedId: null,
  filter: "all",
  query: "",
  draft: null,
  oblastBounds: null,
};

const els = {
  list: document.getElementById("city-list"),
  search: document.getElementById("search"),
  stats: document.getElementById("stats"),
  dialog: document.getElementById("city-dialog"),
  title: document.getElementById("dialog-title"),
  criteria: document.getElementById("criteria"),
  notes: document.getElementById("notes"),
  save: document.getElementById("save-btn"),
  clear: document.getElementById("clear-btn"),
  exportBtn: document.getElementById("export-btn"),
  importBtn: document.getElementById("import-btn"),
  importInput: document.getElementById("import-input"),
  importStatus: document.getElementById("import-status"),
  sidebar: document.getElementById("sidebar"),
  toggle: document.getElementById("sidebar-toggle"),
};

const map = L.map("map", { zoomControl: false, minZoom: 6, maxZoom: 14 }).setView([55.75, 37.62], 8);
L.control.zoom({ position: "topright" }).addTo(map);

L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
  attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>',
  maxZoom: 19,
}).addTo(map);

function pointInRing(lon, lat, ring) {
  let inside = false;
  for (let i = 0, j = ring.length - 1; i < ring.length; j = i, i += 1) {
    const xi = ring[i][0];
    const yi = ring[i][1];
    const xj = ring[j][0];
    const yj = ring[j][1];
    const intersects = yi > lat !== yj > lat && lon < ((xj - xi) * (lat - yi)) / (yj - yi) + xi;
    if (intersects) inside = !inside;
  }
  return inside;
}

function pointInGeometry(lon, lat, geometry) {
  if (!geometry) return false;
  if (geometry.type === "Polygon") {
    if (!pointInRing(lon, lat, geometry.coordinates[0])) return false;
    return !geometry.coordinates.slice(1).some((hole) => pointInRing(lon, lat, hole));
  }
  if (geometry.type === "MultiPolygon") {
    return geometry.coordinates.some((polygon) => pointInGeometry(lon, lat, { type: "Polygon", coordinates: polygon }));
  }
  return false;
}

function cityStyle(cityId, selected = false) {
  const rating = getCityRating(state.ratings, cityId);
  const colors = scoreColor(averageScore(rating));
  return {
    color: selected ? "#9c3b2e" : colors.stroke,
    weight: selected ? 3.2 : 2.1,
    fillColor: colors.fill,
    fillOpacity: selected ? Math.min(colors.fillOpacity + 0.12, 0.75) : colors.fillOpacity,
  };
}

function refreshCityLayer(cityId) {
  const layer = state.layers.get(cityId);
  if (layer) layer.setStyle(cityStyle(cityId, cityId === state.selectedId));
}

function refreshAllCityLayers() {
  for (const city of state.cities) refreshCityLayer(city.id);
}

function visibleCities() {
  const query = state.query.trim().toLowerCase().replaceAll("ё", "е");
  return state.cities.filter((city) => {
    const rated = isRated(getCityRating(state.ratings, city.id));
    if (state.filter === "rated" && !rated) return false;
    if (state.filter === "todo" && rated) return false;
    if (!query) return true;
    return city.name.toLowerCase().replaceAll("ё", "е").includes(query);
  });
}

function renderList() {
  const items = visibleCities();
  const ratedCount = state.cities.filter((city) => isRated(getCityRating(state.ratings, city.id))).length;
  els.stats.textContent = `Оценено ${ratedCount} из ${state.cities.length}`;
  if (!items.length) {
    const reason = state.query.trim()
      ? "По этому запросу мест нет. Очистите поиск или измените фильтр."
      : "В этом фильтре мест нет. Выберите «Все» или другой фильтр.";
    els.list.innerHTML = `<li class="empty-state">${reason}</li>`;
    return;
  }
  els.list.innerHTML = items
    .map((city) => {
      const rating = getCityRating(state.ratings, city.id);
      const rated = isRated(rating);
      const avg = averageScore(rating);
      const meta = rated ? (avg ? `${avg.toFixed(1)} / 5` : "есть запись") : "без оценки";
      return `<li>
        <button type="button" data-city="${city.id}" class="${city.id === state.selectedId ? "is-active" : ""}">
          <span>${city.name}</span>
          <span class="meta">${meta}</span>
        </button>
      </li>`;
    })
    .join("");
}

function renderCriteria() {
  els.criteria.innerHTML = CRITERIA.map((criterion) => {
    const value = state.draft[criterion.key];
    const buttons = [1, 2, 3, 4, 5]
      .map((score) => {
        const on = Number.isFinite(value) && score <= value ? "is-on" : "";
        const label = `${score} ${plural(score, criterion.noun)}`;
        return `<button type="button" class="rate-btn ${on}" data-key="${criterion.key}" data-score="${score}" aria-label="${criterion.label}: ${label}" title="${label}">${iconSvg(criterion.icon)}</button>`;
      })
      .join("");
    return `<section class="criterion">
      <h3>${criterion.label}</h3>
      <div class="scale">${buttons}</div>
    </section>`;
  }).join("");
}

function openCity(cityId) {
  const city = state.cities.find((item) => item.id === cityId);
  if (!city) return;
  const previous = state.selectedId;
  state.selectedId = cityId;
  const saved = getCityRating(state.ratings, cityId);
  state.draft = {
    name: city.name,
    transport: saved?.transport ?? null,
    culture: saved?.culture ?? null,
    nature: saved?.nature ?? null,
    food: saved?.food ?? null,
    notes: saved?.notes ?? "",
  };
  els.title.textContent = city.name;
  els.notes.value = state.draft.notes;
  renderCriteria();
  renderList();
  if (previous) refreshCityLayer(previous);
  refreshCityLayer(cityId);
  const layer = state.layers.get(cityId);
  if (layer) map.fitBounds(layer.getBounds().pad(0.6), { maxZoom: 12 });
  if (!els.dialog.open) els.dialog.showModal();
  if (window.matchMedia("(max-width: 860px)").matches) {
    setSidebarCollapsed(true);
  }
}

function closeDialog() {
  if (els.dialog.open) els.dialog.close();
}

function saveDraft() {
  if (!state.selectedId || !state.draft) return;
  state.draft.notes = els.notes.value;
  state.ratings = upsertCityRating(state.ratings, state.selectedId, state.draft);
  renderList();
  refreshCityLayer(state.selectedId);
  closeDialog();
}

function clearDraft() {
  if (!state.selectedId) return;
  state.ratings = clearCityRating(state.ratings, state.selectedId);
  renderList();
  refreshCityLayer(state.selectedId);
  closeDialog();
}

async function loadJson(path) {
  const response = await fetch(path, { cache: "no-store" });
  if (!response.ok) throw new Error(`Не удалось загрузить ${path}`);
  return response.json();
}

async function initMap() {
  const [cities, railways, region] = await Promise.all([
    loadJson("data/cities.geojson"),
    loadJson("data/railways.geojson"),
    loadJson("data/region.geojson"),
  ]);

  const regionLayer = L.geoJSON(region, {
    style: (feature) => {
      if (feature.properties.kind === "moscow") {
        return { color: "#7d776c", weight: 1.2, fillColor: "#c5c0b6", fillOpacity: 0.28, interactive: false };
      }
      return { color: "#8a7350", weight: 1.4, fill: false, interactive: false };
    },
  }).addTo(map);

  const cityLayer = L.geoJSON(cities, {
    style: (feature) => cityStyle(feature.properties.id),
    onEachFeature: (feature, layer) => {
      const { id, name, lat, lon } = feature.properties;
      state.layers.set(id, layer);
      layer.bindTooltip(name, { permanent: false, direction: "top", className: "city-label" });
      layer.on("click", () => openCity(id));
    },
  }).addTo(map);

  map.createPane("railways");
  map.getPane("railways").style.zIndex = 450;

  const railwayLayer = L.geoJSON(railways, {
    pane: "railways",
    style: (feature) => ({
      color: feature.properties.color || "#455a64",
      weight: 4.8,
      opacity: 0.9,
    }),
    onEachFeature: (feature, layer) => {
      if (feature.properties.name) layer.bindTooltip(feature.properties.name, { sticky: true });
      layer.on("click", (event) => {
        const hit = cities.features.find((city) =>
          pointInGeometry(event.latlng.lng, event.latlng.lat, city.geometry)
        );
        if (hit) openCity(hit.properties.id);
      });
    },
  }).addTo(map);

  state.cities = cities.features
    .map((feature) => feature.properties)
    .sort((a, b) => a.name.localeCompare(b.name, "ru"));

  const oblast = region.features.find((feature) => feature.properties.kind === "region");
  const oblastBounds = oblast ? L.geoJSON(oblast).getBounds() : regionLayer.getBounds();
  state.oblastBounds = oblastBounds.extend(cityLayer.getBounds());
  fitOblast();
  cityLayer.bringToFront();
  railwayLayer.bringToFront();
  renderList();
}

function fitOblast() {
  map.invalidateSize();
  if (state.oblastBounds && state.oblastBounds.isValid()) {
    map.fitBounds(state.oblastBounds.pad(0.03));
  }
}

function setSidebarCollapsed(collapsed) {
  els.sidebar.classList.toggle("is-collapsed", collapsed);
  els.toggle.setAttribute("aria-expanded", String(!collapsed));
  els.toggle.textContent = collapsed ? "Список мест" : "Скрыть список";
}

function syncSidebarForViewport() {
  const mobile = window.matchMedia("(max-width: 860px)").matches;
  setSidebarCollapsed(mobile);
}

els.list.addEventListener("click", (event) => {
  const button = event.target.closest("button[data-city]");
  if (button) openCity(button.dataset.city);
});

els.search.addEventListener("input", () => {
  state.query = els.search.value;
  renderList();
});

document.querySelectorAll(".chip").forEach((chip) => {
  chip.addEventListener("click", () => {
    state.filter = chip.dataset.filter;
    document.querySelectorAll(".chip").forEach((item) => item.classList.toggle("is-active", item === chip));
    renderList();
  });
});

els.criteria.addEventListener("click", (event) => {
  const button = event.target.closest(".rate-btn");
  if (!button || !state.draft) return;
  const key = button.dataset.key;
  const score = Number(button.dataset.score);
  state.draft[key] = state.draft[key] === score ? null : score;
  renderCriteria();
});

els.save.addEventListener("click", saveDraft);
els.clear.addEventListener("click", clearDraft);
els.exportBtn.addEventListener("click", () => exportRatings(state.ratings));
els.importBtn.addEventListener("click", () => els.importInput.click());
els.importInput.addEventListener("change", async () => {
  const file = els.importInput.files && els.importInput.files[0];
  els.importInput.value = "";
  if (!file) return;
  try {
    const imported = await readRatingsFile(file);
    state.ratings = importRatings(state.ratings, imported);
    refreshAllCityLayers();
    renderList();
    const count = Object.keys(imported.cities).length;
    els.importStatus.textContent = `Загружено оценок: ${count}. Если место уже было оценено, оставлена оценка из файла.`;
  } catch (error) {
    els.importStatus.textContent = error.message || "Не удалось загрузить файл.";
  }
});
els.dialog.addEventListener("close", () => {
  const previous = state.selectedId;
  state.selectedId = null;
  if (previous) refreshCityLayer(previous);
  renderList();
});

els.toggle.addEventListener("click", () => {
  setSidebarCollapsed(!els.sidebar.classList.contains("is-collapsed"));
  map.invalidateSize();
});

window.addEventListener("resize", () => {
  fitOblast();
});

syncSidebarForViewport();

initMap().catch((error) => {
  els.stats.textContent = "Не удалось загрузить карту. Обновите страницу или откройте сайт позже.";
  console.error(error);
});
