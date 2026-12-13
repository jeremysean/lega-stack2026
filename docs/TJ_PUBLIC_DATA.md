# What public data tells us about Transjakarta

Written 10 Dec 2026 by Jeremy. Purpose: the facts we can use for the contract, the bus registry, the simulator and the deck, with where each came from. It uses public sources and the facts cited from TJ's written answer.

## Trust rules

| Grade | Meaning | Sources in this note |
|---|---|---|
| A | Published by Transjakarta or the Jakarta government | TJ written answer (PPID, 1 Dec 2026), TJ GTFS feed, TJ passenger figures, Pergub DKI Jakarta 2/2024 (SPM) |
| B | Open reference that cites its sources and can be checked | Wikipedia (Indonesian and English), OpenStreetMap, Mendeley Data with a DOI |
| C | A single news report, or a figure we could not read at the source | Used only where marked, and never as the only source for a number in the deck |
| Excluded | Synthetic, unclear origin, or built on synthetic data | Kaggle "Transjakarta transaction" dataset, the UIB Telcomatics paper that uses it, Wikipedia mirror sites |

Where a grade B or C figure conflicts with grade A, grade A wins.

## 1. Bus types and capacity

**Capacity per bus type (grade A).** From the TJ written answer, point 5. In every row, seats plus hand grips equal capacity.

| Code | Seats | Hand grips | Capacity |
|---|---|---|---|
| SB | 29 | 36 | 65 |
| MB | 17 | 13 | 30 |
| AB | 40 | 75 | 115 |
| MAXI | 41 | 38 | 79 |
| LE | 38 | 26 | 64 |

**Crowding limit in the minimum service standard (grade A).** Pergub DKI Jakarta No. 2 Tahun 2024 sets the minimum service standard (SPM) for Transjakarta. It was signed on 2 Jan 2024 and replaces Pergub 33/2017 and its 2019 amendment. Its annex, under Kenyamanan (comfort), item b "Kepadatan" (density), says that passengers in a bus may not exceed the maximum carrying capacity for the bus type (single, maxi, articulated), with the limit "Maksimal 100%". It gives no limit in persons per m² inside the bus.

What this settles for Lega:
- FULL starts at 100% of TJ's capacity for the bus type. This matches the SPM limit.
- The STANDING to CROWDED cutoff at half the hand grips stays our own choice. Neither TJ nor the SPM gives a figure for it.

Other SPM points that support the proposal:
- Every bus stop needs at least 2 TV displays with accurate bus arrival times, and the same information in a mobile or web app. Lega adds a crowding level to this information.
- Buses must carry CCTV as a security standard (Pasal 12). Lega counts passengers from these cameras.
- Inside a bus stop, the waiting area may hold at most 4 persons per m² at peak hours and 2 persons per m² off-peak. This limit covers the bus stop, so it does not change the bus levels.
- The SPM evaluates load factor per route but gives no target value for it.

**What the codes most likely mean (our reading, TJ has not confirmed).** No public source defines the codes. The Indonesian Wikipedia fleet page splits the fleet into these categories, which line up with the five codes:

| Code | Likely category | Length of example models (Wikipedia) |
|---|---|---|
| SB | Single bus (bus tunggal), the main BRT bus | 12 m (Mercedes-Benz OH 1526, OH 1626) |
| AB | Articulated bus (bus gandeng) | 18 m (Zhongtong LCK6180GC) |
| MAXI | Extra-large bus (bus ekstra besar) | 14 m (Mercedes-Benz OC 500) |
| MB | Medium bus (bus sedang) | 7 m (Mitsubishi Colt FE84G) |
| LE | Low-entry or low-floor city bus, mostly on non-BRT routes | 12 m (Scania K250UB) |

Two cautions:
- "MB" is also the fleet number prefix of the operator Mayasari Bakti (for example MB 1601 to MB 1656). In the TJ capacity table it is a bus type.
- Older news figures (85 for a single bus, 120 to 160 for an articulated bus, 100 for a maxi) predate TJ's table. The simulator's `data/sim.json` still uses 85 and should move to the table.

