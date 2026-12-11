# Who already shows crowding to passengers

Written 12 Dec 2026 by Jeremy. Purpose: what passengers in Jakarta and elsewhere can already see about how full a vehicle is, for the deck and for judges' questions. Grades follow the trust rules in `TJ_PUBLIC_DATA.md`. Most sources here are news reports (grade C), so the deck says "reported" and never quotes them as the only source for a claim.

## 1. Jakarta

| Service | What passengers see | How it is measured | Status we could confirm | Grade |
|---|---|---|---|---|
| KRL Commuter Line (KAI Commuter), C-Access app | Crowding per carriage, crowding per station, train positions | Not stated in the reports | App launched Dec 2023 as the rebrand of KRL Access. Reports from Nov 2023 say carriage crowding is in the app. A Sept 2024 report says carriage crowding in C-Access and Google Maps was still planned for 2025. Station crowding and train positions are described in 2026 guides. Carriage crowding in Dec 2026 is unconfirmed. | C |
| LRT Jabodebek (KAI) | Crowding of stations, platforms and each train, in three colours (green quiet, yellow normal, red busy) | CCTV cameras with image processing that counts people per area, in stations and trainsets | Trial from Aug 2024, then in full operation. About six monitors per station: two at the entrance for station crowding, two inside for platform crowding, two on each platform for train crowding. In 2024 it was not in an app. Monitors inside the train cars are not described in any source we found (see section 1.1). | C |
| MRT Jakarta | No official crowding information found | | Nothing found in our searches. A third-party schedule app lets passengers share station crowding by hand. | C |
| Transjakarta, TJ app and Google Maps | Bus positions and arrival estimates | GPS | TJ app live. TJ data in Google Maps since July 2024. No crowding information found. | A (Google and TJ announcement) |
| Third-party TJ apps and sites (live maps, trip planners) | Bus positions or routes | TJ data | None show crowding | B (public code) |

### 1.1 LRT Jabodebek details

- **Where it shows:** the reports describe monitors in stations. A team member remembers crowding on the monitors inside the cars. No source we found confirms this, so the deck does not claim it until someone takes a photo.
- **Accuracy in practice:** a railway enthusiast site tested the trial in Aug 2024. It saw a train shown as empty while it was full, and screens that did not show the latest data. This shows why Lega reports a confidence with each reading and why it tests on unseen camera views (#6).

## 2. Elsewhere

| Service | What passengers see | Grade |
|---|---|---|
| New York MTA, TrainTime app (commuter rail) | How crowded each car is | A (MTA page) |
| Singapore LTA DataMall | Real-time and forecast platform crowding per MRT and LRT station, as an open API | A (LTA guide) |

## 3. What this means for Lega

1. Crowding information is something Jakarta passengers already know from rail. KAI Commuter shows it per carriage and LRT Jabodebek per train.
2. LRT Jabodebek counts people from CCTV with image processing, the same idea Lega uses. An Indonesian operator already runs it in service, which answers "does camera counting work here?".
3. The LRT trial also shows the risk. A wrong "empty" sends passengers into a full train, so judges may ask how Lega checks its own accuracy. Our answer is the benchmark results, the confidence on each reading, and the unseen-view tests.
4. For Transjakarta buses we found no crowding information anywhere, from TJ, Google Maps or third parties. The deck can say "no Transjakarta channel shows how full the next bus is", with this note as its source.
5. Lega adds two things the rail examples do not show: the women's area as its own level, and readings attached to each bus's arrival estimate at the bus stop.

## 4. Still open

1. Someone with C-Access checks whether carriage crowding shows today, and screenshots it for the deck.
2. Check whether LRT Jabodebek crowding is online now (lrtjabodebek.kai.id or its app).
3. Photograph an LRT Jabodebek in-car monitor and confirm whether it shows crowding.

## Sources

- Kompas, C-Access carriage crowding, Nov 2023: https://www.kompas.com/tren/read/2023/11/26/170000065/penumpang-krl-bakal-bisa-cek-kepadatan-gerbong-via-aplikasi-c-access?page=all
- Bisnis, KAI Commuter and Google on carriage crowding, Sept 2023: https://ekonomi.bisnis.com/read/20230915/98/1695420/gandeng-google-penumpang-krl-bisa-cek-kepadatan-gerbong-pakai-aplikasi
- Bisnis, C-Access launch and carriage crowding, Nov 2023: https://ekonomi.bisnis.com/read/20231124/98/1717795/super-apps-c-acces-segera-meluncur-pengguna-krl-bisa-cek-kepadatan-gerbong
- Kompas, carriage crowding planned for 2025, Sept 2024: https://money.kompas.com/read/2024/09/26/090000926/tahun-depan-penumpang-krl-bisa-cek-kepadatan-gerbong-pakai-aplikasi-c-access
- ERA.id, carriage crowding in C-Access: https://era.id/news/142578/cek-kepadatan-gerbong-krl-lewat-c-access
- Tempo, crowd detection at LRT Jabodebek: https://www.tempo.co/ekonomi/kai-pasang-alat-deteksi-kepadatan-penumpang-di-lrt-jabodebek-16383
- Kompas, checking LRT Jabodebek crowding, Oct 2024: https://www.kompas.com/tren/read/2024/10/20/093000065/kini-calon-penumpang-bisa-cek-kepadatan-lrt-jabodebek-begini-caranya
- Kompas TV, LRT crowd detection lets passengers choose a less crowded car: https://www.kompas.tv/regional/546322/lrt-jabodebek-punya-crowd-detection-system-penumpang-bisa-pilih-gerbong-tak-padat
- Railway Enthusiast Digest, LRT trial of crowding screens, Aug 2024: https://redigest.web.id/2024/08/lrt-jabodebek-ujicobakan-layar-pemantau-kepadatan-peron-dan-kereta/
- seketika.com, crowd detection per car and station: https://www.seketika.com/crowd-detection-system-inovasi-terbaru-lrt-jabodebek-penumpang-dapat-cek-kepadatan-di-setiap-gerbong-dan-stasiun
- detikFinance, choosing a quieter LRT train: https://finance.detik.com/infrastruktur/d-7589281/pakai-sistem-ini-penumpang-lrt-jabodebek-bisa-pilih-kereta-yang-sepi
- Kontan, checking LRT Jabodebek crowding in real time: https://regional.kontan.co.id/news/cara-cek-kepadatan-stasiun-dan-kereta-lrt-jabodebek-secara-realtime
- Google, Transjakarta real-time data in Google Maps: https://blog.google/intl/id-id/products/explore-get-answers/informasi-real-time-transjakarta-kini-tersedia-di-google-maps/
- Jakarta Post, TJ app bus tracking, Sept 2024: https://www.thejakartapost.com/indonesia/2024/09/24/transjakarta-launches-new-app-with-accurate-bus-tracking
- Jadwal KRL MRT LRT app (shared station crowding): https://play.google.com/store/apps/details?id=com.suhal.commuterline_schedule&hl=en_US
- MTA apps: https://www.mta.info/guides/apps
- LTA DataMall API guide: https://datamall.lta.gov.sg/content/dam/datamall/datasets/LTA_DataMall_API_User_Guide.pdf
