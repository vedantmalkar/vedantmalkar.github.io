import argparse
from http.server import HTTPServer, SimpleHTTPRequestHandler
from build import OUTPUT, build


class Preview(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(OUTPUT), **kwargs)

    def do_GET(self):
        try:
            build()
        except ValueError as error:
            self.send_error(500, str(error))
            return
        super().do_GET()

    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        super().end_headers()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args()
    build()
    print(f"Preview at http://localhost:{args.port} (refresh after editing notes)", flush=True)
    HTTPServer(("127.0.0.1", args.port), Preview).serve_forever()