**Doors (grade B).** Articulated buses have three pairs of doors. Other single buses have two pairs. This sets where cameras and door counters go in each layout.

**Total fleet (grade B).** 4,079 buses in July 2020, across articulated, large, double-decker, medium and small buses.

**Buses operating (grade A, Satu Data Jakarta citing BPS).** 4,639 buses in May 2026, up from 4,589 in April 2026 and 4,590 in May 2025.

**Model specs read at the source (grade C, one news report each).**

| Model | Length | Width | Wheelbase | Seats | Capacity | Source |
|---|---|---|---|---|---|---|
| BYD K9 electric | 12,000 mm | 2,550 mm | 6,100 mm | 31 to 40, by layout | Not stated | Tempo, 6 Jul 2020 |
| Zhong Tong 6180GC articulated | 18 m | Not stated | Not stated | Not stated | 175 | Kompas, 17 Oct 2019 |

The 175 for the Zhong Tong is a maker's figure. TJ's table gives 115 for an articulated bus, and Lega uses TJ's table. The BYD width and length set the floor size for a 12 m layout profile. Body builder sites (Laksana, Tentrem) give no seat counts for TJ buses, and Nusantara Gemilang has no official site.

## 2. Corridor 1, the demo corridor

**Route facts (grade B, Indonesian Wikipedia).** Opened 15 January 2004. 15.48 km. 22 stops. Big buses and articulated buses.

**Main trip toward Kota (grade A, TJ GTFS trip `1-R07`, feed dated 20 Nov 2026).** Route `1` "Blok M - Kota", BRT, colour `D62126`. One bus every 360 s all day. 20 stops, 4,093 s (68 min) end to end. Minutes are the scheduled time from the stop before.

| Seq | Platform ID | Station ID | Bus stop | From previous |
|---|---|---|---|---|
| 0 | P00017 | H00014P | Blok M | |
| 1 | G00012 | H00265P | ASEAN | 226 s |
| 2 | G00009 | H00127P | Masjid Agung | 136 s |
| 3 | G00696 | H00023P | Bundaran Senayan | 309 s |
| 4 | G00016 | H00067P | Senayan Bank Jakarta | 196 s |
| 5 | G00017 | H00176P | Polda Metro Jaya | 175 s |
| 6 | G00747 | H00010P | Bendungan Hilir | 207 s |
| 7 | G00690 | H00099P | Karet | 215 s |
| 8 | G00024 | H00047P | Dukuh Atas | 230 s |
| 9 | G00027 | H00251P | Tosari | 286 s |
| 10 | G00034 | H00022P | Bundaran HI Astra | 115 s |
| 11 | G00038 | H00207P | MH Thamrin | 181 s |
| 12 | G00039 | H00267S | Kebon Sirih Arah Utara | 172 s |
| 13 | G00753 | H00131P | Monumen Nasional | 217 s |
| 14 | G00049 | H00277P | Harmoni Arah Utara | 456 s |
| 15 | G00050 | H00279P | Sawah Besar Arah Utara | 176 s |
| 16 | G00053 | H00281P | Mangga Besar Arah Utara | 141 s |
| 17 | G00055 | H00133P | Taman Sari | 134 s |
| 18 | G00057 | H00068P | Glodok | 167 s |
| 19 | G00060 | H00093P | Kali Besar | 354 s |

**Main trip toward Blok M (grade A, trip `1-R08`).** 22 stops, also every 360 s. It starts at Kali Besar and calls at Museum Sejarah Jakarta and Kota, which the northbound trip skips. It also calls at Kejaksaan Agung before Blok M. Every stop has a different platform ID in each direction (Tosari is `G00027` northbound and `G00030` southbound) under one station ID (`H00251P`).

**Other patterns on route 1.** The feed has 18 trip patterns for route 1. Most are short turns such as Blok M to Monumen Nasional or Kali Besar to Bundaran HI, with headways of 900 to 3,400 s. Trip `1-R09` "Blok M - Kota" runs 05:00 to 10:00 on a different path through Pasar Santa, Petamburan and Tomang. The simulator should follow `1-R07` and `1-R08`.

