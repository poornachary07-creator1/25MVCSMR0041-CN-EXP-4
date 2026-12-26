"""Send a text message or file and wait for the server's acknowledgement."""
import hashlib
import socket
import struct
import sys
from pathlib import Path

HOST = sys.argv[1] if len(sys.argv) > 1 else "127.0.0.1"
PORT = 50504


def send(name, data):
    name_bytes = name.encode("utf-8")
    if len(name_bytes) > 255 or len(data) > 50 * 1024 * 1024:
        raise ValueError("Maximum file size is 50 MiB and name length is 255 bytes")
    header = struct.pack("!HQ", len(name_bytes), len(data))
    with socket.create_connection((HOST, PORT), timeout=30) as client:
        client.sendall(header + name_bytes + hashlib.sha256(data).digest())
        client.sendall(data)
        client.shutdown(socket.SHUT_WR)
        reply = bytearray()
        while True:
            chunk = client.recv(1024)
            if not chunk:
                break
            reply.extend(chunk)
            if len(reply) > 4096:
                raise ValueError("Invalid acknowledgement")
        print("Server:", reply.decode("utf-8") or "No acknowledgement")


def main():
    print(f"TCP client | Server {HOST}:{PORT}")
    while True:
        choice = input("1. Send text   2. Send file   3. Exit\nChoice: ").strip()
        try:
            if choice == "1":
                message = input("Message: ").encode("utf-8")
                if len(message) > 65536:
                    raise ValueError("Text exceeds 64 KiB")
                send("", message)
            elif choice == "2":
                path = Path(input("File path: ").strip().strip('"'))
                if not path.is_file():
                    raise ValueError("Enter the path of an existing file")
                with path.open("rb") as source:
                    data = source.read(50 * 1024 * 1024 + 1)
                print(f"Sending {path.name} ({len(data)} bytes)")
                send(path.name, data)
            elif choice == "3":
                break
            else:
                print("Choose 1, 2 or 3.")
        except (OSError, ValueError) as error:
            print("Transfer error:", error)


if __name__ == "__main__":
    main()
