"""Local desktop launcher. Keep this window open while using the chat."""
import argparse
import socketserver
import webbrowser
from wsgiref.simple_server import WSGIServer, make_server

import server

class ThreadedServer(socketserver.ThreadingMixIn, WSGIServer):
    daemon_threads = True

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--no-browser", action="store_true")
    parser.add_argument("--port", type=int, default=8080)
    args = parser.parse_args()
    httpd = None
    for port in ([0] if args.port == 0 else range(args.port, args.port + 10)):
        try:
            httpd = make_server("127.0.0.1", port, server.application, server_class=ThreadedServer)
            break
        except OSError:
            continue
    if httpd is None:
        raise SystemExit("Could not open a local port. Please check running applications.")
    url = f"http://127.0.0.1:{httpd.server_port}/"
    print(f"MK Family: {url}", flush=True)
    print("Keep this window open. Press Ctrl+C to stop.", flush=True)
    print("AI mode:", "enabled" if server.semantic.enabled() else "local rules", flush=True)
    if not server.PUBLIC:
        print("Operator key (keep private):", server.OPERATOR_KEY, flush=True)
    if not args.no_browser:
        webbrowser.open(url)
    try:
        with httpd:
            httpd.serve_forever()
    except KeyboardInterrupt:
        pass

if __name__ == "__main__":
    main()
