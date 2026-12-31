# Khối AI

## Bộ phân loại bổ trợ cho YOLO11m

Bản web nạp `weights/vnts-crops.npz` và `weights/vnts-crops.json` cùng `vnts-31-yolo11m.onnx`. Hồi quy logistic đa lớp dùng hướng cạnh, màu và độ sáng trên vùng do YOLO đề xuất. Nếu hai mô hình cùng nhãn và xác suất của bộ phân loại đạt ngưỡng, hệ thống kết hợp hai điểm bằng trung bình nhân có trọng số. Nếu khác nhãn, hệ thống hạ điểm theo mức bất định của YOLO. Tám lớp ngoài bộ 23 lớp giữ nguyên điểm. Ảnh tĩnh chỉ bổ sung khung thuộc 23 lớp khi hai mô hình đồng ý, điểm sau kết hợp từ 0,40 và bộ phân loại đạt 0,80. Ảnh minh họa độc lập được so khớp toàn ảnh với mẫu trong danh mục.

Tái lập từ thư mục gốc sau khi cài thư viện backend, NumPy, scikit-learn và threadpoolctl. Dùng đúng `datasets/split_manifest.csv` và bản sửa nhãn đi kèm. Không chạy lại bước chia tập trước các lệnh này.

```powershell
python -m ai.download_dataset
python -m ai.cache_proposals
python -m ai.train_refiner
python -m ai.evaluate_refiner
```

Lệnh đầu tiên xác minh SHA-256 của VNTS v8. Các lệnh tiếp theo lưu đề xuất YOLO vào `var/refiner`, huấn luyện trên Train rồi chọn hệ số bằng F1 Validation với mức giảm Precision tối đa một điểm phần trăm trên Validation. Lưu lại cặp tệp trọng số trước khi huấn luyện lại vì các lệnh ghi vào thư mục `weights`. [Số liệu và các cấu hình đã thử](results/refiner.json) · [Báo cáo](../docs/danh-gia-nhan-dien.pdf).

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

## Đánh giá mô hình

Traffic AI dùng phát hiện đối tượng để trả về vị trí và lớp của từng biển trên ảnh. Mô hình ban đầu chọn YOLOv8n vì trọng số nhỏ gọn và có thể xuất ONNX để chạy trên CPU. Các khung liên tiếp được gom nhóm trước khi chia tập để hạn chế rò rỉ dữ liệu.

Precision là tỷ phần dự đoán đúng trong các dự đoán. Recall là tỷ phần biển được phát hiện trong các biển có nhãn. mAP50 dùng ngưỡng IoU 0,5. mAP50–95 trung bình qua nhiều mức IoU. Ánh sáng yếu, mưa, mờ, giảm độ phân giải và che một phần hộp được mô phỏng trên ảnh Test độc lập. [So sánh lượt chạy](results/comparison.json) · [Precision, Recall, mAP](results/results.csv) · [Benchmark](results/benchmark.json) · [Kết quả mô phỏng](results/conditions.json)

Bốn mức biển P.127 có ID lớp riêng. Tắt lật ngang, lật dọc để giữ ý nghĩa biển có hướng.

## Bộ dữ liệu VNTS đủ 52 lớp

`var/vnts-full/data.yaml` dùng đủ 52 lớp của VNTS v8 theo thứ tự trong `ai/full_classes.json`. Danh sách hiệu chỉnh trong `ai/label_corrections.json` gồm các khung đã được đối chiếu trên ảnh nguồn. Các bộ 23, 15 và 31 lớp dùng mã lớp riêng, nên chọn đúng tệp cấu hình của bộ đang huấn luyện.

```powershell
python -m ai.prepare_dataset --classes ai/full_classes.json --output var/vnts-full --replace
python -m ai.validate_dataset --dataset var/vnts-full --classes ai/full_classes.json --report var/vnts-full/validation_report.json
python -m ai.dataset_statistics --dataset var/vnts-full --classes ai/full_classes.json
python -m ai.train --data var/vnts-full/data.yaml --profile tuned --name vnts-full
```

Tập Train có đủ 52 lớp. Một số biển chỉ xuất hiện trong cùng một nhóm khung hình, nên báo cáo kiểm tra liệt kê các lớp thiếu mẫu độc lập ở Validation và Test.

## Mô hình triển khai VNTS v2

Docker và lệnh dự đoán mặc định dùng [vnts-v2.onnx](weights/vnts-v2.onnx). Trọng số bắt đầu từ YOLOv8n của Ultralytics, sau đó tinh chỉnh trên VNTS v8. Tập Train bổ sung tối đa 20 ảnh cận cảnh mỗi lớp, cắt từ các ảnh Train đã gắn nhãn và cập nhật tọa độ cho các biển lọt vào khung. Validation và Test dùng nguyên ảnh và nhãn gốc của các tập tương ứng. [Nguồn dữ liệu](datasets/SOURCE.md) · [Giấy phép mô hình](weights/AGPL-3.0.txt)

API ảnh tĩnh dùng thêm lớp `stop sign` từ [YOLOv8n COCO](weights/coco-yolov8n.onnx) để nhận diện `R.122`. Bản ONNX được xuất từ `yolov8n.pt` bằng `yolo export model=yolov8n.pt format=onnx imgsz=480 opset=17 simplify=False`.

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

