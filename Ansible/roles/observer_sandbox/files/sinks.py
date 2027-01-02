"""A local SMTP receiver and a fake cellular modem, without external recipients."""
from email.message import EmailMessage
import smtplib
import socketserver
from threading import Thread


class Handler(socketserver.StreamRequestHandler):
    def handle(self):
        self.connection.settimeout(4)
        self.wfile.write(b'220 fixture ready\r\n')
        while line := self.rfile.readline(2048):
            if line.upper() == b'DATA\r\n':
                self.wfile.write(b'354 go ahead\r\n')
                data = []
                while chunk := self.rfile.readline(2048):
                    if chunk == b'.\r\n':
                        break
                    data.append(chunk)
                self.server.receipts.append(b''.join(data))
            elif line.upper() == b'QUIT\r\n':
                self.wfile.write(b'221 closing\r\n')
                return
            self.wfile.write(b'250 ok\r\n')


class Mailbox:
    def __init__(self):
        self.server = socketserver.TCPServer(('127.0.0.1', 0), Handler)
        self.server.receipts = []
        Thread(target=self.server.serve_forever, daemon=True).start()

    def send(self, key, source, kind, utc):
        msg = EmailMessage()
        msg['From'] = 'fixture@example.invalid'
        msg['To'] = 'sink@example.invalid'
        msg['Subject'] = f'{kind} {source}'
        msg['X-Incident'] = key
        msg.set_content(f'{utc} {source} {kind}')
        with smtplib.SMTP(*self.server.server_address, timeout=3) as client:
            client.send_message(msg)

    def close(self):
        self.server.shutdown()
        self.server.server_close()


class Modem:
    def __init__(self):
        self.calls = []
        self.available = True
        self.attempts = 0

    def send(self, key, kind):
        self.attempts += 1
        if not self.available:
            raise OSError('Simulated cellular outage')
        self.calls.append((key, kind))
