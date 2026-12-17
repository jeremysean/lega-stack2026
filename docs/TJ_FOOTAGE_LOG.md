# Public TJ cabin footage for the test set (item 30, #24)

Started 10 Dec 2026 by Jeremy. Rules from plan section 6: evaluation only, never train on it. Neutral scenes only, no incident or harassment clips. Label on clear frames (rule changed 16 Dec, see "Clear frames" below). Frames live in `STACK/resource/tj_footage/` (outside every repo), never in `lega-stack2026`. Log the source URL and timestamp of each frame.

## What the search found

- In-cabin CCTV clips that reach the news are almost all incidents: harassment, crashes, smoke, a driver braking hard. The rules exclude all of them.
- TJ buses carry several cabin cameras. The driver's monitor on an electric bus shows a grid of about nine views, including views from above the aisle and at each door. Drivers check the door views before closing the doors. These clips confirm where TJ points its cameras. The monitor is filmed with a phone, so the frames are too small to label.
- Passenger and bus fan uploads give clear, neutral cabin views from the aisle, from empty to full. Their camera sits at eye level, lower than a ceiling camera. That is the closest public match we have.
- No official TJ channel turned up with cabin footage. The handle `@PTTransJakarta` returns 404.

## Candidate clips

Clips 1 to 5 and 7 to 9 were downloaded on 10 Dec 2026 with Jeremy's approval, at each clip's best quality, into `STACK/resource/tj_footage/raw/`, and deleted after the frames were cut. Clip 6 failed on 10 Dec (YouTube returned HTTP 500 ten times), downloaded on a retry the same night at 1080p, and was deleted on 11 Dec after its frames were cut. Clip 9 was stopped at its first 17 minutes, because it slowed to 120 KB/s. Clips 10 to 12 were only viewed.