**What this changed in the simulator.** The old `data/route1.json` had 18 stops. It listed Gelora Bung Karno, Sarinah and Bank Indonesia, which are missing from the trip above. It missed Masjid Agung, Senayan Bank Jakarta, MH Thamrin, Kebon Sirih, Taman Sari and Kali Besar. Its travel times were placeholders, and its headway was 240 s where TJ schedules 360 s. The simulator now builds every BRT route from the feed (branch `jeremy/all-brt`).

**What this changes in the contract.** `Reading.stop_id` should hold the GTFS platform ID, because `stop_times` uses it and it encodes the direction. Screens show the station name through the parent station. The scheduled 115 s from Tosari to Bundaran HI Astra confirms the short-run risk in the build plan (section 3.8.1). Item 29 still needs stopwatch times, because the schedule includes dwell time.

**Fleet on corridor 1 (grade B, partly read).** Zhongtong LCK6180GC (DAMRI, articulated), Scania K320IA (Mayasari Bakti and TJ, articulated), Scania K310IB, Mercedes-Benz OH 1526, OH 1626 and OC 500, Skywell NJL6126BEV electric (DAMRI, 2025), Golden Dragon electric (2024), VKTR Tidar HF-12. Several rows are reserve buses that run on weekdays or weekends only. So corridor 1 mixes AB, SB and MAXI buses, which suits the registry demo of three layouts.

**Passenger numbers per corridor (grade A figures, reported by GoodStats from TJ PPID and Satu Data Jakarta).** May 2026, monthly passengers:

| Corridor | Passengers |
|---|---|
| 1 Blok M to Kota | 1.99 million |
| 9 Pinang Ranti to Pluit | 1.89 million |
| 13 Ciledug to Tegal Mampang | 1.31 million |
| 8 Lebak Bulus to Pasar Baru | 1.23 million |
| 2 Pulo Gadung to Monas | 1.03 million |
| 6 Ragunan to Galunggung | 944 thousand |
| 5 Kampung Melayu to Ancol | 940 thousand |
| 3 Kalideres to Monas | 929 thousand |
| 7 Kampung Melayu to Kampung Rambutan | 828 thousand |
| 10 PGC 2 to Tanjung Priok | 735 thousand |

All of Transjakarta carried 35.58 million passengers that month. Corridor 1 averages about 64,000 passengers a day. Deck line: corridor 1 is the busiest corridor in the network.

**Network totals (grade A).**

| Month | TJ passengers | Source |
|---|---|---|
| May 2025 | 33,263,199 | Satu Data Jakarta, citing BPS |
| April 2026 | 37,921,279 | Satu Data Jakarta, citing BPS |
| May 2026 | 35,585,808 | Satu Data Jakarta, citing BPS (6.98% up on May 2025) |
| September 2026 | 39,680,095 | BPS DKI Jakarta, released 2 Nov 2026 |
| October 2025 | 40,360,840 | BPS DKI Jakarta, released 1 Dec 2025 |
| October 2026 | 41,367,318 | BPS DKI Jakarta, released 1 Dec 2026 (2.49% up on October 2025) |

Deck line: Transjakarta carried 41.4 million passengers in October 2026, about 1.3 million a day.

## 3. Routes and stops for the whole network

**TJ GTFS Schedule feed (grade A).** From the MobilityDatabase listing, checked 10 Dec 2026:

- Producer URL: `https://gtfs.transjakarta.co.id/files/file_gtfs.zip`. Marked as the official feed.
- 241 bus routes, agency Transjakarta, time zone Asia/Jakarta.
- Includes route colours, shapes, headsigns, transfers and fares.
- Service dates 15 Jan 2004 to 31 Dec 2027. Latest copy 21 Nov 2026, 2.38 MB zipped.
- MobilityDatabase validation found no errors.
- Licence: CC BY 4.0. TJ's PPID page lists the feed as "GTFS Static Transjakarta © 2026 oleh PT Transportasi Jakarta dilisensikan di bawah CC BY 4.0" (https://ppid.transjakarta.co.id/informasi/berkala, checked 11 Dec 2026). Our extracts in `data/routes/` carry the attribution in `THIRD_PARTY.md`.

