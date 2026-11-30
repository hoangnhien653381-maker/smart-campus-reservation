# BÁO CÁO ĐỒ ÁN CUỐI KỲ

## Smart Campus Facility & Study Room Reservation Platform

**Môn học:** Nhập môn Công nghệ Phần mềm – 502045
**Đơn vị:** Trường Đại học Tôn Đức Thắng
**Phiên bản:** 1.0 · **Ngày:** 26/11/2026

## Tóm tắt

Đồ án thuộc lĩnh vực vận hành giáo dục đại học (Higher Education Operations), xây dựng nền tảng đặt phòng học và quản lý cơ sở vật chất thông minh trong khuôn viên. Sinh viên tra cứu lịch phòng polling mỗi 12 giây, đặt nhiều giờ liên tục và chọn thiết bị đi kèm. Nhân viên quét vé QR tại phòng bằng camera; backend kiểm tra token dùng một lần. Nhân viên quản lý thiết bị qua giao diện web, còn quản trị viên theo dõi tỷ lệ sử dụng và vi phạm check-in. Hệ thống dùng Django 5, Django REST Framework, PostgreSQL 16, Django Template, Bootstrap 5 và JavaScript thuần.

Thiết kế tập trung vào ngăn hai giao dịch đặt cùng phòng cùng thời điểm, giới hạn quyền truy cập lượt đặt theo chủ sở hữu, và chống tái sử dụng token check-in. Phần đặt phòng khóa dòng phòng trong transaction; token QR được tiêu thụ bằng một câu lệnh cập nhật có điều kiện trong transaction.

## Chương 1. Tổng quan và đặc tả yêu cầu

### 1.1 Bài toán

Phòng học nhóm và không gian tự học thường được quản lý bằng lịch rời rạc hoặc quy trình thủ công. Người học khó biết thời điểm nào còn trống, trong khi quản trị viên khó phát hiện đặt trùng và lượt đặt không được sử dụng. Hệ thống cung cấp một lịch đặt tập trung, kiểm soát xung đột ở máy chủ và ghi nhận việc check-in.

### 1.2 Người dùng và yêu cầu người dùng

| Mã | Vai trò | Yêu cầu |
|---|---|---|
| UR-01 | Sinh viên | Đăng nhập bằng tài khoản trường và tra cứu tình trạng phòng theo ngày, giờ. |
| UR-02 | Sinh viên | Đặt một hay nhiều giờ liên tục, giữ thiết bị đi kèm và nhận phản hồi khi có xung đột. |
| UR-03 | Sinh viên / nhân viên | Xem, hủy lượt đặt; nhân viên quét vé QR để ghi nhận check-in. |
| UR-04 | Nhân viên / quản trị viên | Quản lý tồn kho thiết bị theo phòng, khóa/mở phòng và xem báo cáo vận hành. |
| UR-05 | Quản trị viên / vận hành | Tự động giải phóng lượt đặt quá hạn, ghi nhận vi phạm và bảo toàn tính toàn vẹn dữ liệu. |
| UR-06 | Sinh viên | Nhận và xem thông báo khi đặt, hủy, check-in hoặc lượt đặt quá hạn; đánh dấu thông báo đã đọc. |

### 1.3 Phạm vi

Phạm vi gồm xác thực JWT, lịch phòng polling, đặt nhiều giờ liên tục, giữ thiết bị có khóa tồn kho, thông báo polling trong ứng dụng, quản lý thiết bị qua web và Django Admin, quét QR bằng camera, worker tự hết hạn, Docker Compose, CI và phát hành Docker image qua CD. Đặt phòng giới hạn trong giờ hoạt động 07:00–21:00 theo múi giờ Việt Nam. Tài khoản, phòng và thiết bị mẫu được tạo bằng `seed_demo`, không dùng làm tài khoản production.

## Chương 2. Kiến trúc hệ thống và thiết kế Backend (M2)

### 2.1 Kiến trúc phân tầng

```mermaid
flowchart LR
    UI[Django Templates + Vanilla JS] --> API[DRF Views: Thin Controller]
    API --> SVC[reservations/services.py: Imperative Shell]
    SVC --> RULES[reservations/rules.py: Functional Core]
    SVC --> ORM[Django ORM / Models]
    ORM --> PG[(PostgreSQL 16)]
    API --> AUTH[JWT Authentication / Permissions]
    WORKER[expire_overdue worker] --> SVC
    ADMIN[Django Admin] --> ORM
```

View nhận request, xác thực dữ liệu và định dạng response. `services.py` điều phối transaction, ORM và quy tắc. `rules.py` chỉ chứa các hàm thuần `is_overlapping` và `is_expired`, không đọc cơ sở dữ liệu hoặc đồng hồ hệ thống. Django Admin và worker dùng chung lớp dữ liệu/nghiệp vụ.

### 2.2 Chống đặt trùng bằng Pessimistic Locking

`create_reservation` mở `transaction.atomic()`, lấy dòng `Room` bằng `select_for_update()` rồi kiểm tra trạng thái phòng và reservation đang `CONFIRMED` hoặc `CHECKED_IN`. Nếu có khoảng thời gian giao nhau, dịch vụ ném `FunctionalException` mã 409; nếu không thì tạo lượt đặt trong transaction đó.

