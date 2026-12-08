# data/

Datasets go here, and git ignores them (size, licences, faces). `docs/datasets.md` lists sources and licences.

```
data/xiamenbus/XiamenBus/      python benchmarks/fetch_data.py xiamenbus   (frozen benchmark: test split)
data/xiamenbus_yolo/           python training/make_xiamenbus_yolo.py      (pseudo-box training set)
data/tj_like/images/ + labels.csv   Transjakarta-like test set, hand-labelled; template benchmarks/tj_like_labels_template.csv,
                               scored by python benchmarks/eval_levels.py (test only: never train on it)
data/scut-head/                optional copy; the Kaggle notebook downloads SCUT-HEAD itself when you attach none
```
