# Smart Campus Facility & Study Room Reservation

Đồ án môn Nhập môn Công nghệ Phần mềm (502045), Đại học Tôn Đức Thắng. Ứng dụng Django, PostgreSQL 16, Django REST Framework và giao diện Django Template/Bootstrap/JavaScript.

## Chức năng

- Sinh viên tìm phòng, đặt nhiều giờ liên tục, chọn thiết bị đi kèm và hủy lượt đặt.
- Máy chủ khóa phòng và thiết bị trong transaction để xử lý các lượt đặt đồng thời.
- Lịch phòng polling mỗi 12 giây; thông báo trong ứng dụng polling mỗi 15 giây.
- Vé QR dùng một lần được làm mới mỗi 30 giây. Nhân viên đăng nhập và quét mã tại `/checkin/`.
- Nhân viên quản lý tồn kho thiết bị trên `/admin-resources/`; Django Admin vẫn có thể dùng để quản trị đầy đủ.
- Báo cáo vận hành tại `/admin-dashboard/` và Django Admin tại `/admin/`.

## Chạy bằng Docker Compose

1. Sao chép `.env.example` thành `.env`. Dùng hai secret dài, ngẫu nhiên và khác nhau cho `SECRET_KEY` và `QR_JWT_SECRET` nếu chạy ngoài demo.
2. Chạy `docker compose up --build`.
3. Mở `http://localhost:8000/`. Tài khoản demo: `admin01` / `Admin@12345`; sinh viên `52200001` đến `52200003` / `Student@12345`.

Compose khởi tạo schema, dữ liệu demo và worker tự hết hạn. `runserver` chỉ dành cho demo học tập, không phải cấu hình production.

## Chạy backend cục bộ

Cần Python 3.12 và PostgreSQL 16. Tạo database theo `.env.example`, cài `backend/requirements.txt`, rồi trong thư mục `backend` chạy:

```powershell
python -m pip install -r requirements.txt
python manage.py migrate
python manage.py seed_demo
python manage.py runserver
```

## Kiểm thử

Trong `backend`, chạy unit tests và coverage:

```powershell
coverage run manage.py test tests.unit
coverage report --fail-under=60
```

API integration tests dùng Playwright và cần server đang chạy cùng dữ liệu demo:

```powershell
python -m playwright install chromium
pytest tests/api
```

## CI/CD

`.github/workflows/ci.yml` chạy unit/coverage và API integration trên GitHub Actions. Sau khi CI thành công trên `main`, `master` hoặc tag `v*`, `.github/workflows/cd.yml` build Docker image và phát hành lên GitHub Container Registry (GHCR). Workflow phát hành image; triển khai image lên máy chủ vẫn cần cấu hình của môi trường đích.

## Secret và tài liệu

`.env` đã nằm trong `.gitignore`; chỉ giữ file này trên máy chạy. Không đưa `.env` vào GitHub, zip nộp bài hoặc chia sẻ. Tạo `.env` tại nơi chạy từ `.env.example`; nếu secret từng được chia sẻ, hãy thay secret đó. Các giá trị trong `.env.example` chỉ là placeholder demo.

Tài liệu thiết kế: [ERD](docs/erd.md), [OpenAPI](docs/openapi-spec.yaml), [Báo cáo cuối kỳ](docs/FINAL_REPORT.md).