## Mô hình bổ sung cho ảnh tĩnh

[Danh sách 15 lớp ứng viên](expansion_classes.json) lấy nhãn từ bản VNTS v8 gốc. Bộ dữ liệu bổ sung có 739 ảnh Train, 207 ảnh Validation và 103 ảnh Test. Script gom các khung gần trùng trước khi chia tập. Một số lớp chỉ xuất hiện trong cùng một nhóm ảnh, nên cần thêm cảnh độc lập để đánh giá các lớp đó.

```powershell
python -m ai.prepare_dataset --classes ai/expansion_classes.json --output var/vnts-expansion
python -m ai.validate_dataset --dataset var/vnts-expansion --classes ai/expansion_classes.json
python -m ai.train --data var/vnts-expansion/data.yaml --model yolov8n.pt --epochs 8 --imgsz 320 --batch 16 --device 0 --freeze 7 --profile tuned --threads 4 --no-amp --name vnts-expansion-320
python -m ai.augment_dataset --dataset var/vnts-expansion --classes ai/expansion_classes.json --out var/vnts-expansion-closeups --per-class 16
python -m ai.train --data var/vnts-expansion-closeups/data.yaml --model ai/runs/vnts-expansion-320/weights/best.pt --epochs 4 --imgsz 416 --batch 12 --device 0 --freeze 7 --profile tuned --threads 4 --no-amp --name vnts-expansion-416
yolo export model=ai/runs/vnts-expansion-416/weights/best.pt format=onnx imgsz=416 opset=17 simplify=False
Copy-Item ai/runs/vnts-expansion-416/weights/best.onnx ai/weights/vnts-expansion.onnx
```

API ảnh tĩnh nạp mô hình bổ sung từ `ai/weights/vnts-expansion.onnx`. Các lớp có trường `min_score` trong danh sách ứng viên được bật. Kết quả bổ sung phải đạt cả ngưỡng riêng của lớp và ngưỡng người dùng chọn. Với cùng một biển, kết quả bổ sung có độ tin cậy tối thiểu 80% có thể thay một nhãn ở mức tối đa 50%. Biển STOP đã xác nhận được ưu tiên.

Bản 416 px học thêm từ 230 ảnh cận cảnh cắt riêng trong tập Train. Ba lớp được bật là P.111, P.139 và W.205b. Tập Test của hai lớp sau mỗi lớp có hai biển, nên kết quả của các lớp này cần thêm ảnh thực tế để đo ổn định hơn. [Số liệu kiểm tra ONNX](results/expansion-deployment.json)

## Đối chiếu với notebook YOLO11m

Notebook Kaggle `yolo11n-vn-traffic-sign-detection` dùng YOLO11m ở 640 px và huấn luyện 50 epoch. Checkpoint [best.pt](weights/best.pt) là bản từ phiên bản 6 trên Kaggle khớp số liệu lưu trong notebook. API dùng [bản ONNX](weights/vnts-yolo11m-v6.onnx) xuất từ cùng checkpoint, với thứ tự 52 lớp đối chiếu theo `classes_vie.txt` và mã lớp lấy từ `classes.txt` của VNTS v8. [Notebook trên Kaggle](https://www.kaggle.com/code/tuesdaymatched/yolo11n-vn-traffic-sign-detection)

API ảnh dùng YOLO11m để đề xuất khung, rồi đối chiếu nét chữ số hoặc biểu tượng trong khung với hình tham chiếu. Biển xanh có chữ và mũi tên được trả về ở cấp nhóm chỉ dẫn khi đặc điểm nhìn thấy chỉ đủ cho mức đó. [Hình tham chiếu](sign_faces/SOURCE.md)

## Mô hình YOLO11m 31 lớp

Lượt huấn luyện `vnts-31-yolo11m` bắt đầu từ `ai/weights/best.pt` và đối chiếu mã lớp VNTS để giữ đúng trọng số của từng biển. Tập dữ liệu gộp 23 lớp gốc với 8 lớp bổ sung, giữ nguyên các tập của ảnh cũ. Lượt này chạy 2 epoch với kích thước 416 px trên 2.001 ảnh Train và 638 ảnh Validation. [ONNX](weights/vnts-31-yolo11m.onnx)

Trên 282 ảnh Test chạy theo luồng video và camera, precision tăng từ 62,2% lên 84,4% và recall tăng từ 40,5% lên 71,9% tại ngưỡng 0,25 và IoU 0,5. Checkpoint khởi tạo cũng học từ VNTS v8 nên có thể từng thấy một phần tập Test trong lượt huấn luyện gốc. [Báo cáo theo mã biển](results/vnts-31-retraining.json)

Đặt `BACKEND_MODEL_PATH=ai/weights/vnts-31-yolo11m.onnx` cho video và camera. Đặt `BACKEND_IMAGE_MODEL_PATH=ai/weights/vnts-v2.onnx` để ảnh tĩnh dùng bộ kiểm tra hiện tại và bổ sung lớp mới khi kết quả YOLO11m đạt ngưỡng và không trùng khung đã nhận diện. [Cấu hình chạy trên máy](../README.md)
