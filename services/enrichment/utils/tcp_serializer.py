import json

class TCPSerializer:
    """
    Serializador simple basado en JSON con soporte para bytes.
    Se puede reemplazar por msgpack, protobuf, etc.
    """

    @staticmethod
    def serialize(data: dict) -> bytes:
        return json.dumps(data).encode("utf-8")

    @staticmethod
    def deserialize(raw: bytes) -> dict:
        return json.loads(raw.decode("utf-8"))