Hai request cho cùng phòng cùng lúc sẽ cạnh tranh trên một dòng phòng. Request thứ hai chờ khóa được giải phóng, rồi chạy truy vấn reservation trong transaction PostgreSQL mới ở mức cô lập mặc định `READ COMMITTED`. Vì vậy, nó nhìn thấy reservation đã commit của request thứ nhất và trả 409. Khung giờ chạm biên không giao nhau theo `start_a < end_b and end_a > start_b`.

### 2.3 Phantom Read và phạm vi bảo đảm

Nếu chỉ truy vấn reservation để tìm dòng giao nhau, giao dịch khác có thể chèn thêm dòng phù hợp sau truy vấn đầu tiên. Khóa các dòng reservation hiện có không ngăn được dòng mới chưa tồn tại. Thiết kế khóa dòng `Room` làm điểm đồng bộ ổn định: mọi luồng tạo đặt phòng của ứng dụng khóa cùng phòng trước khi truy vấn khoảng giờ. Request kế tiếp chỉ truy vấn sau khi request trước commit, nên phát hiện dòng mới ở `READ COMMITTED`.

Bảo đảm này áp dụng cho các đường ghi tuân theo service. Mã SQL hoặc mã ứng dụng bỏ qua khóa phòng có thể phá vỡ quy tắc; cần giữ mọi thao tác tạo reservation đi qua service. Có thể bổ sung exclusion constraint PostgreSQL ở phiên bản tiếp theo để tăng cường ràng buộc tại tầng dữ liệu.

### 2.4 API và ngoại lệ

Các endpoint nghiệp vụ (bao gồm tra cứu thiết bị và thông báo) cùng `/health` được mô tả trong `docs/openapi-spec.yaml`. `FunctionalException` biểu diễn lỗi nghiệp vụ với HTTP 409 mặc định hoặc mã 4xx cụ thể; `SystemException` biểu diễn lỗi hạ tầng HTTP 503. DRF dùng `custom_exception_handler` để chuẩn hóa response theo dạng `{ "error": { "message": ..., "code": ... } }`.

## Chương 3. Thiết kế Cơ sở dữ liệu và Bảo mật (M3)

### 3.1 Mô hình dữ liệu

Hệ thống có bảy model nghiệp vụ: `Room`, `HardwareResource`, `Reservation`, `ReservationResource`, `QRCheckInToken`, `Violation`, `Notification`; người dùng tái sử dụng model `auth_user` của Django. `ReservationResource` ghi số lượng thiết bị được giữ theo lượt đặt. Service khóa thiết bị, kiểm tra tồn kho hoạt động trong khoảng giờ và tạo lượt đặt cùng các giữ chỗ trong một transaction. ERD và đối chiếu Class Diagram nằm trong [docs/erd.md](erd.md).

Các khóa ngoại nghiệp vụ dùng `CASCADE`, thể hiện vòng đời phụ thuộc: xóa phòng xóa thiết bị và reservation liên quan; xóa lượt đặt xóa thiết bị đã giữ cùng sự kiện liên quan. Nhân viên có thể thêm/cập nhật thiết bị tại `/admin-resources/`; Django Admin vẫn cung cấp giao diện quản trị đầy đủ.

### 3.2 Mật khẩu và JWT

`BCryptSHA256PasswordHasher` đứng đầu danh sách hasher Django, các hasher mặc định còn lại được giữ để kiểm tra và nâng cấp hash cũ. Access JWT có thời hạn 60 phút; endpoint đăng nhập trả thêm username và `is_staff` cho điều hướng giao diện. `SECRET_KEY` và `QR_JWT_SECRET` phải được cấu hình riêng qua biến môi trường hoặc `.env`; `.env` bị loại khỏi Git và Docker build context, không đưa file này vào gói chia sẻ/nộp bài.

### 3.3 Vé QR dùng một lần

Khi mở vé, backend tạo JWT HS256 có `jti`, reservation ID, user ID và thời hạn 30 giây, đồng thời lưu `jti` vào `QRCheckInToken`. Khi check-in, backend xác minh chữ ký và thời hạn, sau đó chạy cập nhật có điều kiện tương đương:

```sql
UPDATE reservations_qrcheckintoken
SET used_at = :current_time
WHERE jti = :jti AND used_at IS NULL AND expires_at > :current_time;
```

Chỉ request cập nhật đúng một dòng mới được tiếp tục. Trong cùng transaction, backend khóa reservation, xác nhận chủ token trùng chủ reservation, trạng thái còn `CONFIRMED` và thời điểm hiện tại nằm từ giờ bắt đầu đến 15 phút sau đó. Sinh viên chỉ dùng được vé của mình; staff được phép quét vé tại quầy/kiosk. Trang QR của sinh viên chỉ hiển thị mã, không có nút gửi check-in hay ô dán token.

### 3.4 Chống IDOR

Các endpoint xem lượt đặt cá nhân, hủy và lấy QR giới hạn queryset bằng `user=request.user` trước khi lấy đối tượng. Nếu ID tồn tại nhưng không thuộc người gọi, API trả 404 như trường hợp không tồn tại, tránh tiết lộ dữ liệu tài khoản khác. Check-in yêu cầu JWT đăng nhập; sinh viên bị giới hạn theo chủ vé, staff được phân quyền để thao tác tại chỗ.

## Chương 4. Thiết kế Giao diện và Trải nghiệm người dùng (M1)

### 4.1 Năm màn hình và thông báo dùng chung