| # | Clip | Uploader type | What it shows | Use | Status |
|---|---|---|---|---|---|
| 1 | [Bus naik dari kosong sebentar langsung penuh](https://www.youtube.com/shorts/kzf372FW9ow) | Passenger short | Single bus, aisle view from the rear to the driver, filling from empty to full | Every level in one camera position. Best candidate. | Used, 4 frames |
| 2 | [Suasana sore di dalam bus yang kosong](https://www.youtube.com/shorts/Xjw48dKWWcY) | Bus fan short | Empty bus in the afternoon | Empty bus slice | Used, 3 frames |
| 3 | [Kondisi sepi di TransJakarta 9D](https://www.youtube.com/shorts/x4WDIL3Bkpw) | Passenger short | Quiet bus during office hours | Empty and seats-available frames | Used, 3 frames |
| 4 | [Di dalam TransJakarta 6Q](https://www.youtube.com/shorts/nNdO-Yx3zFw) | Passenger short | Often empty bus | Empty bus slice | Used, 2 frames |
| 5 | [TransJakarta 5C, very crowded night ride](https://www.youtube.com/shorts/lX9z4D4mymY) | Passenger short | Crowded bus at night, Cililitan to Juanda | Full and crowded frames, night lighting | Used, 4 frames |
| 6 | [Full trip koridor 1 with Zhong Tong articulated bus](https://www.youtube.com/watch?v=tLbcYqAT-j4) | Ride vlog, 51 min | Corridor 1, articulated bus, Blok M to Kota | Our demo corridor and bus type. Frames at several loads. | Used, 9 frames |
| 7 | [Koridor 1 Blok M to Kali Besar Barat with Skywell electric bus](https://www.youtube.com/watch?v=NrVhGJZjCnk) | Ride vlog | Corridor 1, new electric single bus | New single bus layout | Used, 10 frames |
| 8 | [Taking a look inside a Transjakarta articulated bus](https://www.youtube.com/watch?v=Wuzl8DuUb1Y) | Bus fan, 5 min | Articulated bus walkthrough | Articulated layout, joint section | Used, 3 frames |
| 9 | [Full trip TJ koridor 9C](https://www.youtube.com/watch?v=VYfh7xIfQag) | Ride vlog | Route 9C, Pinang Ranti to Bundaran Senayan | Extra loads and lighting | Used, 2 frames (first 17 min only) |
| 10 | [CCTV bus listrik Transjakarta berwarna](https://www.youtube.com/shorts/F4HZ8k_vCmA) | Passenger short | Driver's monitor, grid of about nine cabin camera views | Camera positions for the layout profiles. Too small to label. | Viewed |
| 11 | [Driver melihat CCTV sebelum tutup pintu](https://www.youtube.com/shorts/_r5-IPnK3qk) | Passenger short | Driver checks the door cameras before leaving | Door camera position | Viewed |
| 12 | [CCTV di seluruh sudut bus](https://www.youtube.com/shorts/JFiYxPcPA6c) | Passenger short | Driver's monitor filmed from the side | Camera positions only | Viewed |

Target: 30 to 50 frames, about 10 empty, 10 seats available, 10 standing, 10 crowded or full, with both single and articulated buses.

## Excluded

Incident clips seen in the search and left out under the rules: harassment reports (VIVA, Tribun Bekasi, BeritaSatu), a crash with SKK Migas, smoke in a bus (BeritaSatu), a passenger removed for odour (Republika), a driver braking hard, and a head-on crash on the elevated busway (iNews).

## Frame log

40 frames in `STACK/resource/tj_footage/frames/`, named `tj_<clip #>_<mmss>.jpg`. "Load as seen" is Jeremy's first look. The labels for item 12 come from two people.

How faces were blurred, in memory, so no clear frame was written to disk:
1. OpenCV YuNet face detector at two scales.
2. The CrowdHuman head model (`yolo26n_crowdhuman_head.pt`), blurring the face part of each head box and keeping the crown, so heads stay countable.
3. A check of every frame by eye, with hand-drawn boxes for faces both detectors missed (11 frames in the first 31, all 9 clip 6 frames).

Before blurring, the champion (`lega_bus_best.pt`, conf 0.25, imgsz 640) ran on each clear frame. Its head boxes are in `champion_predictions_clear.json` next to the frames, so the blur cannot bias the item 12 result. A later model can only be scored on the blurred frames, and blur halves what the champion finds (see below). Compare a later model with the champion's blurred score only.

| Frame | Clip | Bus | Load as seen | Champion heads (clear frame) |
|---|---|---|---|---|
| tj_01_0002 | 1 | Single | Empty | 2 |
| tj_01_0013 | 1 | Single | Empty | 2 |
| tj_01_0038 | 1 | Single | Seats available | 6 |
| tj_01_0047 | 1 | Single | Standing | 5 |
| tj_02_0000 | 2 | Single | Empty | 0 |
| tj_02_0003 | 2 | Single | Empty | 0 |
| tj_02_0015 | 2 | Single | Empty | 0 |
| tj_03_0001 | 3 | Single, route 9D | Seats available | 1 |
| tj_03_0015 | 3 | Single, route 9D | Seats available | 1 |
| tj_03_0027 | 3 | Single, route 9D | Seats available | 3 |
| tj_04_0002 | 4 | Single, route 6Q | Seats available | 2 |
| tj_04_0007 | 4 | Single, route 6Q | Seats available | 2 |
| tj_05_0013 | 5 | Single, route 5C, night | Full | 0 |
| tj_05_0040 | 5 | Single, route 5C, night | Full | 2 |
| tj_05_0101 | 5 | Single, route 5C, night | Full | 1 |
| tj_05_0103 | 5 | Single, route 5C, night | Full | 2 |
| tj_07_0700 | 7 | Skywell electric single, corridor 1 | Standing | 4 |
| tj_07_1200 | 7 | Skywell electric single, corridor 1 | Standing | 3 |
| tj_07_1400 | 7 | Skywell electric single, corridor 1 | Crowded | 4 |
| tj_07_1600 | 7 | Skywell electric single, corridor 1 | Crowded | 2 |
| tj_07_2000 | 7 | Skywell electric single, corridor 1 | Standing | 5 |
| tj_07_2400 | 7 | Skywell electric single, corridor 1 | Standing | 2 |
| tj_07_2800 | 7 | Skywell electric single, corridor 1 | Standing | 3 |
| tj_07_4900 | 7 | Skywell electric single, corridor 1 | Seats available | 2 |
| tj_07_5000 | 7 | Skywell electric single, corridor 1 | Seats available | 2 |
| tj_07_5300 | 7 | Skywell electric single, corridor 1 | Seats available, women's area in view | 0 |
| tj_08_0315 | 8 | Zhong Tong articulated | Empty | 0 |
| tj_08_0420 | 8 | Zhong Tong articulated | Empty, view through the joint | 0 |
| tj_08_0446 | 8 | Zhong Tong articulated | Empty, women's area in view | 0 |
| tj_09_0300 | 9 | Articulated, route 9C | Seats available | 2 |
| tj_09_0345 | 9 | Articulated, route 9C | Seats available | 6 |
| tj_06_0730 | 6 | Zhong Tong articulated, corridor 1 | Seats available | 11 |
| tj_06_0800 | 6 | Zhong Tong articulated, corridor 1 | Seats available | 6 |
| tj_06_1030 | 6 | Zhong Tong articulated, corridor 1 | Seats available | 7 |
| tj_06_1600 | 6 | Zhong Tong articulated, corridor 1 | Crowded | 8 |
| tj_06_1630 | 6 | Zhong Tong articulated, corridor 1 | Crowded | 11 |
| tj_06_1920 | 6 | Zhong Tong articulated, corridor 1 | Standing | 7 |
| tj_06_2150 | 6 | Zhong Tong articulated, corridor 1 | Full | 10 |
| tj_06_2900 | 6 | Zhong Tong articulated, corridor 1, evening | Crowded | 5 |
| tj_06_3620 | 6 | Zhong Tong articulated, corridor 1, evening | Standing | 4 |

By load: 8 empty, 14 seats available, 8 standing, 10 crowded or full. By bus: 26 single, 14 articulated.

Clip 6 frames were picked from a scan of the whole trip, one frame every 10 s, counted in memory. The bus was busiest between minutes 15 and 22. Three candidates were dropped because they showed the street or a station, not the cabin.

**First signal for item 12.** The champion finds far fewer heads than the frames show, for example 2 to 5 heads in standing frames with 10 or more people in view. These frames are filmed by hand at eye level, and the champion trained on ceiling CCTV. This is the unseen-layout result Judge 1 asked for. Report it as its own row.

**First count, 11 Dec.** Claude counted the visible heads in all 40 blurred frames, as a first estimate before the two-person labels. Visible heads only: people fully hidden behind others are not counted, so the true number of passengers is higher. The champion ran on the clear frames, and again on the blurred frames to measure the blur.

| Load as seen | Frames | Visible heads per frame | Champion, clear | Found | Champion, blurred | Found |
|---|---|---|---|---|---|---|
| Empty | 8 | 0.6 | 0.5 | 80% | 0.5 | 80% |
| Seats available | 14 | 6.9 | 3.6 | 53% | 1.8 | 26% |
| Standing | 8 | 9.8 | 4.1 | 42% | 2.5 | 26% |
| Crowded or full | 10 | 10.2 | 4.5 | 44% | 2.3 | 23% |
| All | 40 | 7.0 | 3.3 | 47% | 1.8 | 26% |

On ceiling CCTV (XiamenBus test, 222 frames) the champion finds 90% of heads. At eye level it finds 47%, and fewer as the bus fills, because the people nearest the camera hide the rest. Its count stays near 4 from seats available to crowded, so at eye level it cannot tell those loads apart. Blur cuts what it finds to 26%. Per-frame counts are in `tj_head_counts_ai_first_pass.csv` next to the frames.

**Women's area in the footage.** `tj_08_0446` shows the "Ruang Khusus Wanita" sign and red seats at the front section of an articulated bus. `tj_07_5300` shows the pink "Ruang Khusus Perempuan" sign at the front of a single bus. Both match section 4 of [TJ_PUBLIC_DATA.md](TJ_PUBLIC_DATA.md): the women's area runs from the driver to the middle door.

## Clear frames

Jeremy decided on 16 Dec to label on clear frames, which replaces the old "blur before labelling" rule (plan section 6). The engine sees clear frames in production, and on these frames the champion finds 47% of visible heads when clear and 26% when blurred, so a blurred test understates it.

Rules for clear frames:
- They stay in `STACK/resource/tj_footage/frames_clear/` on one local disk, outside every repo. They go to nobody outside the team.
- They are deleted after the Final. The blurred frames stay for the champion's blurred baseline and for anything shown outside the team, including the deck and the video.
- `docs/tj_clear_frames.sha256` holds the SHA-256 of every clear frame, so a label can always be tied to the exact image after the files are gone.
- No raw clip is kept. Each frame was cut from the video stream at its timestamp, and any window file was deleted right after.

87 clear frames exist:
- 40 are clear twins of the blurred frames, with the same file names. Compared as small grey images, the median match is 0.99. The lowest is `tj_03_0001` at 0.45, where the handheld camera moved between the two cuts of the same second.
- 47 are new, from clips 13 to 18. One planned frame, `tj_17_0109`, could not be cut.

| # | Clip | Uploader | What it shows | Frames |
|---|---|---|---|---|
| 13 | [Corridor 5 full trip, Zhong Tong DMR](https://www.youtube.com/watch?v=aJTFRTfYEtE) | Wira Citywalk, ride vlog | Articulated bus. Seats available, then standing, then nearly empty. | 13 |
| 14 | [Full trip corridor 1, Blok M to Kota](https://www.youtube.com/watch?v=uIsHIk87AiY) | WiseChoice POV, ride vlog | Single bus, mostly seated, masks worn | 7 |
| 15 | [Articulated bus, corridor 9, rush hour](https://www.youtube.com/watch?v=VTVJTCKhGss) | OHH BUSWAY, ride vlog | Mostly seats available and empty, a few standing near the door | 10 |
| 16 | [New electric bus ride](https://www.youtube.com/watch?v=lc3Mo5hYBmU) | Daffa HV, ride vlog | Electric bus, empty to a few passengers | 7 |
| 17 | [T11, "desak-desakan"](https://www.youtube.com/watch?v=q-bxb5SsFdg) | Pak Cik Baim, passenger video | Packed cabin, shaky, with captions | 5 |
| 18 | [Corridor 7C at night](https://www.youtube.com/watch?v=WPAo96YuHWg) | Maulana Mahendra, ride vlog | Heads seen from behind, dark | 5 |

The clips were picked from titles, then 10 s previews, then a 144p scan of each for stretches at each load. They were looked at and rejected: `I8nXY6J2HMU` and `NkbWc4W5gC0` (no cabin), `fgQDj3kYct8`, `zPIZDBmGUDc` and `vJ1uWf0G3UU` (intercity buses, not TJ), `SB7AyLjlhOI` (a cinema). Marginal and not used: `KZcFDtoNNDw`, `rH_BZ2oS2i4`, `nWibzsZ8FXw` and the two news pieces `DTT2X6IMN5U` and `zLI6TGDKnvk`.

## Still open

1. Jeremy labelled all 87 clear frames on 17 Dec with `label_tool/label_clear.html`, and 72 are scored. 15 were skipped as blurry, duplicate or unusable. A second labeller is still needed for kappa. `engine/benchmarks/merge_tj_labels.py` builds the slice from the exports.
2. Articulated frames at high load: clip 6 adds 6 standing, crowded or full frames on corridor 1. No empty articulated frame on corridor 1 yet.
