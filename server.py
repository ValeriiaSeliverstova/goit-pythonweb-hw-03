from http.server import BaseHTTPRequestHandler, HTTPServer
from jinja2 import Environment, FileSystemLoader, select_autoescape
from logger import configure_logging, get_logger
from urllib.parse import parse_qs
from datetime import datetime
import mimetypes
import os, json

configure_logging()
logger = get_logger(__name__)


jinja_env = Environment(
    loader=FileSystemLoader("./templates"), autoescape=select_autoescape()
)


STORAGE_DIR = "storage"
DATA_FILE = os.path.join(STORAGE_DIR, "data.json")


def _load_data():
    try:
        with open(DATA_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return {}


def save_data(username, message):
    os.makedirs(STORAGE_DIR, exist_ok=True)
    data = _load_data()
    timestamp = datetime.now().isoformat()
    data[timestamp] = {"username": username, "message": message}
    with open(DATA_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=4)
    return


class S(BaseHTTPRequestHandler):

    def _render_template(
        self,
        template_name,
        status=200,
        content_type="text/html; charset=utf-8",
        **context
    ):
        html = jinja_env.get_template(template_name).render(**context)
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.end_headers()
        self.wfile.write(html.encode("utf-8"))

    def _serve_static(self, path):
        filepath = path.lstrip("/")  # "statics/style.css"
        if os.path.isfile(filepath):
            mimetype, _ = mimetypes.guess_type(filepath)
            self.send_response(200)
            self.send_header("Content-Type", mimetype or "application/octet-stream")
            self.end_headers()
            with open(filepath, "rb") as f:
                self.wfile.write(f.read())
        else:
            self._render_template("error.html", status=404)

    def do_GET(self):
        path = self.path

        redirects = {
            "/index.html": "/",
            "/message.html": "/message",
            "/read.html": "/read",
        }

        # Main Page:

        if path in redirects:
            self.send_response(301)
            self.send_header("Location", redirects[path])
            self.end_headers()
            return

        if path == "/" or path == "/index.html":
            return self._render_template("index.html")

        # Message Page:
        if path == "/message" or path == "/message.html":
            return self._render_template("message.html")

        # Read Page:
        if path == "/read" or path == "/read.html":
            data = _load_data()
            return self._render_template("read.html", messages=data)

        # Render static files (CSS, logo):
        if path.startswith("/statics/"):
            return self._serve_static(path)

        # Error Page:
        else:
            return self._render_template("error.html", status=404)

    def do_POST(self):
        if self.path not in ("/message", "/message.html"):
            return self._render_template("error.html", status=404)
        content_length = int(self.headers["Content-Length"])  # Gets the size of data
        post_request_raw = self.rfile.read(content_length).decode(
            "utf-8"
        )  # Gets the data itself
        post_data = parse_qs(post_request_raw)
        username = post_data.get("username", [""])[0].strip()
        message = post_data.get("message", [""])[0].strip()

        if not username or not message:
            return self._render_template(
                "message.html", error="Both username and message are required."
            )

        save_data(username, message)

        self.send_response(303)
        self.send_header("Location", "/read")
        self.end_headers()


def run(server_class=HTTPServer, handler_class=S, port=8080):
    server_address = ("", port)
    httpd = server_class(server_address, handler_class)
    logger.info("Starting httpd...\n")
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    httpd.server_close()
    logger.info("Stopping httpd...\n")


if __name__ == "__main__":
    run(port=3000)
