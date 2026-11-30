import uuid
from datetime import datetime, timedelta, timezone as datetime_timezone

import jwt
from django.conf import settings
from django.utils import timezone
from jwt import InvalidTokenError

from config.constants import QR_JWT_ALGORITHM, QR_TTL_SECONDS
from core.exceptions import FunctionalException
from rest_framework import status
from .models import QRCheckInToken


def issue_qr_token(reservation, now=None):
    current_time = now or timezone.now()
    jti = uuid.uuid4().hex
    expires_at = current_time + timedelta(seconds=QR_TTL_SECONDS)
    claims = {
        "jti": jti,
        "reservation_id": reservation.pk,
        "user_id": reservation.user_id,
        "iat": int(current_time.timestamp()),
        "exp": int(expires_at.timestamp()),
    }
    token = jwt.encode(claims, settings.QR_JWT_SECRET, algorithm=QR_JWT_ALGORITHM)
    QRCheckInToken.objects.create(reservation=reservation, jti=jti, expires_at=expires_at)
    return token


def verify_qr_token(token, now=None):
    current_time = now or timezone.now()
    try:
        claims = jwt.decode(
            token,
            settings.QR_JWT_SECRET,
            algorithms=[QR_JWT_ALGORITHM],
            options={"verify_exp": False, "require": ["jti", "reservation_id", "user_id", "exp"]},
        )
        expires_epoch = int(claims["exp"])
        expiry = datetime.fromtimestamp(expires_epoch, tz=datetime_timezone.utc)
        if current_time >= expiry:
            raise FunctionalException(
                "Mã QR đã hết hạn, vui lòng làm mới.", status_code=status.HTTP_400_BAD_REQUEST
            )
        jti = claims["jti"]
        reservation_id = int(claims["reservation_id"])
        user_id = int(claims["user_id"])
    except FunctionalException:
        raise
    except (InvalidTokenError, KeyError, TypeError, ValueError) as exc:
        raise FunctionalException("Mã QR không hợp lệ.", status_code=status.HTTP_400_BAD_REQUEST) from exc

    updated_rows = QRCheckInToken.objects.filter(
        jti=jti, used_at__isnull=True, expires_at__gt=current_time
    ).update(used_at=current_time)
    if updated_rows != 1:
        raise FunctionalException(
            "Mã QR đã được sử dụng hoặc hết hạn.", status_code=status.HTTP_400_BAD_REQUEST
        )
    return reservation_id, user_id
