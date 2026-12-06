"""Gunicorn configuration for OpenLovePDF on a Hostinger VPS.

Start with:  gunicorn idownloadpdf.wsgi:application -c deploy/gunicorn.conf.py
"""
import multiprocessing
import os

bind = os.getenv("GUNICORN_BIND", "127.0.0.1:8000")
# Conversions are CPU/memory heavy: keep workers modest on a small VPS.
workers = int(os.getenv("GUNICORN_WORKERS", max(2, multiprocessing.cpu_count())))
# Load the app before forking. Required with some Python 3.13/3.14 + numpy
# builds where a forked worker cannot re-import numpy ("cannot load module
# more than once per process").
preload_app = True
worker_class = "gthread"
threads = int(os.getenv("GUNICORN_THREADS", 2))
timeout = int(os.getenv("GUNICORN_TIMEOUT", 300))
graceful_timeout = 60
keepalive = 5
max_requests = 1000
max_requests_jitter = 100

# Never log query strings: they can contain filenames or tokens.
accesslog = os.getenv("GUNICORN_ACCESS_LOG", "-")
errorlog = os.getenv("GUNICORN_ERROR_LOG", "-")
loglevel = os.getenv("GUNICORN_LOG_LEVEL", "info")
access_log_format = '%({x-forwarded-for}i)s %(l)s %(s)s %(m)s %(U)s %(b)s %(D)sµs'

forwarded_allow_ips = "127.0.0.1"
proxy_allow_ips = "127.0.0.1"

# Large uploads are streamed; keep memory bounded per worker.
worker_tmp_dir = "/dev/shm" if os.path.isdir("/dev/shm") else None
