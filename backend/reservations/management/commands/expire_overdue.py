import logging
import time

from django.core.management.base import BaseCommand

from config.constants import WORKER_INTERVAL_SECONDS
from reservations.services import expire_overdue

logger = logging.getLogger(__name__)


class Command(BaseCommand):
    help = "Tự hủy lượt đặt quá hạn và hoàn tất lượt đã check-in."

    def add_arguments(self, parser):
        parser.add_argument("--once", action="store_true", help="Chạy đúng một chu kỳ rồi thoát.")

    def handle(self, *args, **options):
        run_once = options["once"]
        while True:
            try:
                count = expire_overdue()
                logger.info("Đã xử lý %s lượt đặt quá hạn.", count)
            except Exception:
                logger.exception("Worker gặp lỗi khi xử lý lượt đặt; sẽ tiếp tục ở chu kỳ sau.")
                if run_once:
                    raise
            if run_once:
                return
            time.sleep(WORKER_INTERVAL_SECONDS)
