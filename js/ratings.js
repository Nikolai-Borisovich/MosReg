export const CRITERIA = [
  {
    key: "transport",
    label: "Транспортная доступность",
    icon: "train",
    noun: ["поезд", "поезда", "поездов"],
  },
  {
    key: "culture",
    label: "Культурная составляющая",
    icon: "mask",
    noun: ["маска", "маски", "масок"],
  },
  {
    key: "nature",
    label: "Природный интерес",
    icon: "tree",
    noun: ["дерево", "дерева", "деревьев"],
  },
  {
    key: "food",
    label: "Гастрономическая ценность",
    icon: "cutlery",
    noun: ["прибор", "прибора", "приборов"],
  },
];

export function iconSvg(kind) {
  const icons = {
    train: `<svg viewBox="0 0 32 32" aria-hidden="true"><rect x="6" y="6" width="20" height="16" rx="3.2"/><path d="M6 14.5h20"/><rect x="9" y="8.4" width="5.2" height="4.2" rx="0.8"/><rect x="17.8" y="8.4" width="5.2" height="4.2" rx="0.8"/><circle cx="11.2" cy="18.2" r="1.15"/><circle cx="20.8" cy="18.2" r="1.15"/><path d="M10 22v3.2M22 22v3.2"/><path d="M8.2 25.2h15.6"/><path d="M12.2 6V4.2h7.6V6"/></svg>`,
    mask: `<svg viewBox="0 0 32 32" aria-hidden="true"><path d="M6.5 11.5c0-3.4 4.2-6 9.5-6s9.5 2.6 9.5 6v5.2c0 5.2-4.1 9.3-9.5 9.3s-9.5-4.1-9.5-9.3v-5.2z"/><path d="M11 14.2c.8-1 2.2-1 3 0M18 14.2c.8-1 2.2-1 3 0"/><path d="M12.2 19.2c1.2 1.4 2.5 2 3.8 2s2.6-.6 3.8-2"/></svg>`,
    tree: `<svg viewBox="0 0 32 32" aria-hidden="true"><path d="M16 4.5 8.8 14h3.1L7 21.2h18L20.1 14h3.1L16 4.5z"/><path d="M16 21.2V28"/><path d="M12.5 28h7"/></svg>`,
    cutlery: `<svg viewBox="0 0 32 32" aria-hidden="true"><path d="M10 5.2v7.2c0 1.8-1.2 2.8-2.4 2.8S5.2 14.2 5.2 12.4V5.2"/><path d="M7.6 5.2v6.4"/><path d="M7.6 15.2V27"/><path d="M22.6 5.4c2.4 0 4.2 2.2 4.2 5.1 0 2.6-1.5 4.6-3.6 5.1V27"/><path d="M22.6 5.4c-2.4 0-4.2 2.2-4.2 5.1 0 2.6 1.5 4.6 3.6 5.1"/></svg>`,
  };
  return icons[kind] || "";
}

export function plural(n, forms) {
  const abs = Math.abs(n) % 100;
  const last = abs % 10;
  if (abs > 10 && abs < 20) return forms[2];
  if (last === 1) return forms[0];
  if (last >= 2 && last <= 4) return forms[1];
  return forms[2];
}

export function averageScore(entry) {
  if (!entry) return null;
  const values = CRITERIA.map((item) => entry[item.key]).filter((value) => Number.isFinite(value));
  if (!values.length) return null;
  return values.reduce((sum, value) => sum + value, 0) / values.length;
}

export function isRated(entry) {
  if (!entry) return false;
  if (entry.notes && entry.notes.trim()) return true;
  return CRITERIA.some((item) => Number.isFinite(entry[item.key]));
}

export function scoreColor(score) {
  if (score == null) return { fill: "#d7c4a3", stroke: "#6b542f", fillOpacity: 0.28 };
  if (score < 2) return { fill: "#c47b5a", stroke: "#7a3e28", fillOpacity: 0.55 };
  if (score < 3) return { fill: "#d4a017", stroke: "#7a5b08", fillOpacity: 0.55 };
  if (score < 4) return { fill: "#7aa35a", stroke: "#3d5c28", fillOpacity: 0.55 };
  return { fill: "#2f7d6d", stroke: "#1b4d43", fillOpacity: 0.58 };
}
