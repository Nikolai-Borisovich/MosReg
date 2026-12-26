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

function normalizeScore(value) {
  if (value == null || value === "") return null;
  const score = Number(value);
  if (!Number.isInteger(score) || score < 1 || score > 5) return null;
  return score;
}

function normalizeEntry(raw, fallbackId) {
  if (!raw || typeof raw !== "object") return null;
  const cityId = String(raw.cityId || raw.id || fallbackId || "").trim();
  const name = String(raw.name || "").trim();
  if (!cityId || !name) return null;
  return {
    cityId,
    name,
    transport: normalizeScore(raw.transport),
    culture: normalizeScore(raw.culture),
    nature: normalizeScore(raw.nature),
    food: normalizeScore(raw.food),
    notes: typeof raw.notes === "string" ? raw.notes.slice(0, 2000) : "",
    updatedAt: typeof raw.updatedAt === "string" ? raw.updatedAt : new Date().toISOString(),
  };
}

export function parseImportedRatings(payload) {
  if (!payload || typeof payload !== "object") {
    throw new Error("Файл не похож на сохранённые оценки.");
  }
  let entries = [];
  if (Array.isArray(payload.cities)) {
    entries = payload.cities;
  } else if (payload.cities && typeof payload.cities === "object") {
    entries = Object.entries(payload.cities).map(([id, value]) =>
      value && typeof value === "object" ? { cityId: id, ...value } : null,
    );
  } else {
    throw new Error("В файле нет списка городов.");
  }
  const cities = {};
  for (const entry of entries) {
    const normalized = normalizeEntry(entry, entry && (entry.cityId || entry.id));
    if (normalized) cities[normalized.cityId] = normalized;
  }
  if (!Object.keys(cities).length) {
    throw new Error("В файле нет ни одной оценки.");
  }
  return { version: SCHEMA_VERSION, cities };
}

export async function readRatingsFile(file) {
  const text = await file.text();
  let payload;
  try {
    payload = JSON.parse(text);
  } catch (error) {
    throw new Error("Не удалось прочитать JSON.");
  }
  return parseImportedRatings(payload);
}

export function importRatings(state, imported) {
  const next = {
    version: SCHEMA_VERSION,
    cities: { ...state.cities, ...imported.cities },
  };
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
