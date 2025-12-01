import asyncio
import socket
from typing import Optional

from ..utils.tcp_serializer import TCPSerializer


class TCPClient:


    def __init__(
        self,
        host: str,
        port: int,
        timeout: float = 5.0,
        reconnect_attempts: int = 3,
        reconnect_delay: float = 1.0,
        serializer: Optional[TCPSerializer] = None
    ):
        self.host = host
        self.port = port
        self.timeout = timeout
        self.reconnect_attempts = reconnect_attempts
        self.reconnect_delay = reconnect_delay
        self.serializer = serializer or TCPSerializer()

        self.reader: asyncio.StreamReader | None = None
        self.writer: asyncio.StreamWriter | None = None

    async def connect(self):
        """Establece conexión TCP con soporte para reintentos."""
        attempts = 0

        while attempts < self.reconnect_attempts:
            try:
                self.reader, self.writer = await asyncio.wait_for(
                    asyncio.open_connection(self.host, self.port),
                    timeout=self.timeout
                )
                return True

            except (asyncio.TimeoutError, ConnectionRefusedError, OSError):
                attempts += 1
                await asyncio.sleep(self.reconnect_delay)

        raise ConnectionError(f"TCP: No se pudo conectar a {self.host}:{self.port}")

    async def ensure_connection(self):
        """Reconecta si la conexión está caída."""
        if not self.writer or self.writer.is_closing():
            await self.connect()

    async def send(self, data: dict) -> None:
        """Envía una estructura (dict) serializada a través de TCP."""
        await self.ensure_connection()

        message = self.serializer.serialize(data)
        self.writer.write(message + b"\n")  # mensajes delimitados por línea
        await self.writer.drain()

    async def receive(self) -> dict:
        """Recibe un mensaje TCP y lo deserializa."""
        await self.ensure_connection()

        try:
            raw_data = await asyncio.wait_for(self.reader.readline(), timeout=self.timeout)
            if not raw_data:
                raise ConnectionError("TCP: Conexión cerrada por el servidor")

            return self.serializer.deserialize(raw_data)

        except asyncio.TimeoutError:
            raise TimeoutError("TCP: Timeout esperando respuesta del servidor")

    async def send_and_receive(self, data: dict) -> dict:
        """Envía un mensaje y espera una respuesta."""
        await self.send(data)
        return await self.receive()

    async def close(self):
        """Cierra la conexión TCP adecuadamente."""
        if self.writer and not self.writer.is_closing():
            self.writer.close()
            await self.writer.wait_closed()
