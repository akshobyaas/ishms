"""
Django management command to continuously collect telemetry and save to DB.

Usage:
    python manage.py collect_telemetry
    python manage.py collect_telemetry --interval 5

Readings older than settings.ISHMS_RETENTION_DAYS are deleted at start-up and
then once an hour.
"""

import sys
import time
from django.conf import settings
from django.core.management.base import BaseCommand

PRUNE_EVERY_S = 3600


class Command(BaseCommand):
    help = 'Starts continuous telemetry collection and anomaly detection'

    def add_arguments(self, parser):
        parser.add_argument(
            '--interval', type=float, default=2.0,
            help='Seconds between readings (default: 2)',
        )

    def handle(self, *args, **options):
        from dashboard.core.data_collector import get_data
        from dashboard.models import ANOMALY_STATUSES, TelemetryReading
        from dashboard.services.analysis_service import run_analyze
        from dashboard.services.monitoring_service import prune_old_readings

        # Never crash on a console/pipe that can't encode a character (e.g. cp1252
        # on Windows): cause strings from the analyzer can contain °C or dashes.
        for stream in (sys.stdout, sys.stderr):
            if hasattr(stream, 'reconfigure'):
                stream.reconfigure(errors='replace')

        interval = options['interval']
        retention = settings.ISHMS_RETENTION_DAYS
        kept = f'{retention} days' if retention > 0 else 'forever'
        self.stdout.write(self.style.SUCCESS(
            f'Telemetry collection started (interval={interval}s, keeping readings {kept}). Ctrl+C to stop.'
        ))
        next_prune = 0.0

        # cpu_percent() measures since the previous call; wait one interval so
        # the first reading isn't a meaningless 0 % or 100 %.
        time.sleep(min(interval, 1.0))

        try:
            while True:
                try:
                    if time.monotonic() >= next_prune:
                        next_prune = time.monotonic() + PRUNE_EVERY_S
                        deleted = prune_old_readings(retention)
                        if deleted:
                            self.stdout.write(f'Deleted {deleted} readings older than {retention} days')

                    data = get_data()
                    result = run_analyze(data)

                    TelemetryReading.objects.create(
                        cpu=data['cpu'],
                        memory=data['memory'],
                        temperature=data['temperature'],
                        power=data['power'],
                        temp_source=data.get('temp_source', 'fallback'),
                        power_source=data.get('power_source', 'fallback'),
                        status=result.get('status', 'Normal'),
                        cause=result.get('cause') or '',
                        confidence=result.get('confidence', 0.0),
                    )

                    is_bad = result['status'] in ANOMALY_STATUSES
                    style = self.style.ERROR if is_bad else self.style.SUCCESS
                    self.stdout.write(
                        f"CPU={data['cpu']:.1f}%  MEM={data['memory']:.1f}%  "
                        f"TEMP={data['temperature']:.1f}C  PWR={data['power']:.1f}W  "
                        f"-> {style(result['status'])}"
                    )

                except Exception as exc:
                    # One bad reading (DB locked, sensor glitch) must not stop monitoring.
                    self.stderr.write(f'Reading failed: {exc}')
                time.sleep(interval)

        except KeyboardInterrupt:
            self.stdout.write(self.style.WARNING('\nCollection stopped.'))
