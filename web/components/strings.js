const STR = {
  id: {
    levels: { SEATS_AVAILABLE: "Ada kursi", STANDING: "Bisa berdiri", CROWDED: "Padat", FULL: "Penuh" },
    areas: { women: "Wanita", mixed: "Campuran" },
    banner: "DATA SIMULASI · bukan data Transjakarta asli",
    noData: "Tidak ada data",
    stale: "Data lama",
    min: "mnt",
    toward: "Arah",
    doors: d => `Pintu ${d}`,
    stopsAway: n => (n === 1 ? "1 halte lagi" : `${n} halte lagi`),
    measured: (stop, m) => `Diukur di ${stop}, ${m} mnt lalu`,
  },
  en: {
    levels: { SEATS_AVAILABLE: "Seats", STANDING: "Standing", CROWDED: "Crowded", FULL: "Full" },
    areas: { women: "Women", mixed: "Mixed" },
    banner: "SIMULATED DATA · not real Transjakarta data",
    noData: "No data",
    stale: "Old data",
    min: "min",
    toward: "Toward",
    doors: d => `Doors ${d}`,
    stopsAway: n => (n === 1 ? "1 stop away" : `${n} stops away`),
    measured: (stop, m) => `Measured at ${stop}, ${m} min ago`,
  },
};

// The nearest lang attribute decides. The bus stop screen is Indonesian, so that is the default.
export const strings = element => STR[element.closest("[lang]")?.lang === "en" ? "en" : "id"];
