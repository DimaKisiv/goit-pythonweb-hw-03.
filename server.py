import mimetypes
import pathlib
from http.server import BaseHTTPRequestHandler
import urllib.parse
import os
import json
import urllib.parse
import datetime as dt
import threading
from jinja2 import Environment, FileSystemLoader, select_autoescape


LOCK = threading.Lock()


class Paths:
    BASE_DIR = os.path.dirname(__file__)
    STORAGE_DIR = os.path.join(BASE_DIR, "storage")
    DATA_FILE = os.path.join(STORAGE_DIR, "data.json")
    PAGES_DIR = os.path.join(BASE_DIR, "pages")
    INDEX_HTML = os.path.join(PAGES_DIR, "index.html")
    MESSAGE_HTML = os.path.join(PAGES_DIR, "message.html")
    ERROR_HTML = os.path.join(PAGES_DIR, "error.html")
    VALIDATION_ERROR_HTML = os.path.join(PAGES_DIR, "validation-error.html")
    READ_HTML = os.path.join(PAGES_DIR, "read.html")


env = Environment(
    loader=FileSystemLoader(Paths.PAGES_DIR),
    autoescape=select_autoescape(["html", "xml"]),
)


class HttpHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        pr_url = urllib.parse.urlparse(self.path)
        if pr_url.path == '/':
            self.send_html_file(Paths.INDEX_HTML)
        elif pr_url.path == '/read':
            self.show_messages()
        elif 'message' in pr_url.path:
            self.send_html_file(Paths.MESSAGE_HTML)
        else:
            if pathlib.Path().joinpath(pr_url.path[1:]).exists():
                self.send_static()
            else:
                self.send_html_file(Paths.ERROR_HTML, 404)

    def show_messages(self):
        try:
            with open(Paths.DATA_FILE, "r", encoding="utf-8") as f:
                messages = json.load(f)
        except (FileNotFoundError, json.JSONDecodeError):
            messages = {}

        template = env.get_template("read.html")
        html = template.render(messages=messages)

        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.end_headers()
        self.wfile.write(html.encode("utf-8"))

    def do_POST(self):
        length = int(self.headers.get('Content-Length', 0))
        raw = self.rfile.read(length).decode('utf-8', errors='replace')
        params = urllib.parse.parse_qs(raw, keep_blank_values=True)

        username = params.get("username", [""])[0].strip()
        message = params.get("message",  [""])[0].strip()

        if not username or not message:
            self.send_html_file(Paths.VALIDATION_ERROR_HTML, 400)
            return

        entry = {"username": username, "message": message}
        ts_key = dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S.%f")

        os.makedirs(Paths.STORAGE_DIR, exist_ok=True)
        with LOCK:
            data = {}
            if os.path.exists(Paths.DATA_FILE):
                try:
                    with open(Paths.DATA_FILE, "r", encoding="utf-8") as f:
                        data = json.load(f)
                except json.JSONDecodeError:
                    data = {}

            data[ts_key] = entry

            with open(Paths.DATA_FILE, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2, ensure_ascii=False)

        self.send_response(302)
        self.send_header("Location", "/read")
        self.end_headers()

    def send_html_file(self, filename, status=200):
        self.send_response(status)
        self.send_header('Content-type', 'text/html')
        self.end_headers()
        with open(filename, 'rb') as fd:
            self.wfile.write(fd.read())

    def send_static(self):
        self.send_response(200)
        mt = mimetypes.guess_type(self.path)
        if mt:
            self.send_header("Content-type", mt[0])
        else:
            self.send_header("Content-type", 'text/plain')
        self.end_headers()
        with open(f'.{self.path}', 'rb') as file:
            self.wfile.write(file.read())
