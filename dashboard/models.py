from django.db import models

ANOMALY_STATUSES = frozenset({
    'Confirmed Anomaly',
    'Memory Leak Suspected',
    'CPU Instability Detected',
    'Abnormal Thermal Rise',
    'Power Spike Detected',
})


def local_timestamp(dt, fmt='%Y-%m-%d %H:%M:%S', tz=None):
    """Format a stored (UTC, timezone-aware) timestamp in local time (this machine's unless tz is given)."""
    return dt.astimezone(tz).strftime(fmt)


class TelemetryReading(models.Model):
    STATUS_CHOICES = [
        ('Normal',                   'Normal'),
        ('Suspicious',               'Suspicious'),
        ('Confirmed Anomaly',        'Confirmed Anomaly'),
        ('Memory Leak Suspected',    'Memory Leak Suspected'),
        ('CPU Instability Detected', 'CPU Instability Detected'),
        ('Abnormal Thermal Rise',    'Abnormal Thermal Rise'),
        ('Power Spike Detected',     'Power Spike Detected'),
    ]

    timestamp    = models.DateTimeField(auto_now_add=True, db_index=True)
    cpu          = models.FloatField()
    memory       = models.FloatField()
    temperature  = models.FloatField()
    power        = models.FloatField()
    temp_source  = models.CharField(max_length=20, default='fallback')
    power_source = models.CharField(max_length=20, default='fallback')
    status       = models.CharField(max_length=50, choices=STATUS_CHOICES, default='Normal')
    cause        = models.CharField(max_length=200, blank=True, null=True)
    confidence   = models.FloatField(default=0.0)

    class Meta:
        ordering = ['-timestamp']

    def __str__(self):
        return f"[{local_timestamp(self.timestamp)}] CPU={self.cpu:.1f}% | {self.status}"

    def is_anomaly(self):
        return self.status in ANOMALY_STATUSES