1. **Đăng nhập:** gọi API JWT, lưu access token và vai trò trong `localStorage`, rồi điều hướng theo vai trò.
2. **Tra cứu phòng:** xem lịch 14 slot tự làm mới mỗi 12 giây; chọn giờ bắt đầu, thời lượng liên tục và số lượng thiết bị còn.
3. **Lượt đặt của tôi:** xem thời gian, thiết bị đã giữ, trạng thái, mở vé QR hoặc hủy.
4. **Vé QR:** hiển thị mã có thời hạn 30 giây; sinh viên đưa mã cho nhân viên quét tại phòng.
5. **Quét check-in (`/checkin/`):** nhân viên bật camera và quét mã; API kiểm tra quyền staff ở backend.
6. **Quản lý thiết bị (`/admin-resources/`):** staff thêm thiết bị hoặc cập nhật số lượng và trạng thái.
5. **Báo cáo quản trị:** chọn khoảng ngày, xem tỷ lệ lấp đầy và sinh viên có vi phạm quá hạn. Chuông thông báo trên thanh điều hướng dùng chung cho các trang đã đăng nhập, hiển thị số chưa đọc và làm mới theo chu kỳ.

Thông báo được lưu trong database khi lượt đặt được xác nhận, hủy, check-in thành công hoặc bị hết hạn. Frontend tải danh sách của tài khoản hiện tại, thăm dò theo chu kỳ do API trả về và gọi endpoint đánh dấu đã đọc. Thông báo không thay thế email/SMS/push; phạm vi hiện tại là thông báo trong ứng dụng.

### 4.2 Xử lý lỗi và nguyên lý UI

Màu sắc đi kèm nhãn trạng thái, bảng lịch cuộn ngang trên màn hình nhỏ, biểu mẫu có nhãn và thông báo lỗi ngay cạnh thao tác. Khi đặt phòng nhận 409, modal giữ nguyên lựa chọn và dữ liệu form, hiển thị thông báo tiếng Việt rồi tải lại lịch để chọn slot khác. Hủy có xác nhận; nút gửi bị khóa tạm thời để tránh gửi lặp.

Giao diện dùng Django Template, Bootstrap CDN và JavaScript thuần vì ứng dụng nhỏ, chạy cùng origin và không cần chuỗi build frontend riêng. `api.js` tập trung gắn Bearer token, xử lý 401, chuẩn hóa lỗi và cung cấp mock mode. `localStorage` phù hợp demo học tập; triển khai thực tế cần đánh giá XSS, Content Security Policy và cách lưu token an toàn hơn.

## Chương 5. Kiểm thử, CI/CD và Triển khai (M4)

### 5.1 Chiến lược kiểm thử

- `SimpleTestCase` kiểm tra biên giao nhau, lồng nhau, trùng hoàn toàn, rời nhau và thời điểm đúng 15 phút / trễ một giây.
- Django `TestCase` kiểm tra QR hợp lệ dùng một lần, hết hạn, token sai và tiến trình hết hạn tạo đúng một vi phạm.
- Playwright Async API kiểm tra tra cứu phòng, thiết bị đi kèm/trả tồn kho khi hủy, quyền cập nhật thiết bị, thông báo, xác thực/phân quyền, staff quét QR và đặt đồng thời. Bài concurrency gửi hai request cùng lúc cho một slot và lặp 20 vòng, kỳ vọng mỗi vòng một 201 và một 409.
- GitHub Actions chạy unit suite trên PostgreSQL 16 và chặn build nếu coverage thấp hơn 60%. Job API cài Chromium, migrate, seed dữ liệu demo, khởi chạy Django, kiểm tra `/health`, rồi chạy Playwright.

Luồng QR e2e thành công cần chạy trong giờ hoạt động; test tự bỏ qua nếu chạy ngoài cửa sổ 07:00–21:00. Unit tests kiểm tra hạn token độc lập với thời gian thực. Kết quả cũ trong báo cáo không xác nhận các thay đổi hiện tại; cần chạy lại unit và API tests sau khi triển khai chúng. CI/CD workflow chỉ có kết quả sau khi push lên GitHub Actions.

### 5.2 Docker Compose

Compose khởi chạy ba container: `db` dùng PostgreSQL 16 Alpine, healthcheck và volume bền vững; `web` migrate, seed demo và chạy Django; `worker` lặp lệnh `expire_overdue`. Compose dùng `runserver` chỉ cho demo học tập. Triển khai thật cần server WSGI/ASGI phù hợp, secret an toàn, TLS, giám sát và backup.

### 5.3 Traceability Matrix

