import json
from channels.generic.websocket import AsyncWebsocketConsumer
from channels.db import database_sync_to_async
from django.contrib.auth import get_user_model

User = get_user_model()


class ChatConsumer(AsyncWebsocketConsumer):
    """
    WebSocket consumer for real-time messaging between farmers and SARI staff.
    Connect: ws://localhost:8000/ws/chat/<conversation_id>/
    """

    async def connect(self):
        self.conversation_id = self.scope['url_route']['kwargs']['conversation_id']
        self.room_group_name = f'chat_{self.conversation_id}'

        # Join room group
        await self.channel_layer.group_add(
            self.room_group_name,
            self.channel_name
        )
        await self.accept()

    async def disconnect(self, close_code):
        await self.channel_layer.group_discard(
            self.room_group_name,
            self.channel_name
        )

    async def receive(self, text_data):
        try:
            data = json.loads(text_data)
            message_type = data.get('type', 'message')

            if message_type == 'message':
                content = data.get('content', '')
                sender_id = data.get('sender_id')

                if content and sender_id:
                    # Save to DB
                    msg = await self.save_message(sender_id, content)

                    # Broadcast to group
                    await self.channel_layer.group_send(
                        self.room_group_name,
                        {
                            'type': 'chat_message',
                            'message': {
                                'id': msg['id'],
                                'content': msg['content'],
                                'sender_id': msg['sender_id'],
                                'sender_name': msg['sender_name'],
                                'sender_avatar': msg['sender_avatar'],
                                'created_at': msg['created_at'],
                            }
                        }
                    )

            elif message_type == 'typing':
                sender_id = data.get('sender_id')
                await self.channel_layer.group_send(
                    self.room_group_name,
                    {
                        'type': 'typing_indicator',
                        'sender_id': sender_id,
                        'is_typing': data.get('is_typing', False),
                    }
                )
        except json.JSONDecodeError:
            pass

    async def chat_message(self, event):
        await self.send(text_data=json.dumps({
            'type': 'message',
            'message': event['message']
        }))

    async def typing_indicator(self, event):
        await self.send(text_data=json.dumps({
            'type': 'typing',
            'sender_id': event['sender_id'],
            'is_typing': event['is_typing'],
        }))

    @database_sync_to_async
    def save_message(self, sender_id, content):
        from .models import Message, Conversation
        try:
            conv = Conversation.objects.get(pk=self.conversation_id)
            sender = User.objects.get(pk=sender_id)
            msg = Message.objects.create(
                conversation=conv,
                sender=sender,
                content=content
            )
            conv.save()  # Update timestamp
            return {
                'id': msg.id,
                'content': msg.content,
                'sender_id': sender.id,
                'sender_name': sender.get_full_name() or sender.username,
                'sender_avatar': sender.profile_picture.url if sender.profile_picture else None,
                'created_at': msg.created_at.isoformat(),
            }
        except Exception as e:
            return {'error': str(e)}


class NotificationConsumer(AsyncWebsocketConsumer):
    """
    WebSocket consumer for real-time notifications.
    Connect: ws://localhost:8000/ws/notifications/<user_id>/
    """

    async def connect(self):
        self.user_id = self.scope['url_route']['kwargs']['user_id']
        self.group_name = f'notifications_{self.user_id}'

        await self.channel_layer.group_add(
            self.group_name,
            self.channel_name
        )
        await self.accept()

    async def disconnect(self, close_code):
        await self.channel_layer.group_discard(
            self.group_name,
            self.channel_name
        )

    async def receive(self, text_data):
        pass  # Notifications are server-push only

    async def send_notification(self, event):
        await self.send(text_data=json.dumps({
            'type': 'notification',
            'notification': event['notification']
        }))
