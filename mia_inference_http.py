"""Interruptible loopback requests for desktop turns."""
from contextlib import contextmanager
from http.client import HTTPConnection
from io import BytesIO
from socket import SHUT_RDWR
from threading import Event, Thread
from time import monotonic
from urllib.error import HTTPError
from urllib.parse import urlsplit


class AnswerCancelled(Exception):
    """A desktop turn was invalidated and its answer must be discarded."""


@contextmanager
def interruptible_chat(port, request, timeout, cancel):
    url = urlsplit(request.full_url)
    if url.scheme != "http" or url.netloc != f"127.0.0.1:{port}" or url.path not in ("/api/chat", "/api/generate"):
        raise ValueError("Only the selected loopback inference endpoint is allowed.")
    if cancel.is_set():
        raise AnswerCancelled()
    deadline = monotonic() + timeout
    connection = HTTPConnection("127.0.0.1", port, timeout=timeout)
    finished = Event()
    watcher = None
    try:
        connection.connect()
        sock = connection.sock

        def interrupt():
            # shutdown also wakes a read that has not received HTTP headers.
            # The request owner closes the response and socket in its own thread.
            while not finished.is_set():
                remaining = deadline - monotonic()
                if remaining <= 0 or cancel.is_set():
                    try:
                        sock.shutdown(SHUT_RDWR)
                    except OSError:
                        pass
                    return
                finished.wait(min(.05, remaining))

        watcher = Thread(target=interrupt, daemon=True)
        watcher.start()
        if cancel.is_set():
            raise AnswerCancelled()
        connection.request("POST", url.path, request.data,
                           {**dict(request.header_items()), "Connection": "close"})
        with connection.getresponse() as response:
            if response.status != 200:
                body = BytesIO(response.read(4097))
                raise HTTPError(request.full_url, response.status, response.reason, response.headers, body)
            yield response
        if cancel.is_set():
            raise AnswerCancelled()
        if monotonic() >= deadline:
            raise TimeoutError("Local inference deadline expired.")
    except Exception as exc:
        if cancel.is_set():
            raise AnswerCancelled() from exc
        if monotonic() >= deadline:
            raise TimeoutError("Local inference deadline expired.") from exc
        raise
    finally:
        finished.set()
        if watcher is not None:
            watcher.join()
        connection.close()