| Yêu cầu UR | UI | Yêu cầu hệ thống SR | Endpoint / chức năng | Test case |
|---|---|---|---|---|
| UR-01 | Đăng nhập, Tra cứu phòng | SR-01: xác thực JWT; SR-02: trả slot theo ngày | `POST /api/v1/auth/login`; `GET /api/v1/rooms/available` | `test_TC_ROOM_SEARCH_01`; auth 401 |
| UR-02 | Modal đặt phòng, thời lượng, thiết bị | SR-03: khóa phòng/thiết bị, kiểm tra giao nhau và giữ số lượng | `POST /api/v1/reservations`; `GET /api/v1/rooms/available` | `test_TC_BOOKING_CONCURRENCY_02`; `test_hardware_inventory_and_persistent_notifications` |
| UR-03 | Lượt đặt, Vé QR, Quét check-in | SR-04: cô lập dữ liệu; SR-05: QR 30 giây dùng một lần, staff quét tại phòng | `GET /reservations/me`; `POST /reservations/{id}/cancel`; `GET /reservations/{id}/qr`; `POST /checkin/qr` | `test_auth_admin_permission_and_idor`; `test_TC_QR_CHECKIN_VALIDATE_03`; `test_issue_and_consume_token_once` |
| UR-04 | Quản lý thiết bị, Django Admin, Báo cáo | SR-06: quản lý tồn kho và phân quyền staff | `GET/POST /api/v1/rooms/resources`; `PATCH /api/v1/rooms/resources/{id}`; `GET /api/v1/admin/reports` | `test_hardware_inventory_and_persistent_notifications`; `test_auth_admin_permission_and_idor` |
| UR-05 | Trạng thái và phản hồi vận hành | SR-07: worker idempotent, ghi vi phạm và hoàn tất lượt check-in | `expire_overdue` management command | `test_TC_CRON_AUTO_RELEASE_04`; unit coverage |
| UR-06 | Chuông thông báo dùng chung | SR-08: lưu thông báo theo người dùng, đếm chưa đọc, đánh dấu đã đọc và che giấu đối tượng của người khác | `GET /api/v1/notifications/me`; `POST /api/v1/notifications/{id}/read` | `test_hardware_inventory_and_persistent_notifications`; kiểm tra IDOR thông báo |

### 5.4 Ngoài phạm vi ba tuần

Thời lượng đồ án không bao gồm rate limiting theo tài khoản/IP, quy trình Break-Glass có kiểm soát và audit chuyên biệt, hay load test xác nhận thông lượng 200 TPS. Thông báo chỉ trong ứng dụng, chưa có email/push hay lời nhắc trước giờ bắt đầu. Tài khoản được tạo bằng seed/admin; chưa có đăng ký, đổi mật khẩu hay thu hồi token logout phía server. Thiết bị chưa được theo dõi từng món bằng số serial hoặc phiếu sửa chữa. CD phát hành image lên GHCR nhưng chưa tự triển khai lên máy chủ đích.

## Kết luận

Đồ án hiện thực luồng đặt phòng xuyên suốt từ giao diện tới PostgreSQL, có điểm tuần tự hóa giao dịch để chống đặt trùng, bảo vệ quyền sở hữu reservation, QR ngắn hạn dùng một lần và tiến trình tự giải phóng. Bộ test và CI mô tả các tiêu chí chấp nhận có thể lặp lại. Dùng ngoài môi trường học tập cần thay secret demo, thay `runserver`, bổ sung hardening vận hành và chạy kiểm thử tải/bảo mật chuyên sâu.

## Phụ lục A. Chú giải chi tiết và hướng dẫn thực hiện

Phụ lục này diễn giải các thuật ngữ và quyết định thiết kế trong báo cáo bằng ngôn ngữ thực hành. Mỗi mục nêu nơi xem mã, việc cần làm và cách nhận biết kết quả đúng. Nhóm có thể dùng nó để đọc báo cáo, chạy demo và chuẩn bị phần thuyết trình.

### A.1 Luồng tổng thể: một lần đặt phòng đi qua đâu?

Hãy hình dung sinh viên bấm một nút trên trang web. Request đi theo đường sau:

```text
Trình duyệt
  → Django Template + JavaScript
  → DRF View (nhận request, kiểm tra đăng nhập)
  → Serializer (kiểm tra dữ liệu đầu vào)
  → services.py (thực hiện quy tắc và transaction)
  → Django ORM / models.py
  → PostgreSQL
  → response JSON quay lại trình duyệt
```

Trong repo, giao diện nằm dưới `backend/web/`; endpoint và serializer nằm ở `backend/reservations/views.py` và `serializers.py`; logic đặt phòng nằm ở `services.py`; dữ liệu nằm ở `reservations/models.py` và `rooms/models.py`. Hãy lần theo đúng thứ tự này khi tìm lỗi: kiểm tra trình duyệt gửi field nào, serializer nhận field nào, service dùng tên đối số nào, rồi đối chiếu tên cột trong model.

### A.2 Chương 1 – biến yêu cầu thành việc có thể kiểm chứng

`UR` là viết tắt của User Requirement, tức điều người dùng cần làm được. `SR` trong bảng truy vết là System Requirement, tức hành vi cụ thể hệ thống phải cung cấp để đáp ứng UR. UR mô tả nhu cầu; SR biến nhu cầu đó thành chức năng kỹ thuật có thể kiểm thử.

| Yêu cầu | Hiểu đơn giản | Cách demo để chứng minh |
|---|---|---|
| UR-01 | Sinh viên đăng nhập rồi tìm phòng theo ngày. | Đăng nhập tài khoản sinh viên, mở Phòng học, chọn ngày và xem lưới slot. |
| UR-02 | Hai người không được cùng giữ một phòng trong cùng giờ. | Gửi hai request cùng phòng/cùng giờ; bài concurrency lặp 20 lượt và mỗi lượt mong đợi một 201, một 409. |
| UR-03 | Người dùng chỉ xem/hủy/vào vé của chính mình. | Đăng nhập hai sinh viên; sinh viên A gọi hủy/QR với ID của B thì nhận 404. |
| UR-04 | Quản trị viên quản lý phòng và xem báo cáo. | Đăng nhập `admin01`, đổi trạng thái phòng trong `/admin/`, xem `/admin-dashboard/`. |
| UR-05 | Hệ thống tự giải phóng chỗ khi sinh viên không check-in. | Chạy worker một lần và xem reservation quá hạn chuyển trạng thái, đồng thời có Violation. |
| UR-06 | Sinh viên xem và quản lý thông báo nghiệp vụ. | Đặt phòng, mở chuông thông báo, đánh dấu đã đọc; thử dùng tài khoản khác để xác nhận API trả 404. |

