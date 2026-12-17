const STR = {
  id: {
    levels: { SEATS_AVAILABLE: "Ada kursi", STANDING: "Bisa berdiri", CROWDED: "Padat", FULL: "Penuh" },
    areas: { women: "Area wanita", mixed: "Area campuran" },
    banner: "DATA SIMULASI · bukan data Transjakarta asli",
    noData: "Tidak ada data",
    stale: "Data lama",
    estimate: "Perkiraan seluruh bus",
    min: "mnt",
    doors: d => `Platform ${d}`,
  },
  en: {
    levels: { SEATS_AVAILABLE: "Seats", STANDING: "Standing", CROWDED: "Crowded", FULL: "Full" },
    areas: { women: "Women's area", mixed: "Mixed area" },
    banner: "SIMULATED DATA · not real Transjakarta data",
    noData: "No data",
    stale: "Old data",
    estimate: "Whole-bus estimate",
    min: "min",
    doors: d => `Platform ${d}`,
  },
};

// The nearest lang attribute decides. The bus stop screen is Indonesian, so that is the default.
export const strings = element => STR[element.closest("[lang]")?.lang === "en" ? "en" : "id"];
