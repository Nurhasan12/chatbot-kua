import sys
import os
import asyncio

# -------------------------------------------------------------
# Phusion Passenger Synchronous WSGI Runner for LiteSpeed
# -------------------------------------------------------------

# Prevent PyTorch / Tokenizer deadlocks on CloudLinux
os.environ["OMP_NUM_THREADS"] = "1"
os.environ["OPENBLAS_NUM_THREADS"] = "1"
os.environ["MKL_NUM_THREADS"] = "1"
os.environ["VECLIB_MAXIMUM_THREADS"] = "1"
os.environ["NUMEXPR_NUM_THREADS"] = "1"
os.environ["TOKENIZERS_PARALLELISM"] = "false"
os.environ["ANONYMIZED_TELEMETRY"] = "False"

# Inject virtualenv site-packages
venv_site = "/home/chatbots/virtualenv/api/3.11/lib/python3.11/site-packages"
if os.path.isdir(venv_site) and venv_site not in sys.path:
    sys.path.insert(0, venv_site)

CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
if CURRENT_DIR not in sys.path:
    sys.path.insert(0, CURRENT_DIR)

from dotenv import load_dotenv
load_dotenv(os.path.join(CURRENT_DIR, ".env"))
load_dotenv(os.path.join(CURRENT_DIR, "backend", ".env"))

# Import actual FastAPI application
from backend.main import app as fastapi_app

# Synchronous Single-Threaded ASGI-WSGI Bridge (Bebas Deadlock LiteSpeed)
def application(environ, start_response):
    status_code = 200
    headers = []
    body_chunks = []

    path = environ.get('PATH_INFO', '/')
    query_string = environ.get('QUERY_STRING', '').encode('latin1')
    method = environ.get('REQUEST_METHOD', 'GET')

    scope = {
        'type': 'http',
        'asgi': {'version': '3.0'},
        'http_version': '1.1',
        'method': method,
        'path': path,
        'raw_path': path.encode('latin1'),
        'query_string': query_string,
        'headers': [
            (k[5:].replace('_', '-').lower().encode('latin1'), v.encode('latin1'))
            for k, v in environ.items() if k.startswith('HTTP_')
        ],
    }

    content_type = environ.get('CONTENT_TYPE')
    if content_type:
        scope['headers'].append((b'content-type', content_type.encode('latin1')))
    content_length = environ.get('CONTENT_LENGTH')
    if content_length:
        scope['headers'].append((b'content-length', content_length.encode('latin1')))

    auth_header = environ.get('HTTP_AUTHORIZATION') or environ.get('REDIRECT_HTTP_AUTHORIZATION')
    if auth_header and not any(h[0] == b'authorization' for h in scope['headers']):
        scope['headers'].append((b'authorization', auth_header.encode('latin1')))

    wsgi_input = environ.get('wsgi.input')
    body_bytes = b''
    if wsgi_input and content_length and content_length.isdigit():
        try:
            body_bytes = wsgi_input.read(int(content_length))
        except Exception:
            body_bytes = b''

    body_sent = False
    async def receive():
        nonlocal body_sent
        if not body_sent:
            body_sent = True
            return {'type': 'http.request', 'body': body_bytes, 'more_body': False}
        return {'type': 'http.disconnect'}

    async def send(message):
        nonlocal status_code, headers, body_chunks
        m_type = message['type']
        if m_type == 'http.response.start':
            status_code = message['status']
            headers = [
                (k.decode('latin1'), v.decode('latin1'))
                for k, v in message.get('headers', [])
            ]
        elif m_type == 'http.response.body':
            body_chunks.append(message.get('body', b''))

    loop = asyncio.new_event_loop()
    try:
        loop.run_until_complete(fastapi_app(scope, receive, send))
    finally:
        loop.close()

    status_str = f"{status_code} OK" if status_code == 200 else f"{status_code} Status"
    start_response(status_str, headers)
    return body_chunks