**Phạm vi** có nghĩa là nhóm xác định điều gì được làm trong thời gian đồ án và điều gì chưa làm. Giờ đặt được giới hạn từ 07:00 đến 21:00 theo `Asia/Ho_Chi_Minh`; worker và QR đã có. Rate limiting, Break-Glass và tải 200 TPS được ghi ngoài phạm vi để tránh trình bày chúng như tính năng đã hoàn thành.

### A.3 Chương 2 – kiến trúc phân tầng

#### Thin Controller

`View` là điểm vào HTTP. Một view tốt chỉ đọc request, gọi serializer/service, rồi trả response. Nó không nên tự viết toàn bộ truy vấn và quy tắc nghiệp vụ vì khi đó logic khó dùng lại và khó test. Ví dụ `ReservationCollectionView.post()` kiểm tra dữ liệu bằng serializer rồi gọi `create_reservation(...)`.

#### Imperative Shell và Functional Core

- **Imperative Shell** (`reservations/services.py`) được phép gọi database, mở transaction, lấy giờ hiện tại và thay đổi model.
- **Functional Core** (`reservations/rules.py`) chỉ nhận đầu vào rồi tính kết quả. `is_overlapping()` chỉ so sánh bốn thời điểm; `is_expired()` so sánh giờ hiện tại với mốc bắt đầu cộng thời gian ân hạn.

Tách hai phần này giúp test quy tắc giờ mà không dựng database. Khi thêm quy tắc mới, hãy tự hỏi: phép tính nào có thể là hàm thuần thì đặt trong `rules.py`; bước nào cần ORM hoặc transaction thì điều phối trong `services.py`.

#### Các thuật ngữ đồng thời

- **Transaction** là nhóm thao tác được commit cùng nhau hoặc rollback cùng nhau. `transaction.atomic()` bao phần khóa phòng, kiểm tra trùng và tạo lượt đặt.
- **Pessimistic Locking** là khóa trước dòng dữ liệu mà giao dịch có thể tranh chấp. Ở đây khóa dòng `Room`, nên mọi lượt đặt vào cùng phòng phải xếp hàng.
- **`select_for_update()`** phát lệnh SQL khóa dòng đã chọn cho tới khi transaction kết thúc. Giao dịch khác muốn khóa cùng dòng sẽ phải chờ.
- **`READ COMMITTED`** là mức cô lập mặc định PostgreSQL: mỗi câu query nhìn thấy dữ liệu đã commit trước khi câu query đó bắt đầu. Sau khi request thứ hai chờ khóa, query kiểm tra lịch của nó nhìn thấy lượt đặt request thứ nhất vừa commit.
- **Phantom Read** là tình huống query lần đầu không thấy dòng xung đột, rồi giao dịch khác chèn một dòng mới thỏa điều kiện. Chỉ khóa các reservation đang tồn tại không khóa được dòng chưa tồn tại. Khóa dòng cha `Room` tạo điểm đồng bộ kể cả khi phòng chưa có reservation nào.

Ví dụ hai request A và B cùng đặt Room 1 lúc 09:00–10:00:

```text
A khóa Room 1 → A thấy chưa có lịch → A tạo reservation → A commit và nhả khóa
B chờ Room 1 ───────────────────────────→ B lấy được khóa
B truy vấn lại lịch → thấy reservation A → trả HTTP 409
```

Điều kiện overlap là `start_a < end_b and end_a > start_b`. Vì dùng `<` và `>`, hai lượt 09:00–10:00 và 10:00–11:00 chỉ chạm biên, không bị xem là trùng. Mọi đường tạo reservation phải gọi service này; ghi trực tiếp SQL hoặc bỏ qua khóa Room sẽ phá vỡ bảo đảm.

### A.4 Chương 2 – cách đọc API và mã HTTP

API là giao diện JSON giữa JavaScript và Django. `docs/openapi-spec.yaml` là bản mô tả; `urls.py` nối URL với view; serializer mô tả field vào/ra.

| HTTP | Ý nghĩa trong đồ án | Ví dụ |
|---|---|---|
| 200 | Request thành công. | Tải danh sách phòng hoặc báo cáo. |
| 201 | Tạo tài nguyên mới thành công. | Đặt phòng mới. |
| 400 | Dữ liệu đầu vào hoặc trạng thái thời gian không hợp lệ. | `end_time` trước `start_time`; QR hết hạn. |
| 401 | Chưa đăng nhập hoặc access token không hợp lệ. | Gọi API phòng khi thiếu Bearer token. |
| 403 | Đã đăng nhập nhưng không có quyền vai trò/chủ thể. | Sinh viên gọi báo cáo admin; người khác gửi token check-in. |
| 404 | Tài nguyên không có trong phạm vi người gọi. | Sinh viên A thao tác reservation của B. |
| 409 | Xung đột nghiệp vụ. | Slot vừa được người khác đặt hoặc trạng thái không cho phép. |
| 503 | Dịch vụ/hạ tầng tạm thời không sẵn sàng. | Mã lỗi mà `SystemException` đại diện. |

