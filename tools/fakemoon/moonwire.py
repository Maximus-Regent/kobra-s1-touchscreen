"""Small RFC 6455 text transport for Moonraker and the local test proxy."""

import base64
import hashlib
import json
import os
import select
import socket
import struct
from urllib.parse import urlsplit


MAX_MESSAGE = 1024 * 1024
TEXT, CLOSE, PING, PONG = 1, 8, 9, 10
_GUID = '258EAFA5-E914-47DA-95CA-C5AB0DC85B11'


def accept_key(key):
    return base64.b64encode(hashlib.sha1((key + _GUID).encode('ascii')).digest()).decode('ascii')


def _mask(payload, key):
    # Client messages are short. The server-to-client path never masks a frame.
    return bytes(value ^ key[n & 3] for n, value in enumerate(payload))


class WebSocket:
    def __init__(self, sock, client, prelude=b''):
        self.sock = sock
        self.client = client
        self._buf = bytearray(prelude)
        self._parts = None

    @classmethod
    def connect(cls, base, timeout=3):
        url = urlsplit(base)
        if url.scheme not in ('http', 'https', 'ws', 'wss') or not url.hostname:
            raise ValueError('Invalid Moonraker URL')
        secure = url.scheme in ('https', 'wss')
        sock = socket.create_connection((url.hostname, url.port or (443 if secure else 80)), timeout)
        try:
            if secure:
                import ssl
                sock = ssl.create_default_context().wrap_socket(sock, server_hostname=url.hostname)
            key = base64.b64encode(os.urandom(16)).decode('ascii')
            path = url.path.rstrip('/') + '/websocket'
            if url.query:
                path += '?' + url.query
            request = (
                f'GET {path} HTTP/1.1\r\nHost: {url.netloc}\r\n'
                f'Upgrade: websocket\r\nConnection: Upgrade\r\n'
                f'Sec-WebSocket-Key: {key}\r\nSec-WebSocket-Version: 13\r\n\r\n'
            )
            sock.sendall(request.encode('ascii'))
            data = bytearray()
            while b'\r\n\r\n' not in data:
                chunk = sock.recv(4096)
                if not chunk or len(data) + len(chunk) > 16384:
                    raise OSError('Incomplete WebSocket handshake')
                data.extend(chunk)
            headers, tail = data.split(b'\r\n\r\n', 1)
            status, *headers = headers.decode('latin1').split('\r\n')
            fields = {k.lower(): v.strip() for k, _, v in (line.partition(':') for line in headers)}
            if (status.split()[1:2] != ['101'] or fields.get('upgrade', '').lower() != 'websocket'
                    or 'upgrade' not in [v.strip() for v in fields.get('connection', '').lower().split(',')]
                    or fields.get('sec-websocket-accept') != accept_key(key)):
                raise OSError(f'WebSocket upgrade rejected: {status}')
            return cls(sock, client=True, prelude=tail)
        except BaseException:
            sock.close()
            raise

    def close(self):
        self.sock.close()

    def send(self, opcode, payload=b''):
        size = len(payload)
        mask = 128 if self.client else 0
        if size < 126:
            header = bytes((128 | opcode, mask | size))
        elif size < 65536:
            header = struct.pack('!BBH', 128 | opcode, mask | 126, size)
        else:
            header = struct.pack('!BBQ', 128 | opcode, mask | 127, size)
        if self.client:
            key = os.urandom(4)
            header += key
            payload = _mask(payload, key)
        self.sock.sendall(header + payload)

    def send_json(self, message):
        self.send(TEXT, json.dumps(message, separators=(',', ':')).encode('utf-8'))

    def _frame(self):
        buf = self._buf
        if len(buf) < 2:
            return None
        first, second = buf[:2]
        opcode, end = first & 15, bool(first & 128)
        masked, size = bool(second & 128), second & 127
        if first & 112 or masked == self.client or opcode not in (0, TEXT, CLOSE, PING, PONG):
            raise OSError('Invalid WebSocket frame')
        if opcode >= CLOSE and (not end or size > 125):
            raise OSError('Invalid WebSocket control frame')
        offset = 2
        if size >= 126:
            fmt = '!H' if size == 126 else '!Q'
            offset += struct.calcsize(fmt)
            if len(buf) < offset:
                return None
            size = struct.unpack_from(fmt, buf, 2)[0]
        if size > MAX_MESSAGE:
            raise OSError('WebSocket frame exceeds size limit')
        start = offset + (4 if masked else 0)
        if len(buf) < start + size:
            return None
        data = bytes(buf[start:start + size])
        if masked:
            data = _mask(data, buf[offset:start])
        del buf[:start + size]
        return opcode, end, data

    def receive(self, timeout, wake=None):
        """Return (opcode, bytes), or None on timeout/wake, retaining partial frames."""
        while True:
            frame = self._frame()
            if frame is None:
                tls_pending = getattr(self.sock, 'pending', None)
                if tls_pending is None or not tls_pending():
                    sockets = [self.sock] if wake is None else [self.sock, wake]
                    ready, _, _ = select.select(sockets, [], [], timeout)
                    if wake in ready:
                        wake.recv(4096)
                        return None
                    if not ready:
                        return None
                chunk = self.sock.recv(16384)
                if not chunk:
                    raise OSError('WebSocket closed')
                self._buf.extend(chunk)
                # Let the caller check its deadlines even on a slowly trickling frame.
                timeout = 0
                continue
            opcode, end, data = frame
            if opcode == TEXT:
                if self._parts is not None:
                    raise OSError('Interrupted WebSocket message')
                if end:
                    return TEXT, data
                self._parts = bytearray(data)
            elif opcode == 0:
                if self._parts is None or len(self._parts) + len(data) > MAX_MESSAGE:
                    raise OSError('Invalid WebSocket continuation')
                self._parts.extend(data)
                if end:
                    data, self._parts = self._parts, None
                    return TEXT, bytes(data)
            elif opcode == PING:
                self.send(PONG, data)
                return PING, data
            elif opcode == CLOSE:
                self.send(CLOSE, data)
                raise OSError('WebSocket closed')
            else:
                return opcode, data
