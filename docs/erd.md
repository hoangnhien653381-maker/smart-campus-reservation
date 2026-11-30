# ERD và đối chiếu Class Diagram

## Sơ đồ thực thể – quan hệ

```mermaid
erDiagram
    AUTH_USER ||--o{ RESERVATION : creates
    ROOM ||--o{ RESERVATION : receives
    ROOM ||--o{ HARDWARE_RESOURCE : contains
    RESERVATION ||--o{ RESERVATION_RESOURCE : reserves
    HARDWARE_RESOURCE ||--o{ RESERVATION_RESOURCE : allocated
    RESERVATION ||--o{ QR_CHECK_IN_TOKEN : issues
    RESERVATION ||--o{ VIOLATION : records
    AUTH_USER ||--o{ VIOLATION : incurs
    AUTH_USER ||--o{ NOTIFICATION : receives
    RESERVATION ||--o{ NOTIFICATION : triggers

    AUTH_USER {
        bigint id PK
        varchar username UK
        varchar password
        boolean is_staff
        boolean is_superuser
    }
    ROOM {
        bigint id PK
        varchar name UK
        smallint capacity
        varchar status
    }
    HARDWARE_RESOURCE {
        bigint id PK
        bigint room_id FK
        varchar name
        varchar category
        smallint total_quantity
        smallint operational_quantity
        varchar status
        varchar notes
        timestamptz updated_at
    }
    RESERVATION {
        bigint id PK
        bigint user_id FK
        bigint room_id FK
        timestamptz start_time
        timestamptz end_time
        varchar status
        timestamptz created_at
    }
    RESERVATION_RESOURCE {
        bigint id PK
        bigint reservation_id FK
        bigint resource_id FK
        smallint quantity
    }
    QR_CHECK_IN_TOKEN {
        bigint id PK
        bigint reservation_id FK
        varchar jti UK
        timestamptz expires_at
        timestamptz used_at
        timestamptz created_at
    }
    VIOLATION {
        bigint id PK
        bigint reservation_id FK
        bigint user_id FK
        varchar reason
        timestamptz logged_at
    }
    NOTIFICATION {
        bigint id PK
        bigint user_id FK
        bigint reservation_id FK
        varchar kind
        varchar title
        varchar message
        timestamptz created_at
        timestamptz read_at
    }
```

`AUTH_USER` là bảng `auth_user` do Django Auth quản lý và được tái sử dụng bằng `settings.AUTH_USER_MODEL`; dự án không tạo bản sao hồ sơ tài khoản. Cột `password` lưu chuỗi hash Django, không lưu mật khẩu rõ. `UK` là khóa duy nhất, `PK` là khóa chính, `FK` là khóa ngoại. Mỗi reservation thuộc đúng một người dùng và một phòng. Reservation có thể phát hành nhiều mã QR theo thời gian; một mã QR chỉ liên kết với một reservation. Một reservation có thể có không hoặc nhiều bản ghi vi phạm, còn mỗi vi phạm gắn với một sinh viên.

Mỗi `Room` có thể chứa nhiều `HardwareResource`; mỗi thiết bị thuộc đúng một phòng và ghi tổng số lượng, số lượng đang hoạt động, loại thiết bị và tình trạng bảo trì. Cặp `(room_id, name)` là duy nhất và ràng buộc CHECK bảo đảm số đang hoạt động không vượt tổng số lượng. `ReservationResource` ghi thiết bị/số lượng được giữ cho một lượt đặt; các lượt đang xác nhận hoặc đã check-in được tính vào tồn kho theo khoảng giờ, còn lượt đã hủy không chiếm số lượng. Mỗi `Notification` thuộc một người dùng và một lượt đặt, ghi sự kiện, nội dung, thời điểm tạo và thời điểm đọc. Cặp `(user_id, reservation_id, kind)` duy nhất để cùng một sự kiện không phát sinh thông báo lặp.

## Đối chiếu Class Diagram

```mermaid
classDiagram
    class User {
        <<Django auth_user>>
        +id
        +username
        +is_staff
    }
    class Room {
        +id
        +name
        +capacity
        +status
    }
    class HardwareResource {
        +id
        +name
        +category
        +total_quantity
        +operational_quantity
        +status
    }
    class Reservation {
        +id
        +start_time
        +end_time
        +status
        +created_at
    }
    class ReservationResource {
        +id
        +quantity
    }
    class QRCheckInToken {
        +id
        +jti
        +expires_at
        +used_at
    }
    class Violation {
        +id
        +reason
        +logged_at
    }
    class Notification {
        +id
        +kind
        +title
        +message
        +created_at
        +read_at
    }
    User "1" --> "0..*" Reservation : đặt
    Room "1" *-- "0..*" Reservation : CASCADE
    Room "1" *-- "0..*" HardwareResource : CASCADE
    Reservation "1" *-- "0..*" ReservationResource : CASCADE
    HardwareResource "1" *-- "0..*" ReservationResource : CASCADE
    Reservation "1" *-- "0..*" QRCheckInToken : CASCADE
    Reservation "1" *-- "0..*" Violation : CASCADE
    User "1" --> "0..*" Violation : ghi nhận
    User "1" --> "0..*" Notification : nhận
    Reservation "1" *-- "0..*" Notification : CASCADE
```

Các quan hệ `CASCADE` thể hiện vòng đời phụ thuộc: xóa phòng sẽ xóa thiết bị và lượt đặt liên quan; xóa tài khoản sẽ xóa lượt đặt, vi phạm và thông báo liên quan; xóa lượt đặt sẽ xóa token QR, vi phạm và thông báo của nó. Django ORM cấu hình các khóa ngoại theo hành vi này. Đây là composition ở mức vòng đời đối tượng trong Class Diagram; trong cơ sở dữ liệu quan hệ, nó được thực thi bằng khóa ngoại `ON DELETE CASCADE`. User được tái sử dụng từ Django Auth thay vì là lớp dữ liệu do ứng dụng tự định nghĩa.

## Ràng buộc và chỉ mục

- `Room.name` và `QRCheckInToken.jti` có ràng buộc duy nhất.
- `HardwareResource(room_id, name)`, `ReservationResource(reservation_id, resource_id)` và `Notification(user_id, reservation_id, kind)` có ràng buộc duy nhất; số lượng thiết bị hoạt động không vượt quá tổng số lượng.
- `ReservationResource` lưu thiết bị và số lượng giữ kèm lượt đặt. Lượt `CANCELLED` hoặc `CANCELLED_EXPIRED` không chiếm tồn kho; chỉ lượt `CONFIRMED` và `CHECKED_IN` được tính khi kiểm tra khả năng đặt.
- `Reservation(room_id, start_time, end_time)` có chỉ mục tổng hợp `res_room_time_idx` để giới hạn tìm kiếm xung đột theo phòng và khoảng thời gian.
- `Notification(user_id, read_at, created_at)` có chỉ mục để tải nhanh danh sách và đếm thông báo chưa đọc của người dùng.
- `Reservation.status`, `Room.status` là các trường lựa chọn hữu hạn.
- Vi phạm chống tạo lặp được bảo đảm bằng thao tác xử lý reservation đã khóa và `get_or_create` theo reservation, user, reason.
