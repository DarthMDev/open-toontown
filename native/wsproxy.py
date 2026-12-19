"""Local TCP <-> WebSocket loopback proxy for connecting native Panda3D through Cloudflare WSS."""

import asyncio
import atexit
import ssl
import threading
from urllib.parse import urlparse, urlunparse


def derive_ws_url(server_url):
    """Convert an HTTP(S)/WS(S) server base URL into its WebSocket /ws endpoint."""
    raw = (server_url or '').strip()
    if not raw:
        return ''
    if '://' not in raw:
        raw = 'https://' + raw
    parsed = urlparse(raw)
    scheme = parsed.scheme.lower()
    if scheme in ('http', 'ws'):
        ws_scheme = 'ws'
    elif scheme in ('https', 'wss'):
        ws_scheme = 'wss'
    else:
        raise ValueError('Unsupported server URL scheme: %s' % parsed.scheme)
    path = parsed.path.rstrip('/')
    if not path.endswith('/ws'):
        path = (path + '/ws') if path else '/ws'
    return urlunparse((ws_scheme, parsed.netloc, path, '', '', ''))


def _build_ssl_context(ws_url, ssl_verify=True):
    if not ws_url.lower().startswith('wss://'):
        return None
    if not ssl_verify:
        ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
        ctx.check_hostname = False
        ctx.verify_mode = ssl.CERT_NONE
        return ctx
    try:
        import certifi
        return ssl.create_default_context(cafile=certifi.where())
    except ImportError:
        return ssl.create_default_context()


class LocalWSProxy:
    """Listens on 127.0.0.1:<port> and bridges Panda3D TCP connections to a remote WebSocket endpoint."""

    def __init__(self, ws_url, host='127.0.0.1', port=0, ssl_verify=True):
        self.ws_url = ws_url
        self.host = host
        self.port = int(port)
        self.ssl_verify = bool(ssl_verify)
        self.bound_port = None
        self._loop = None
        self._server = None
        self._thread = None
        self._ready = threading.Event()
        self._error = None
        self._stopped = False

    def start(self, timeout=5.0):
        """Start the background proxy thread and return the bound local TCP port."""
        if self._thread is not None and self._thread.is_alive():
            return self.bound_port
        self._ready.clear()
        self._error = None
        self._stopped = False
        self._thread = threading.Thread(target=self._run_loop, name='native-ws-proxy', daemon=True)
        self._thread.start()
        if not self._ready.wait(timeout=timeout):
            raise TimeoutError('Timed out starting LocalWSProxy')
        if self._error is not None:
            raise self._error
        atexit.register(self.stop)
        return self.bound_port

    def _run_loop(self):
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        self._loop = loop
        try:
            loop.run_until_complete(self._serve())
        except Exception as exc:
            self._error = exc
            self._ready.set()
        finally:
            try:
                pending = asyncio.all_tasks(loop)
                for task in pending:
                    task.cancel()
                if pending:
                    loop.run_until_complete(asyncio.gather(*pending, return_exceptions=True))
            except Exception:
                pass
            loop.close()

    async def _serve(self):
        self._server = await asyncio.start_server(self._handle_client, self.host, self.port)
        sockets = self._server.sockets or []
        if sockets:
            self.bound_port = sockets[0].getsockname()[1]
        self._ready.set()
        try:
            await self._server.serve_forever()
        except asyncio.CancelledError:
            pass

    async def _handle_client(self, reader, writer):
        from websockets.asyncio.client import connect

        ssl_ctx = _build_ssl_context(self.ws_url, self.ssl_verify)
        connect_kwargs = {
            'max_size': None,
            'ping_interval': 20,
            'ping_timeout': 20,
        }
        if ssl_ctx is not None:
            connect_kwargs['ssl'] = ssl_ctx

        try:
            async with connect(self.ws_url, **connect_kwargs) as ws:
                async def tcp_to_ws():
                    try:
                        while True:
                            data = await reader.read(65536)
                            if not data:
                                break
                            await ws.send(data)
                    except (asyncio.CancelledError, OSError):
                        pass

                async def ws_to_tcp():
                    try:
                        async for msg in ws:
                            if isinstance(msg, str):
                                msg = msg.encode('utf-8')
                            writer.write(msg)
                            await writer.drain()
                    except (asyncio.CancelledError, OSError):
                        pass

                tasks = [
                    asyncio.create_task(tcp_to_ws()),
                    asyncio.create_task(ws_to_tcp()),
                ]
                _, pending = await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
                for task in pending:
                    task.cancel()
                await asyncio.gather(*pending, return_exceptions=True)
        except Exception:
            pass
        finally:
            try:
                writer.close()
                await writer.wait_closed()
            except Exception:
                pass

    def stop(self):
        """Shut down the local proxy server and wait briefly for the thread to exit."""
        if self._stopped:
            return
        self._stopped = True
        loop = self._loop
        server = self._server
        if loop is not None and loop.is_running():
            def _shutdown():
                if server is not None:
                    server.close()
                for task in asyncio.all_tasks(loop):
                    task.cancel()
            try:
                loop.call_soon_threadsafe(_shutdown)
            except RuntimeError:
                pass
        if self._thread is not None and self._thread.is_alive():
            self._thread.join(timeout=2.0)

    def __enter__(self):
        self.start()
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        self.stop()
        return False
