"""WebSocket consumer: live notification ping channel (ws/notifications/)."""
import json

from channels.generic.websocket import AsyncWebsocketConsumer


class NotificationConsumer(AsyncWebsocketConsumer):
    async def connect(self):
        await self.accept()
        await self.send(text_data=json.dumps({"type": "connected",
                                              "message": "FlexFlow live channel ready"}))

    async def receive(self, text_data=None, bytes_data=None):
        await self.send(text_data=json.dumps({"type": "pong"}))
