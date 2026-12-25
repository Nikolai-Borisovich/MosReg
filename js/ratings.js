export const CRITERIA = [
  {
    key: "transport",
    label: "Транспортная доступность",
    icon: "loco",
    noun: ["паровоз", "паровоза", "паровозов"],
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
    icon: "kalach",
    noun: ["калач", "калача", "калачей"],
  },
];

export function iconSvg(kind) {
  const icons = {
    loco: `<svg viewBox="0 0 32 32" aria-hidden="true"><path d="M3.5 21.5h16.2l1.2-6.2h4.6l1.8 3.4H29v2.8h-2.2"/><path d="M5 15.2h8.4V11H8.2L5 15.2z"/><path d="M13.4 11V7.2h3.4V11"/><path d="M15.1 7.2c0-1.6 1.8-2.4 1.8-2.4"/><circle cx="8.2" cy="23.6" r="2.2"/><circle cx="14.6" cy="23.6" r="2.2"/><circle cx="22.4" cy="23.6" r="2.2"/><path d="M3.5 21.5h25"/></svg>`,
    mask: `<svg viewBox="0 0 32 32" aria-hidden="true"><path d="M6.5 11.5c0-3.4 4.2-6 9.5-6s9.5 2.6 9.5 6v5.2c0 5.2-4.1 9.3-9.5 9.3s-9.5-4.1-9.5-9.3v-5.2z"/><path d="M11 14.2c.8-1 2.2-1 3 0M18 14.2c.8-1 2.2-1 3 0"/><path d="M12.2 19.2c1.2 1.4 2.5 2 3.8 2s2.6-.6 3.8-2"/></svg>`,
    tree: `<svg viewBox="0 0 32 32" aria-hidden="true"><path d="M16 4.5 8.8 14h3.1L7 21.2h18L20.1 14h3.1L16 4.5z"/><path d="M16 21.2V28"/><path d="M12.5 28h7"/></svg>`,
    kalach: `<svg viewBox="0 0 32 32" aria-hidden="true"><path d="M8.2 20.8c-1.8-1.6-2.8-3.8-2.8-6.2C5.4 9.4 10 6 16 6s10.6 3.4 10.6 8.6c0 2.4-1 4.6-2.8 6.2"/><path d="M11.2 16.4c.3-2.6 2.2-4.2 4.8-4.2s4.5 1.6 4.8 4.2"/><path d="M8.4 21.2c2 1.8 4.6 2.8 7.6 2.8s5.6-1 7.6-2.8"/><path d="M12.4 21.6c.8 1.8 2 2.8 3.6 2.8s2.8-1 3.6-2.8"/></svg>`,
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