Response lỗi được bọc theo dạng `{"error":{"message":"...","code":409}}`; JavaScript trong `web/static/web/js/api.js` đọc message để hiện cho người dùng. Khi thêm endpoint, cập nhật đồng thời `reservations/urls.py`, view/serializer, OpenAPI và test tương ứng.

### A.5 Chương 3 – giải nghĩa ERD, khóa và CASCADE

- **Model** là lớp Django ánh xạ tới một bảng. `Room` mô tả phòng; `HardwareResource` kiểm kê thiết bị theo phòng; `Reservation` mô tả lượt đặt; `QRCheckInToken` lưu `jti` đã phát hành; `Violation` lưu lần không check-in đúng hạn; `Notification` lưu thông báo và thời điểm đọc.
- **PK (Primary Key)** định danh duy nhất một dòng, thường là `id`.
- **FK (Foreign Key)** trỏ từ một bảng sang dòng của bảng khác, ví dụ `Reservation.room_id` trỏ tới `Room.id`.
- **UK (Unique Key)** cấm giá trị trùng; tên phòng và QR `jti` có UK.
- **`auth_user`** là bảng người dùng có sẵn của Django. Dùng lại bảng này tránh tự tạo hệ thống mật khẩu/tài khoản thứ hai.
- **Index tổng hợp** `(room, start_time, end_time)` giúp tìm lịch của cùng phòng trong khoảng thời gian cần kiểm tra. Index tăng tốc truy vấn nhưng không tự chống đặt trùng; việc chống trùng đến từ transaction và khóa Room.
- **`CASCADE`** nghĩa là khi xóa đối tượng cha, Django/database xóa các bản ghi phụ thuộc. Ví dụ xóa một Room sẽ xóa reservation liên quan. Đây là lựa chọn đơn giản cho đồ án; hệ thống thật cần cân nhắc lưu lịch sử/audit thay vì xóa dữ liệu nghiệp vụ.
- **Composition** trong Class Diagram diễn tả đối tượng con có vòng đời phụ thuộc đối tượng cha. Cơ sở dữ liệu hiện thực quan hệ này bằng FK và `ON DELETE CASCADE`.

Để kiểm tra sơ đồ, mở `docs/erd.md` cạnh `reservations/models.py` và `rooms/models.py`: mỗi FK trên ERD phải tương ứng một `ForeignKey` trong model; mỗi trường được liệt kê phải tồn tại trong model/migration.

### A.6 Chương 3 – mật khẩu, access token và QR

#### Mật khẩu và JWT đăng nhập

Mật khẩu không được lưu nguyên văn. Django nhận mật khẩu, băm bằng `BCryptSHA256PasswordHasher`, rồi chỉ lưu chuỗi hash ở cột `auth_user.password`. Khi đăng nhập, Django băm/đối chiếu chuỗi người dùng vừa nhập với hash.

JWT đăng nhập là vé để gọi API:

1. `POST /api/v1/auth/login` nhận username/password.
2. Backend trả `access`, `refresh`, `username`, `is_staff`.
3. Frontend gửi `Authorization: Bearer <access>` ở các request sau.
4. Access token hết hạn sau 60 phút; `refresh` có vòng đời dài hơn để có thể mở rộng cơ chế cấp access mới.

JWT không mã hóa password và không thay thế hash password. `SECRET_KEY` ký token đăng nhập Django; `QR_JWT_SECRET` ký vé QR. Hai secret phải khác nhau và giữ trong `.env`/secret store, không commit vào Git.

#### QR một lần

Các chữ viết tắt:

- **JWT** là JSON Web Token có chữ ký, backend có thể kiểm tra token có bị sửa hay không.
- **`jti`** là mã định danh riêng cho từng token. QR được làm mới sẽ có `jti` mới.
- **TTL** là thời gian sống; QR ở đây có TTL 30 giây.
- **Atomic Conditional Update** là một câu `UPDATE ... WHERE ...` duy nhất chỉ đánh dấu token nếu chưa dùng và chưa hết hạn. Database chỉ cho một request cập nhật đúng một dòng; request quét lại nhận 0 dòng và bị từ chối.

Luồng chạy trong code:

1. `issue_qr_token()` tạo JWT và một dòng `QRCheckInToken`.
2. `verify_qr_token()` xác minh chữ ký/exp và cập nhật `used_at` có điều kiện.
3. `checkin_with_qr()` trong cùng transaction kiểm tra người dùng, trạng thái reservation và cửa sổ check-in.
4. Nếu check-in không hợp lệ, transaction rollback nên token không bị tiêu thụ nhầm. Nếu hợp lệ, reservation chuyển `CONFIRMED` → `CHECKED_IN`.

**Vì sao 30 giây?** QR là bearer token: ai cầm token có thể thử gửi token. Thời hạn ngắn giới hạn thời gian token bị lộ có thể sử dụng. API yêu cầu đăng nhập; sinh viên chỉ dùng vé của mình, còn staff được phép quét vé tại chỗ. Bài kiểm thử tương ứng là `tests/unit/test_qr.py` và `test_TC_QR_CHECKIN_VALIDATE_03`.

#### IDOR

