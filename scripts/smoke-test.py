"""Local HTTP reachability check using a temporary database and no provider credentials."""
import json, os, socket, subprocess, sys, tempfile, time
from pathlib import Path
from urllib.request import urlopen
from urllib.error import HTTPError

ROOT = Path(__file__).resolve().parents[1]
ROUTES = ["/", "/assessment", "/shop", "/academy", "/account", "/checkout", "/admin", "/shop-admin", "/commerce", "/integrations", "/research", "/marketing", "/academy-admin", "/member-admin", "/launch", "/healthz", "/api/launch"]

def main():
    with tempfile.TemporaryDirectory() as td:
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            port = s.getsockname()[1]
        env = dict(os.environ)
        for k in list(env):
            if k.startswith(("STRIPE_", "SMTP_")):
                env.pop(k)
        env.update(HOST="127.0.0.1", PORT=str(port), ENVIRONMENT="development", PAYMENTS_MODE="disabled", WELLNESS_DB_PATH=str(Path(td)/"test.db"), WELLNESS_MEDIA_DIR=str(Path(td)/"media"), WELLNESS_PASSWORD="temporary-local-smoke-test-only", PUBLIC_BASE_URL=f"http://127.0.0.1:{port}")
        proc = subprocess.Popen([sys.executable, "server.py"], cwd=ROOT, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        base = f"http://127.0.0.1:{port}"
        try:
            for _ in range(50):
                try:
                    with urlopen(base+"/healthz", timeout=1) as r:
                        health = json.load(r)
                    break
                except Exception:
                    time.sleep(0.1)
            else:
                raise RuntimeError("Server did not start")
            print("Health:", health)
            failed = 0
            for route in ROUTES:
                try:
                    with urlopen(base+route, timeout=3) as r:
                        actual = r.status
                except HTTPError as e:
                    actual = e.code
                expected = 401 if route == "/api/launch" else 200
                passed = actual == expected
                failed += not passed
                print(f"{'PASS' if passed else 'FAIL'} {route}: expected {expected}, observed {actual}")
            print(f"{len(ROUTES)-failed}/{len(ROUTES)} passed")
            return int(failed > 0)
        finally:
            proc.terminate()
            proc.wait(timeout=5)

if __name__ == "__main__":
    raise SystemExit(main())
