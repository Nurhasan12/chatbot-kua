import sys
import os

# -------------------------------------------------------------
# Phusion Passenger WSGI entrypoint for cPanel / CloudLinux
# (When application root is set directly to backend/)
# -------------------------------------------------------------

# Prevent PyTorch / Tokenizer deadlocks on CloudLinux & Passenger forks
os.environ["OMP_NUM_THREADS"] = "1"
os.environ["OPENBLAS_NUM_THREADS"] = "1"
os.environ["MKL_NUM_THREADS"] = "1"
os.environ["VECLIB_MAXIMUM_THREADS"] = "1"
os.environ["NUMEXPR_NUM_THREADS"] = "1"
os.environ["TOKENIZERS_PARALLELISM"] = "false"
os.environ["ANONYMIZED_TELEMETRY"] = "False"

CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
PARENT_DIR = os.path.abspath(os.path.join(CURRENT_DIR, ".."))

for path in [PARENT_DIR, CURRENT_DIR]:
    if path not in sys.path:
        sys.path.insert(0, path)

from dotenv import load_dotenv

for env_candidate in [
    os.path.join(CURRENT_DIR, ".env"),
    os.path.join(PARENT_DIR, ".env"),
]:
    if os.path.exists(env_candidate):
        load_dotenv(env_candidate)
        break

try:
    from a2wsgi import ASGIMiddleware
    from backend.main import app as fastapi_app

    application = ASGIMiddleware(fastapi_app)
except Exception:
    import traceback
    err_msg = traceback.format_exc()

    def application(environ, start_response):
        start_response('500 Internal Server Error', [('Content-Type', 'text/plain; charset=utf-8')])
        return [f"Error starting application in passenger_wsgi.py:\n\n{err_msg}".encode('utf-8')]
