"""Imprime una página a PDF con WebDriver BiDi de Firefox (solo biblioteca estándar).

Requiere Firefox abierto en modo remoto, por ejemplo:
    firefox --headless --remote-debugging-port 9333 --profile ~/Downloads/poster_bidi/prof --no-remote about:blank
y el póster servido en http://localhost:8765 (python3 -m http.server 8765 --directory poster).
Uso: python3 poster/imprimir_pdf.py PUERTO URL SALIDA.pdf ANCHO_CM ALTO_CM
"""
import base64, json, os, socket, struct, sys, time

port, url, out, w, h = int(sys.argv[1]), sys.argv[2], sys.argv[3], float(sys.argv[4]), float(sys.argv[5])


class WS:
    def __init__(self, host, port, path):
        for _ in range(60):
            try:
                self.s = socket.create_connection((host, port), timeout=600)
                break
            except OSError:
                time.sleep(1)
        key = base64.b64encode(os.urandom(16)).decode()
        req = (f"GET {path} HTTP/1.1\r\nHost: {host}:{port}\r\nUpgrade: websocket\r\nConnection: Upgrade\r\n"
               f"Sec-WebSocket-Key: {key}\r\nSec-WebSocket-Version: 13\r\n\r\n")
        self.s.sendall(req.encode())
        buf = b""
        while b"\r\n\r\n" not in buf:
            buf += self.s.recv(4096)
        head, self.rest = buf.split(b"\r\n\r\n", 1)
        if b" 101 " not in head.split(b"\r\n")[0]:
            raise SystemExit("handshake: " + head.decode(errors="replace"))

    def _read(self, n):
        while len(self.rest) < n:
            d = self.s.recv(1 << 20)
            if not d:
                raise SystemExit("conexión cerrada")
            self.rest += d
        r, self.rest = self.rest[:n], self.rest[n:]
        return r

    def send(self, obj):
        data = json.dumps(obj).encode()
        hdr = bytearray([0x81])
        n = len(data)
        if n < 126:
            hdr.append(0x80 | n)
        elif n < 65536:
            hdr += bytes([0x80 | 126]) + struct.pack(">H", n)
        else:
            hdr += bytes([0x80 | 127]) + struct.pack(">Q", n)
        mask = os.urandom(4)
        self.s.sendall(bytes(hdr) + mask + bytes(b ^ mask[i % 4] for i, b in enumerate(data)))

    def recv(self):
        msg = b""
        while True:
            b0, b1 = self._read(2)
            n = b1 & 0x7F
            if n == 126:
                n = struct.unpack(">H", self._read(2))[0]
            elif n == 127:
                n = struct.unpack(">Q", self._read(8))[0]
            payload = self._read(n)
            if b0 & 0x0F in (0x1, 0x0):
                msg += payload
                if b0 & 0x80:
                    return json.loads(msg)


ws = WS("127.0.0.1", port, "/session")
_id = 0


def cmd(method, params):
    global _id
    _id += 1
    ws.send({"id": _id, "method": method, "params": params})
    while True:
        r = ws.recv()
        if r.get("id") == _id:
            if r.get("type") == "error":
                raise SystemExit(f"{method}: {r}")
            return r["result"]


cmd("session.new", {"capabilities": {}})
ctx = cmd("browsingContext.getTree", {})["contexts"][0]["context"]
cmd("browsingContext.navigate", {"context": ctx, "url": url, "wait": "complete"})
time.sleep(4)  # fuentes web y QR
cmd("script.evaluate", {"expression": "document.fonts.ready.then(()=>true)", "target": {"context": ctx}, "awaitPromise": True})
res = cmd("browsingContext.print", {"context": ctx, "background": True, "orientation": "portrait",
                                    "page": {"width": w, "height": h},
                                    "margin": {"top": 0, "bottom": 0, "left": 0, "right": 0},
                                    "shrinkToFit": False, "scale": 1})
open(out, "wb").write(base64.b64decode(res["data"]))
print("PDF escrito:", out)
try:
    cmd("session.end", {})
except SystemExit:
    pass
