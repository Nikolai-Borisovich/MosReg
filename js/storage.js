const STORAGE_KEY = "mo-city-ratings-v1";
const SCHEMA_VERSION = 1;

function emptyState() {
  return { version: SCHEMA_VERSION, cities: {} };
}

export function loadRatings() {
  try {
    const raw = localStorage.getItem(STORAGE_KEY);
    if (!raw) return emptyState();
    const parsed = JSON.parse(raw);
    if (!parsed || typeof parsed !== "object" || typeof parsed.cities !== "object") {
      return emptyState();
    }
    return { version: SCHEMA_VERSION, cities: parsed.cities || {} };
  } catch (error) {
    console.warn("Не удалось прочитать кеш оценок", error);
    return emptyState();
  }
}

export function saveRatings(state) {
  localStorage.setItem(STORAGE_KEY, JSON.stringify(state));
}

export function getCityRating(state, cityId) {
  return state.cities[cityId] || null;
}

export function upsertCityRating(state, cityId, payload) {
  const next = {
    version: SCHEMA_VERSION,
    cities: { ...state.cities },
  };
  next.cities[cityId] = {
    cityId,
    name: payload.name,
    transport: payload.transport,
    culture: payload.culture,
    nature: payload.nature,
    food: payload.food,
    notes: payload.notes || "",
    updatedAt: new Date().toISOString(),
  };
  saveRatings(next);
  return next;
}

export function clearCityRating(state, cityId) {
  const next = {
    version: SCHEMA_VERSION,
    cities: { ...state.cities },
  };
  delete next.cities[cityId];
  saveRatings(next);
  return next;
}

export function exportRatings(state) {
  const payload = {
    schema: "mo-city-ratings",
    version: SCHEMA_VERSION,
    exportedAt: new Date().toISOString(),
    cities: Object.values(state.cities).sort((a, b) => a.name.localeCompare(b.name, "ru")),
  };
  const blob = new Blob([JSON.stringify(payload, null, 2)], { type: "application/json" });
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = "moi-goroda-mo.json";
  document.body.appendChild(link);
  link.click();
  link.remove();
  URL.revokeObjectURL(url);
}