**IDOR (Insecure Direct Object Reference)** là lỗi cho phép sửa một ID trên URL để xem/sửa dữ liệu của người khác. Ví dụ A biết `/reservations/22/cancel`; nếu view chỉ gọi `Reservation.objects.get(pk=22)`, A có thể hủy reservation của B.

Cách phòng trong code là lọc trước: `Reservation.objects.filter(user=request.user)` rồi mới tìm ID. Nếu không khớp, trả 404. Vì thế, đừng chỉ kiểm tra quyền ở giao diện JavaScript; phải áp dụng filter và permission trên backend. Bài `test_auth_admin_permission_and_idor` chứng minh 401, 403 và 404 cho các trường hợp khác nhau.

### A.7 Chương 4 – diễn giải các màn hình và cách thao tác

1. **Đăng nhập (`/login/`)**: gửi thông tin tới endpoint login. Nếu thành công, access token được lưu ở `localStorage`; `is_staff` dùng để điều hướng, còn quyền thật vẫn do backend kiểm tra. Sau đăng nhập, thanh điều hướng tải thông báo và làm mới theo khoảng thời gian API cung cấp.
2. **Tra cứu (`/rooms/`)**: chọn ngày; mỗi dòng là phòng, mỗi cột là một giờ 07:00–21:00. Lịch polling mỗi 12 giây. Modal cho chọn thời lượng liên tục và thiết bị; số lượng còn lại được tính theo các giờ đã chọn. Staff cập nhật tồn kho tại `/admin-resources/` hoặc Django Admin.
3. **Lượt của tôi (`/my/`)**: gọi API chỉ trả reservation của người đang đăng nhập. Nút Hủy hỏi xác nhận trước khi gửi `POST`; nút QR xuất hiện với reservation `CONFIRMED`.
4. **Vé (`/qr/<id>/`)**: gọi API lấy token, vẽ QR bằng qrcodejs và đếm ngược. Sinh viên đưa mã cho nhân viên quét tại phòng; check-in chỉ hợp lệ từ giờ bắt đầu đến 15 phút sau đó.
5. **Quét check-in (`/checkin/`)**: staff bật camera để quét QR; backend kiểm tra quyền staff và chỉ ghi nhận token hợp lệ, chưa dùng.
5. **Báo cáo (`/admin-dashboard/`)**: giao diện kiểm tra cờ staff để điều hướng, nhưng endpoint `/admin/reports` mới là lớp bảo vệ thực sự bằng `IsAdminUser`.

#### Màu và lỗi 409

Xanh lá = còn trống; đỏ = đã có reservation giao với slot; vàng = phòng bảo trì. Màu luôn đi cùng chữ để không phụ thuộc riêng vào nhận biết màu.

409 nghĩa là dữ liệu hợp lệ về cú pháp nhưng không thể thực hiện do trạng thái/xung đột. Ví dụ hai sinh viên cùng mở trang thấy slot xanh; người đến sau gửi request thì backend trả 409. Modal không bị đóng và lựa chọn vẫn còn; JavaScript tải lại lịch để người dùng chọn slot mới. Đây là xử lý race condition thân thiện, không phải lỗi server.

#### Vì sao không dùng React?

Django Template trả HTML cùng origin với API; Bootstrap cung cấp layout/component phổ biến; vanilla JS dùng `fetch` cho request. Quy mô đồ án nhỏ nên cách này tránh thêm Node, bundler và CORS. Khi frontend phát triển lớn hơn, có thể đánh giá framework riêng; đó là thay đổi kiến trúc chứ không chỉ thay CSS.

### A.8 Chương 5 – chạy dự án từ thư mục được chia sẻ

#### Cách khuyến nghị: Docker Compose

Cần Docker Desktop đang chạy. Tại thư mục gốc repo, tạo file `.env` từ mẫu nếu chưa có; thay hai secret bằng hai giá trị dài và khác nhau. `.env` không nên gửi qua Git; mỗi thành viên tự tạo file riêng.

```powershell
Copy-Item .env.example .env
docker compose up --build
```

Chờ log web cho biết server chạy ở cổng 8000, rồi mở `http://localhost:8000/`. Compose tự chạy migrate và `seed_demo`; không cần tạo database hoặc gọi seed thủ công lần đầu. Tài khoản demo: sinh viên `52200001` / `Student@12345`; admin `admin01` / `Admin@12345`.

Các lệnh test chạy từ terminal thứ hai trong thư mục gốc, khi container `web` đang chạy:

```powershell
docker compose exec web coverage run manage.py test tests/unit
docker compose exec web coverage report --fail-under=60
docker compose exec web pytest tests/api -v
```

`docker compose down` dừng container nhưng giữ volume database. Tránh `docker compose down -v` nếu muốn giữ dữ liệu demo vì `-v` xóa volume.

#### Cách chạy native trên Windows

Cần Python 3.12 và PostgreSQL 16 đang chạy, cùng database/user khớp các biến trong `.env`. Trong PowerShell:

```powershell
cd backend
$env:DEBUG = 'True'
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe manage.py migrate
.\.venv\Scripts\python.exe manage.py seed_demo
.\.venv\Scripts\python.exe manage.py runserver 127.0.0.1:8000
```