**What the downloaded feed holds (grade A, downloaded 10 Dec 2026, files dated 20 Nov 2026).** Kept outside git in `STACK/resource/tj_gtfs/`. The repository keeps only the BRT extracts, and `python -m lega.gtfs` rebuilds them.

- 241 routes: 98 Mikrotrans, 64 Angkutan Umum Integrasi, 31 BRT, 18 Transjabodetabek, 14 Rusun, 13 Royaltrans, 3 Bus Wisata.
- 274 stations and 7,805 stops or platforms.
- 694 trip patterns. Service runs on headways in `frequencies.txt` with no fixed timetable.
- Fares: a flat 3,500 IDR on route 1 (fare `FP`).
- Shapes for drawing each route on a map.
- No bus type or vehicle data. That still comes from the registry.

What we gain: real stop IDs, stop order, trip IDs and route IDs for every route. Our contract fields `stop_id`, `trip_id`, `route_id` and `stop_sequence` should take their values from this feed. This is how Lega covers every route without building its own network database.

**Satu Data Jakarta datasets (grade A, Dinas Perhubungan or PT Transportasi Jakarta as source, licence not stated).** The portal lists 68 items for "Transjakarta". The useful ones:

| Dataset | Grain | Period | Use for Lega |
|---|---|---|---|
| Data Penumpang Bus Transjakarta Tahun 2021 | Passengers per route per month | 2021 | Weight placeholder demand per route |
| Data Penumpang Transjakarta Tahun 2019 | Passengers per route or corridor per month | 2019 | Same, before the pandemic |
| Data Jumlah Penumpang Busway (2014) | Passengers per corridor per month, corridors 1 to 12 | 2014 | History only |
| Data Jumlah Bus yang Beroperasi dan Jumlah Penumpang | Buses and passengers per service type per quarter | Dec 2023 to Jun 2026 | BRT share of the network for the deck |
| Data Halte Transjakarta, Data Lokasi Halte | Bus stop lists | 2023 to 2025 | Not opened yet. Cross-check against GTFS |
| Dashboard Informasi Rute Transjakarta | Route dashboard | 10 Nov 2026 | Not opened yet |

No dataset gives passengers per bus stop. The daily totals dataset is restricted.

**TJ passengers per BRT corridor (grade A, TJ PPID "Data Jumlah Pelanggan Transjakarta", Sept and Oct 2026).** Monthly totals for corridors 1 to 14, copied into `data/corridor_passengers.json`. October: corridor 1 has 2.47 million, corridor 4 has 0.60 million, corridor 8 has 1.43 million, corridor 14 has 0.08 million.

