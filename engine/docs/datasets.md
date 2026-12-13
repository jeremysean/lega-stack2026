# Datasets

We checked each entry on the dataset's own page on 24 Nov 2026. Git ignores `data/`, where downloads go. "Public" here means a download link that works; "on request" does not count.

## Used

| Dataset | What | Labels | Get it | Licence | Used for |
|---|---|---|---|---|---|
| **CrowdHuman** (Shao et al. 2018), [crowdhuman.org](https://www.crowdhuman.org/) | 24k crowd photos | Head + body boxes | Website | CC-BY-NC-4.0 | Inside the base model: [wesjos/YOLO26n-Crowdhuman-Head-Detection](https://huggingface.co/wesjos/YOLO26n-Crowdhuman-Head-Detection) learned from it |
| **SCUT-HEAD** (Peng et al. 2018), [GitHub](https://github.com/HCIILAB/SCUT-HEAD-Dataset-Release) | 4,405 images; Part A = classroom ceiling cameras, Part B = web images | Head boxes (VOC) | [HF `hieupth/scut_head`](https://huggingface.co/datasets/hieupth/scut_head) (the notebook downloads it), DatasetNinja tar, Kaggle copies | Check the release page before citing | Stage 1 fine-tune (`training/scut_head_finetune.ipynb`) |
| **XiamenBus** ([AIOTGzg/PA-CAE](https://github.com/AIOTGzg/PA-CAE), release v1.0.0, Oct 2026) | 1,108 **city-bus ceiling-CCTV** frames (886 train / 222 test), 352×288, 1–36 people each | Head **points** (`.mat`) + density maps | `python benchmarks/fetch_data.py xiamenbus` (66 MB) | Code licence "does not apply to dataset imagery"; no imagery licence stated | Stage 2 fine-tune (pseudo-boxes) and **the frozen benchmark** (test split) |
| **Mono bus head** ([Roboflow](https://universe.roboflow.com/mono-0ijem/bus-seat-detection-head-only-ksk2u)) | 1,174 fisheye **aisle CCTV** frames from long-distance buses | Head boxes | Roboflow (free account) | CC BY 4.0 | Stage 3 fine-tune (`training/make_publicmix_yolo.py`) |
| **PassengerHead** ([Roboflow](https://universe.roboflow.com/traffic-light-lhgbt/passengerhead)) | 1,879 bus **door-camera** frames, 1–3 people each | Head boxes | Roboflow | CC BY 4.0 | Stage 3 fine-tune |
| **bus-counter** ([Roboflow](https://universe.roboflow.com/eskenders-workspace/bus-counter-bne6l)) | 2,298 front, middle and rear **door-camera** frames | Head boxes | Roboflow | CC BY 4.0 | Stage 3 fine-tune |
| **Bus head detection** ([Roboflow](https://universe.roboflow.com/hihi159753/bus-head-detection-qlwge)) | 313 synthetic 3D renders of crowded cabins (`Screenshot_*`) | Head boxes | Roboflow | CC BY 4.0 | Stage 3 fine-tune (renders only) |
| **head** ([Roboflow](https://universe.roboflow.com/achmad-dzidan-bth73/head-0nbge)) | 1,000 frames from one **Transjakarta bus stop CCTV** camera, day and night | `head` and `hijab` boxes, both used as heads | Roboflow | CC BY 4.0 | Stage 3 fine-tune |

Cite XiamenBus by its repository; its README names no paper.

## Candidates

| Dataset | What | Labels | Get it | Licence | Possible use |
|---|---|---|---|---|---|
| **PHD** (Xu, Zhai, Tian & Wu 2025, *Neurocomputing* 131584), [GitHub](https://github.com/Xujiajing111/PHD) | 3,717 **carriage surveillance** images (2,617 / 550 / 550), 67,215 heads | Head boxes | **Baidu Netdisk only** (link + code in the README); needs a Baidu account | None stated | Best next training set; a second, different-vehicle test set |
| **BusHead** ([Roboflow](https://universe.roboflow.com/yuri-makarenko-rxhmh/bushead)) | 1,684 top-down fisheye frames over a bus door | 1 head class | Roboflow | CC BY 4.0 | Door counter only (wrong angle for the cabin) |
| **Inside Bus View** ([Roboflow](https://universe.roboflow.com/seat-occupancy/inside-bus-view)) | 1,378 frames | Seat `Occupied` / `Unoccupied` | Roboflow | Public domain | Seat-occupancy step |
| **Head Detection (CCTV)** ([Kaggle](https://www.kaggle.com/datasets/hoangxuanviet/head-detection-cctv)) | 743 general CCTV images, 2,102 heads | Head boxes, YOLO | Kaggle | CC BY 4.0 | Small extra training data |
| **CroHD / HT21** ([MOTChallenge](https://motchallenge.net/data/Head_Tracking_21)) | 11,463 frames of dense crowds | Head boxes + tracks | Website | Check site terms | Extra crowd data |

## Ruled out

| Dataset | Reason |
|---|---|
| Intelligent bus CCTV ([Roboflow, Kookmin Univ.](https://universe.roboflow.com/kookmin-university-zri58/intelligent-bus-cctv)) | Staged in-bus action scenes, 14 numbered classes, no head labels |
| human_head_in_bus ([Roboflow](https://universe.roboflow.com/persondetection/human_head_in_bus)) | Labels are `person` / `chair`, despite the name |
| PCDS ([GitHub](https://github.com/shijieS/people-counting-dataset)) | Entering/exiting counts only, no boxes; Baidu-only download |
| PAMELA-UANDES (Velastin et al. 2020, [Sensors 20(21):6251](https://doi.org/10.3390/s20216251)) | Mock-up carriage in a lab; registered research use only |
| Hsu, Chen & Perng 2020 ([Sensors 20(8):2178](https://doi.org/10.3390/s20082178)) | 3,776 bus-interior images, no download found. Cite as method precedent |
| Xu et al. 2026 ([Sensors 26(5):1418](https://doi.org/10.3390/s26051418)) | We could not check data availability; the full text did not load |
| DSAT / Macao (Kim & Wang 2025, [Scientific Data](https://www.nature.com/articles/s41597-025-05660-y)) | Crowding levels per arrival, no images. Cite: an operator already publishes per-bus crowding |

## Rules

- Keep test splits (XiamenBus `test`, later the Transjakarta set) out of training, and pick thresholds on a validation split.
- Keep Kaggle datasets built from these sources **private**.
- Blur faces before a frame goes into git, slides or the video.
