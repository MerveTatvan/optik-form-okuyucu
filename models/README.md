# İsteğe bağlı YOLO modeli

Sistem bu klasörde `yolov8n.onnx` bulursa, **optik form olmayan** bir görsel yüklendiğinde
görselde ne olduğunu da söyler (ör. "Görselde tespit edilenler: insan, cep telefonu").
Form doğrulamanın kendisi modelsiz çalışır (`omr/validator.py`).

Modeli bir kez, internete bağlı bir bilgisayarda hazırlayın:

```bash
pip install ultralytics
yolo export model=yolov8n.pt format=onnx imgsz=640 opset=12
cp yolov8n.onnx models/
```

Başka bir yol kullanmak için: `OMR_YOLO_MODEL=/yol/model.onnx python main.py web`
Model dosyası `.gitignore` ile depoya eklenmez (~12 MB).