Chạy server giữ nguyên terminal đó. Để chạy cả worker native, mở terminal thứ hai, vào `backend` và chạy `python manage.py expire_overdue`; dừng từng tiến trình bằng `Ctrl+C`. Terminal khác dùng các lệnh coverage/pytest ở trên nhưng bỏ tiền tố `docker compose exec web`. Nếu port 8000 đang dùng, dừng server cũ hoặc đổi port trong lệnh và `API_BASE_URL` khi chạy Playwright.

#### Đọc kết quả test

- Unit output `Ran 13 tests ... OK` nghĩa là các kiểm tra model/service/rules/QR đạt.
- Coverage report hiển thị `%` theo file; `--fail-under=60` làm command thoát lỗi nếu thấp hơn 60. Phạm vi đo được khai báo trong `backend/.coveragerc`, tập trung vào `rules.py`, `qr.py`, `services.py` và `models.py`; lần xác minh cục bộ hiện tại đạt 92% cho phạm vi này, không phải coverage toàn bộ repository.
- API test kiểm tra tra cứu phòng, giữ thiết bị, thông báo, phân quyền và check-in bằng staff. Trên SQLite, bài concurrency được skip vì SQLite không có khóa dòng `SELECT FOR UPDATE`; trên PostgreSQL, bài này chạy 20 lượt, mỗi lượt gửi hai request song song và mong đợi một 201 cùng một 409.
- QR e2e cần thời điểm nằm trong giờ hoạt động. Nếu chạy ngoài 07:00–21:00, test có thể hiện `SKIPPED`; đó là điều kiện môi trường, không phải lỗi unit suite.

### A.9 Chương 5 – đọc Traceability Matrix

Đọc mỗi hàng từ trái sang phải:

```text
UR (nhu cầu) → UI (người dùng bấm gì) → SR (hệ thống phải làm gì)
             → Endpoint (đường API/code) → Test Case (bằng chứng kiểm tra)
```

Ví dụ UR-02: “đặt phòng không bị trùng” dẫn tới modal đặt phòng; SR-03 yêu cầu khóa dòng Room và kiểm tra overlap; JavaScript gọi `POST /api/v1/reservations`; `test_TC_BOOKING_CONCURRENCY_02` kiểm tra 20 cặp request đồng thời. Nếu một hàng thiếu endpoint hoặc test, yêu cầu đó chưa có bằng chứng triển khai đầy đủ.

Khi nhóm bổ sung tính năng mới, hãy thêm UR/SR, cập nhật endpoint hoặc trang, viết test kiểm chứng, rồi thêm một hàng truy vết. Matrix giúp thầy/cô và nhóm nhìn ra chức năng nào đã có bằng chứng thay vì phải suy luận từ tên file.

### A.10 Những khái niệm vận hành và giới hạn

- **Worker** là tiến trình nền không chờ request từ trình duyệt. `expire_overdue` chạy một vòng rồi ngủ theo `WORKER_INTERVAL_SECONDS`; cờ `--once` chạy đúng một vòng để kiểm tra.
- **Idempotent** nghĩa là chạy lặp không làm phát sinh tác dụng phụ trùng. Worker khóa reservation, đổi trạng thái một lần và dùng `get_or_create` cho Violation.
- **Healthcheck** hỏi `/health` để Compose biết web đã sẵn sàng; nó không thay thế kiểm tra toàn bộ database/business logic.
- **Volume** là vùng dữ liệu PostgreSQL tồn tại qua lần dừng/xóa container thông thường.
- **CI** (Continuous Integration) chạy test tự động khi push/pull request. File workflow mô tả các bước; để thấy trạng thái xanh cần push repo lên GitHub và xem tab Actions.
- **Coverage** đo phần dòng/nhánh code được test thực thi; coverage cao không chứng minh mọi hành vi đều đúng, vì vậy cần đọc cả assertion trong test.
- **Rate limiting** giới hạn số request để giảm spam/brute-force. **Break-Glass** là quyền khẩn cấp có kiểm soát/audit. **Load test 200 TPS** mô phỏng 200 request mỗi giây. Chúng được ghi ngoài phạm vi vì chưa có code/test chứng minh.
- **`runserver`** là server phát triển của Django, thuận tiện cho demo nhưng không phù hợp triển khai production. Dùng thật cần WSGI/ASGI server, TLS, secrets quản lý đúng, backup, giám sát và quy trình cập nhật.

### A.11 Checklist thuyết trình và làm theo

1. Chạy `docker compose up --build`, đăng nhập sinh viên và tìm một slot.
2. Mở hai phiên đăng nhập sinh viên, thử đặt cùng slot gần như đồng thời; giải thích 201/409 bằng khóa Room.
3. Mở lượt đặt của tôi, trình bày IDOR: API lọc theo `request.user`, không dựa vào giao diện.
4. Mở vé QR, nói về TTL 30 giây, `jti`, atomic update; demo check-in và quét lại bị từ chối.
5. Đăng nhập admin, đổi một phòng sang bảo trì trong Django Admin và mở báo cáo.
6. Từ tài khoản sinh viên đặt hoặc hủy lượt; mở chuông thông báo, xem bộ đếm chưa đọc và bấm một thông báo để đánh dấu đã đọc.
7. Chạy unit/coverage/API test; đọc Traceability Matrix để chỉ ra UR → endpoint → test.
8. Nêu rõ giới hạn: demo dùng `runserver`, frontend giữ access token trong `localStorage`, thông báo chỉ trong ứng dụng; chưa có rate limiting, Break-Glass và load test 200 TPS.
