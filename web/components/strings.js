const STR = {
  id: {
    levels: { SEATS_AVAILABLE: "Ada kursi", STANDING: "Bisa berdiri", CROWDED: "Padat", FULL: "Penuh" },
    areas: { women: "Area khusus wanita", mixed: "Area campuran" },
    banner: "DATA SIMULASI · bukan data Transjakarta asli",
    noData: "Tidak ada data",
    stale: "Data lama",
    estimate: "Perkiraan seluruh bus",
    estimateShort: "Perkiraan",
    min: "mnt",
    doors: d => `Platform ${d}`,
    eta: "Perkiraan tiba",
    now: "Sekarang",
    destination: "Tujuan",
    measuredAt: "Diukur di",
    stopsAway: n => (n === 1 ? "1 halte lagi" : `${n} halte lagi`),
  },
  en: {
    levels: { SEATS_AVAILABLE: "Seats", STANDING: "Standing", CROWDED: "Crowded", FULL: "Full" },
    areas: { women: "Women's area", mixed: "Mixed area" },
    banner: "SIMULATED DATA · not real Transjakarta data",
    noData: "No data",
    stale: "Old data",
    estimate: "Whole-bus estimate",
    estimateShort: "Estimate",
    min: "min",
    doors: d => `Platform ${d}`,
    eta: "Estimated Arrival",
    now: "Now",
    destination: "Destination",
    measuredAt: "Measured at",
    stopsAway: n => (n === 1 ? "1 stop away" : `${n} stops away`),
  },
};

// The nearest lang attribute decides. The bus stop screen is Indonesian, so that is the default.
export const strings = element => STR[element.closest("[lang]")?.lang === "en" ? "en" : "id"];
