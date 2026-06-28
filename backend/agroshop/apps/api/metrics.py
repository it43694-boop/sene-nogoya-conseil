from collections import Counter
from time import perf_counter
from django.utils import timezone
from django.utils.deprecation import MiddlewareMixin
import threading


class RequestMetrics:
    _lock = threading.Lock()
    counters = Counter()
    total_duration_ms = 0.0
    duration_count = 0
    max_duration_ms = 0.0
    min_duration_ms = None
    last_error = None
    last_update = timezone.now()

    @classmethod
    def record(cls, request, status_code, duration_ms):
        path = getattr(request, 'path', '/unknown')
        method = getattr(request, 'method', 'GET')
        with cls._lock:
            cls.counters['requests_total'] += 1
            cls.counters[f'requests_{method.lower()}'] += 1
            cls.counters[f'status_{status_code // 100}xx'] += 1
            if status_code >= 500:
                cls.counters['errors_5xx'] += 1
            if status_code >= 400:
                cls.counters['errors_4xx'] += 1
            if len(path) > 100:
                path = path[:100]
            cls.counters[f'path:{path}'] += 1
            cls.total_duration_ms += duration_ms
            cls.duration_count += 1
            cls.max_duration_ms = max(cls.max_duration_ms, duration_ms)
            cls.min_duration_ms = duration_ms if cls.min_duration_ms is None else min(cls.min_duration_ms, duration_ms)
            cls.last_update = timezone.now()

    @classmethod
    def snapshot(cls):
        with cls._lock:
            average_latency = cls.total_duration_ms / cls.duration_count if cls.duration_count else 0.0
            return {
                'requests_total': cls.counters.get('requests_total', 0),
                'errors_4xx': cls.counters.get('errors_4xx', 0),
                'errors_5xx': cls.counters.get('errors_5xx', 0),
                'requests_get': cls.counters.get('requests_get', 0),
                'requests_post': cls.counters.get('requests_post', 0),
                'requests_patch': cls.counters.get('requests_patch', 0),
                'requests_delete': cls.counters.get('requests_delete', 0),
                'average_latency_ms': round(average_latency, 2),
                'max_latency_ms': round(cls.max_duration_ms, 2),
                'min_latency_ms': round(cls.min_duration_ms or 0.0, 2),
                'duration_count': cls.duration_count,
                'last_update': cls.last_update.isoformat(),
            }


class RequestMetricsMiddleware(MiddlewareMixin):
    def process_request(self, request):
        request._metrics_start = perf_counter()

    def process_response(self, request, response):
        start = getattr(request, '_metrics_start', None)
        if start is not None:
            duration = (perf_counter() - start) * 1000.0
            try:
                RequestMetrics.record(request, response.status_code, duration)
            except Exception:
                pass
        return response

    def process_exception(self, request, exception):
        start = getattr(request, '_metrics_start', None)
        if start is not None:
            duration = (perf_counter() - start) * 1000.0
            try:
                RequestMetrics.record(request, 500, duration)
                RequestMetrics.last_error = str(exception)
            except Exception:
                pass
        return None
