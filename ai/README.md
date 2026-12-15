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

## Mô hình triển khai VNTS v2

Docker và lệnh dự đoán mặc định dùng [vnts-v2.onnx](weights/vnts-v2.onnx). Trọng số bắt đầu từ YOLOv8n của Ultralytics, sau đó tinh chỉnh trên VNTS v8. Tập Train bổ sung tối đa 20 ảnh cận cảnh mỗi lớp, cắt từ các ảnh Train đã gắn nhãn và cập nhật tọa độ cho các biển lọt vào khung. Validation và Test dùng nguyên ảnh và nhãn gốc của các tập tương ứng. [Nguồn dữ liệu](datasets/SOURCE.md) · [Giấy phép mô hình](weights/AGPL-3.0.txt)

Từ checkpoint 320 px đã tạo ở trên, tái huấn luyện ở 512 px trên GPU rồi xuất ONNX. Mỗi giai đoạn lấy checkpoint sau epoch thứ hai. Hai lượt dùng lịch học lần lượt là 15 và 6 epoch. Ultralytics đặt tên checkpoint sau epoch thứ hai là `epoch1.pt`.

```powershell
python -m ai.train --model ai/models/best.pt --epochs 15 --imgsz 512 --batch 8 --device 0 --freeze 0 --profile tuned --threads 4 --name vnts-warm-512 --save-period 1
python -m ai.augment_dataset --out var/vnts-closeups --per-class 20
python -m ai.train --model ai/runs/vnts-warm-512/weights/epoch1.pt --data var/vnts-closeups/data.yaml --epochs 6 --imgsz 512 --batch 16 --device 0 --freeze 0 --profile tuned --threads 4 --name vnts-closeups-512 --save-period 1
yolo export model=ai/runs/vnts-closeups-512/weights/epoch1.pt format=onnx imgsz=512 simplify=False
```

Dùng lệnh dưới đây sau khi cài thêm `backend/requirements.txt` để đo đúng đường suy luận ảnh của API trên tập Test. Lệnh đối chiếu mã lớp và tọa độ khung, và dùng cùng ngưỡng tin cậy cho mọi ảnh. Lượt đo trước và sau đều có trọng số VTSR trong thư mục `models/`. [Kết quả trước và sau](results/detection-accuracy.json)

```powershell
python -m ai.evaluate_deployment --model ai/weights/vnts-v2.onnx --threshold .25 --still-image --out var/vnts-v2-test.json
```
