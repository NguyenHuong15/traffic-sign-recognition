# Khối AI

[VNTS v8](https://www.kaggle.com/datasets/maitam/vietnamese-traffic-signs/versions/8) được chuẩn hóa bằng bốn script trong thư mục này. Tập Train có 1.948 ảnh, Validation 559 và Test 279. Giấy phép dẫn xuất là CC BY-SA 4.0. [Nguồn và thay đổi](datasets/SOURCE.md) · [Bảng theo lớp](datasets/class_statistics.csv)

```powershell
python -m pip install -r requirements.txt -r ai/requirements.txt
python -m ai.download_dataset
python -m ai.prepare_dataset --replace
python -m ai.validate_dataset --report ai/datasets/validation_report.json
python -m ai.dataset_statistics
python -m ai.train --epochs 3 --imgsz 320 --fraction .60
python -m ai.tune_model --epochs 5 --imgsz 320 --fraction .85
python -m ai.compare_models ai/runs/vnts-baseline ai/runs/vnts-tuned
```

Chọn checkpoint bằng Validation mAP50–95. Chép `weights/best.pt` của lượt thắng vào `ai/models/` và xuất ONNX với `yolo export model=ai/models/best.pt format=onnx imgsz=320 simplify=False`. [Notebook Colab](notebooks/training.ipynb)

```powershell
python -m ai.evaluate
python -m ai.test_model
python -m ai.benchmark
python -m ai.test_conditions
python -m ai.generate_report
python -m ai.predict docs/demo/anh-mau.jpg --output ket-qua.png
```

Số liệu thực nghiệm nằm trong [results](results/). Đánh giá điều kiện xấu là biến đổi tổng hợp trên ảnh Test độc lập. Bốn mức biển P.127 có ID lớp riêng. Tắt lật ngang, lật dọc để giữ ý nghĩa biển có hướng.
