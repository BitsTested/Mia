"""Interruptible loopback requests for desktop turns."""
from contextlib import contextmanager
from http.client import HTTPConnection, HTTPResponse
from io import BufferedReader, BytesIO, RawIOBase
from select import select
from time import monotonic
from urllib.error import HTTPError
from urllib.parse import urlsplit


class AnswerCancelled(Exception):
    """A desktop turn was invalidated and its answer must be discarded."""


def check_interruption(cancel, deadline):
    if cancel.is_set():
        raise AnswerCancelled()
    remaining = (deadline.deadline if isinstance(deadline, StreamBudget) else deadline) - monotonic()
    if remaining <= 0:
        raise TimeoutError("Local inference deadline expired.")
    return remaining


class StreamBudget:
    """One absolute bound and two no-progress limits. Only text advances the latter."""
    def __init__(self, maximum, first, stall, now=monotonic):
        self.maximum, self.first, self.stall, self.now = maximum, first, stall, now

    def start(self):
        now = self.now()
        self.limit = now + self.maximum
        self.deadline = min(self.limit, now + self.first)

    def progress(self):
        now = self.now()
        if now >= self.deadline:
            raise TimeoutError("Local inference stopped making progress.")
        self.deadline = min(self.limit, now + self.stall)


class InterruptibleReader(RawIOBase):
    """Poll the socket without putting a timeout on HTTP's buffered stream."""

    def __init__(self, sock, cancel, deadline):
        super().__init__()
        self.sock = sock
        self.cancel = cancel
        self.deadline = deadline

    def readable(self):
        return True

    def makefile(self, _mode):
        return BufferedReader(self)

    def readinto(self, destination):
        while True:
            remaining = check_interruption(self.cancel, self.deadline)
            readable, _, _ = select([self.sock], [], [], min(.05, remaining))
            if readable:
                try:
                    return self.sock.recv_into(destination)
                except BlockingIOError:
                    continue


@contextmanager
def interruptible_chat(port, request, timeout, cancel):
    url = urlsplit(request.full_url)
    if url.scheme != "http" or url.netloc != f"127.0.0.1:{port}" or url.path not in ("/api/chat", "/api/generate"):
        raise ValueError("Only the selected loopback inference endpoint is allowed.")
    if isinstance(timeout, StreamBudget):
        deadline = timeout
        deadline.start()
        timeout = deadline.maximum
    else:
        deadline = monotonic() + timeout
    check_interruption(cancel, deadline)
    connection = HTTPConnection("127.0.0.1", port, timeout=min(2, timeout))
    try:
        connection.connect()
        check_interruption(cancel, deadline)
        connection.request("POST", url.path, request.data,
                           {**dict(request.header_items()), "Connection": "close"})
        sock = connection.sock
        sock.setblocking(False)
        with HTTPResponse(InterruptibleReader(sock, cancel, deadline), method="POST") as response:
            response.begin()
            if response.status != 200:
                body = BytesIO(response.read(4097))
                raise HTTPError(request.full_url, response.status, response.reason, response.headers, body)
            yield response
        check_interruption(cancel, deadline)
    finally:
        connection.close()
