"""Receive one text message or file per TCP connection."""
import hashlib
import socket
import struct
import sys
import tempfile
from pathlib import Path

HOST = sys.argv[1] if len(sys.argv) > 1 else "127.0.0.1"
PORT = 50504
INBOX = Path(__file__).resolve().parent / "received"


def read_exact(conn, count):
    """TCP may split one send across multiple reads."""
    data = bytearray()
    while len(data) < count:
        chunk = conn.recv(count - len(data))
        if not chunk:
            raise ConnectionError("Transfer interrupted")
        data.extend(chunk)
    return bytes(data)


def receive(conn):
    # Network byte order: 2 bytes for name length, 8 for payload length.
    name_len, size = struct.unpack("!HQ", read_exact(conn, 10))
    if name_len > 255 or size > 50 * 1024 * 1024:
        raise ValueError("Name or payload too large")
    name = read_exact(conn, name_len).decode("utf-8")
    expected = read_exact(conn, 32)
    if not name and size > 65536:
        raise ValueError("Text too long")

    # Keep incomplete transfers out of the inbox.
    digest = hashlib.sha256()
    with tempfile.TemporaryFile() as temp:
        remaining = size
        while remaining:
            block = read_exact(conn, min(65536, remaining))
            temp.write(block)
            digest.update(block)
            remaining -= len(block)
        if digest.digest() != expected:
            raise ValueError("SHA-256 mismatch")
        temp.seek(0)
        if name:
            # Ignore directory paths and never overwrite an earlier copy.
            safe = "".join(c if c.isalnum() or c in "._-" else "_" for c in name)
            INBOX.mkdir(exist_ok=True)
            with tempfile.NamedTemporaryFile(dir=INBOX, prefix="copy_",
                    suffix="_" + safe[:80], delete=False) as dest:
                try:
                    while True:
                        block = temp.read(65536)
                        if not block:
                            break
                        dest.write(block)
                    dest.flush()
                except OSError:
                    dest.close()
                    Path(dest.name).unlink()
                    raise
            print("Saved:", Path(dest.name).name)
        else:
            print("Message:", temp.read().decode("utf-8"))
    return f"OK: {size} bytes received, SHA-256 verified"


def main():
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as server:
        server.bind((HOST, PORT))
        server.listen(5)
        print(f"TCP server listening on {HOST}:{PORT} (Ctrl+C to stop)")
        while True:
            conn, address = server.accept()
            with conn:
                print("Connected:", address)
                conn.settimeout(30)
                try:
                    reply = receive(conn)
                except (OSError, ValueError) as error:
                    reply = f"ERROR: {error}"
                print(reply)
                try:
                    conn.sendall(reply.encode("utf-8"))
                except OSError:
                    print("Client disconnected before acknowledgement")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\nServer stopped")
    except OSError as error:
        sys.exit(f"Server error: {error}")