How the simulator uses them (#48), in `lega/gtfs.py`:

1. Average passengers per day per corridor over September and October (61 days, weekends included).
2. Trips per day for each simulated trip, from the headways and hours in `frequencies.txt`.
3. A corridor's passengers per trip is its daily average over the trips of its simulated routes. Variants (9, 9A, 9C, ...) share the corridor equally per trip.
4. The simulator runs peak headways all day, so a daily average would show peak buses nearly empty. The network average is set to the earlier peak placeholder (140 boardings per trip), and corridors keep the square root of their TJ ratio. With the raw ratio, 1-R08 got 416 boardings per trip: every bus read FULL and over 1,000 people waited at one bus stop after 7 simulated hours. On real BRT the busiest corridors run fuller buses and more of them, and our simulator only has the first lever.
5. Each route is capped at what its fleet carries: 4 x 0.5 x the mean capacity of its bus mix (`MAX_PEAK_SHARE`), about 144 boardings per trip for a single-bus fleet and 183 for corridor 1's mix. Above that, queues at the busiest bus stops grow faster than buses clear them.
6. Result: 85 boardings per trip on corridor 14 up to 183 on 1-R08. Route 1-R07, the scripted demo path, keeps its hand-set demand: 140 boardings per trip after its demand scale of 0.4. The other 48 routes are generated.

Stop-level and hour-level demand stay invented. TJ publishes totals per corridor only.

**OpenStreetMap (grade B, data under ODbL, attribution needed).** Volunteers map Transjakarta with route masters, one route per direction, and bus stops tagged `network=Transjakarta` with refs such as `1-5`. Corridor 1: route master 16739342, routes 16738414 and 16739341, routing and stops each rated 3 of 4, last checked 24 June 2024. Use it for bus stop positions and a map background on the operator monitor.

## 4. The women's area

**Position (grade C, four news reports agree, backed by TJ on "every bus").** The women's area is the front of the bus, from the driver to the middle door. Men and other passengers use the middle to the rear.

| Source | What it says |
|---|---|
| detikNews, 10 Dec 2011 | Women sit in front of the main door, men go to the rear |
| detikNews, 22 Dec 2011 | Front section, with the boundary near the middle door. Marked with 15 x 50 cm pink and purple flags reading "Area Khusus Wanita" and stickers on the front windows |
| ANTARA, 23 Dec 2011 | Seats from the front near the driver to the middle door. Applies to all buses and corridors |
| RRI, 10 Sep 2026 | Front of the bus near the main door. Every bus has the area. Policy dates from 2011 |
| transjakarta.co.id, 8 Jan 2026 (grade A) | Every bus has a women's area. Pink women-only buses run on the busiest routes |

No source gives the seat count or share of the bus, and none separates single from articulated buses.

Public cabin footage agrees (grade B, our own frames, see [TJ_FOOTAGE_LOG.md](TJ_FOOTAGE_LOG.md)). An articulated Zhong Tong bus shows the "Ruang Khusus Wanita" sign and red seats in its front section. A Skywell electric single bus on corridor 1 shows the pink "Ruang Khusus Perempuan" sign at the front.

What we gain: the boundary is the middle door. In each engine layout profile, the women's area polygon runs from the driver to the middle door, and the mixed area covers the rest. For an articulated bus that is the front car up to its middle door. We still count its seats from photos.

**Pink women-only bus (grade C, read at the source).**
- Tempo, 21 Apr 2016: articulated, 38 seats, 80 standing, on corridor 1. Its seats face forward. Regular TJ buses have sideways seats.
- Kompas, 24 Jul 2022: the pink bus returns on corridor 3 (Pasar Baru to Kalideres) from 25 Jul 2022, 05.00 to 22.00, with women drivers and attendants.
- Mendeley Data "Observation and passenger interview of public transportation in Jakarta" (grade B, DOI 10.17632/tw6v3pbktj.1, CC BY 4.0, Dyah Sukmaningsih, 2024 to 2025) holds observation photos of Jakarta buses and passenger interviews. It may show bus interiors we can count seats from.

**How we approximate area capacity.** For each layout:

```
area capacity = seats in the area + total hand grips x (standing floor of the area / total standing floor)
```

- Total hand grips: TJ table.
- Seats in the women's area: counted from interior photos of that body type, with the photo source written down.
- Standing floor per area: `standing_area_m2` in the engine layout profile, from the bus length and width.

The two areas add up to TJ's capacity. The README and deck say that area capacities are estimated from public photos.

## 5. What we checked and dropped

| Source | Why dropped |
|---|---|
| Kaggle "Transjakarta - Public Transportation Transaction" | Its own description says the data is simulated |
| UIB Telcomatics paper on clustering bus stops | Cites a "Transjakarta Open Data Portal". Its file `dfTransjakarta-1.xlsx` and columns `tapInStopsName` match the Kaggle simulated dataset |
| katalog.data.go.id 2017 passenger dataset | Did not load on two tries. The same dataset is on Satu Data Jakarta. |
| Wikipedia mirror on p2k.stekom.ac.id | Copy of Wikipedia. We use Wikipedia itself. |
| Zhong Tong capacity of 175 | A maker's figure. TJ's table governs. |
| Body builder pages (Laksana Cityline3, Tentrem Avante, Velocity, Max) | No seat counts for TJ buses. Avante is an intercity coach. |

Crowding information from other operators (KRL, LRT, MRT) is in `CROWDING_ELSEWHERE.md`.

## 6. Still open

1. Count seats from the driver to the middle door in photos for the three demo layouts (older single, new single, older articulated).
2. Confirm the meaning of the five bus type codes if TJ ever replies.

## Sources

- TJ written answer to our PPID information request, received 1 Dec 2026. The letter stays private (plan section 12). The figures used here are quoted in section 1.
- Pergub DKI Jakarta No. 2 Tahun 2024, SPM Layanan Angkutan Umum Transjakarta (JDIH Jakarta): https://jdih.jakarta.go.id/link/download-fulltext/13915
- MobilityDatabase, Transjakarta GTFS: https://mobilitydatabase.org/feeds/gtfs/mdb-1909
- Wikipedia, Transjakarta Koridor 1: https://id.wikipedia.org/wiki/Transjakarta_Koridor_1
- Wikipedia, Armada Transjakarta: https://id.wikipedia.org/wiki/Armada_Transjakarta
- OpenStreetMap wiki, Transjakarta: https://wiki.openstreetmap.org/wiki/Transjakarta
- GoodStats, top 10 corridors May 2026: https://data.goodstats.id/statistic/10-koridor-transjakarta-dengan-jumlah-pengguna-terbanyak-sepanjang-mei-2026-4RhiL
- TJ PPID GTFS page: https://ppid.transjakarta.co.id/pusat-data/data-terbuka/transjakarta-gtfs-feed
- Mendeley Data: https://data.mendeley.com/datasets/tw6v3pbktj/1
- Kompas, pink bus 2022: https://megapolitan.kompas.com/read/2022/07/24/20074141/transjakarta-kembali-operasikan-bus-pink-khusus-wanita-layani-rute-pasar
- Tempo, pink articulated bus 2016: https://bisnis.tempo.co/read/764684/inilah-penampakan-bus-gandeng-transjakarta-khusus-wanita
- Tempo, BYD K9 trial 2020: https://www.tempo.co/arsip/bus-listrik-transjakarta-jalani-uji-coba-lagi-ini-spesifikasinya-604640
- Kompas, bus model comparison 2019: https://otomotif.kompas.com/read/2019/10/17/150505215/komparasi-bus-transjakarta-zhong-tong-scania-dan-mercedes-benz
- detikNews, women's area rule 2011: https://news.detik.com/berita/d-1787780/aturan-baru-naik-transj-perempuan-di-depan-laki-laki-di-belakang
- detikNews, women's area markers 2011: https://news.detik.com/berita/d-1797657/penanda-area-khusus-wanita-dipasang-di-bus-transj-pada-hari-ibu
- ANTARA, women's area 2011: https://www.antaranews.com/berita/289983/ada-area-khusus-wanita-di-busway
- RRI, areas and seats in TJ buses 2026: https://rri.co.id/jakarta/regional/2720302/ini-pembagian-area-dan-kursi-di-bus-transjakarta
- Transjakarta, women and children 2026: https://transjakarta.co.id/berita/wujudkan-transportasi-inklusif-transjakarta-perkuat-ekosistem-ramah-perempuan-dan-anak
- Satu Data Jakarta, May 2026 passengers: https://satudata.jakarta.go.id/statistik-sektoral/detail?kategori=artikel&page_url=penumpang-mrt-lrt-dan-transjakarta-pada-mei-2026-meningkat-dibandingkan-tahun-sebelumnya
- Satu Data Jakarta, 2021 passengers per route: https://satudata.jakarta.go.id/dataset/data-penumpang-bus-transjakarta-tahun-2021
- BPS DKI Jakarta, October 2026: https://jakarta.bps.go.id/id/pressrelease/2026/12/01/170726/perkembangan-transportasi-dki-jakarta-oktober-2026.html
- BPS DKI Jakarta, October 2025: https://jakarta.bps.go.id/id/pressrelease/2025/12/01/151303/perkembangan-transportasi-di-provinsi-dki-jakarta-oktober-2025.html
