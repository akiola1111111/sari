from rest_framework import serializers
from django.contrib.auth import get_user_model
from .models import (
    Department, DepartmentMember, Category, Technology,
    TechnologyMedia, TechnologyComment, TechnologyLike,
    Conversation, Message, Notification, Inquiry
)

User = get_user_model()


# ─────────────────────────────────────────────
#  USER SERIALIZERS
# ─────────────────────────────────────────────
class UserMiniSerializer(serializers.ModelSerializer):
    full_name = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = ['id', 'username', 'full_name', 'profile_picture', 'role']

    def get_full_name(self, obj):
        return obj.get_full_name() or obj.username


class UserSerializer(serializers.ModelSerializer):
    full_name = serializers.SerializerMethodField()
    password = serializers.CharField(write_only=True, required=False)

    class Meta:
        model = User
        fields = [
            'id', 'username', 'email', 'first_name', 'last_name',
            'full_name', 'role', 'phone', 'region', 'district',
            'profile_picture', 'bio', 'is_verified', 'created_at', 'password'
        ]
        read_only_fields = ['is_verified', 'created_at']

    def get_full_name(self, obj):
        return obj.get_full_name() or obj.username

    def create(self, validated_data):
        password = validated_data.pop('password', None)
        user = super().create(validated_data)
        if password:
            user.set_password(password)
            user.save()
        return user

    def update(self, instance, validated_data):
        password = validated_data.pop('password', None)
        user = super().update(instance, validated_data)
        if password:
            user.set_password(password)
            user.save()
        return user


class RegisterSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, min_length=6)
    confirm_password = serializers.CharField(write_only=True)

    class Meta:
        model = User
        fields = ['username', 'email', 'first_name', 'last_name', 'password', 'confirm_password', 'phone', 'region', 'district', 'role']

    def validate(self, data):
        if data['password'] != data.pop('confirm_password'):
            raise serializers.ValidationError("Passwords do not match.")
        # Only allow farmers to self-register
        if data.get('role') not in ['farmer', 'staff', 'extension_officer', 'marketing']:
            data['role'] = 'farmer'
        return data

    def create(self, validated_data):
        password = validated_data.pop('password')
        user = User(**validated_data)
        user.set_password(password)
        user.save()
        return user


# ─────────────────────────────────────────────
#  DEPARTMENT SERIALIZERS
# ─────────────────────────────────────────────
class DepartmentSerializer(serializers.ModelSerializer):
    member_count = serializers.SerializerMethodField()

    class Meta:
        model = Department
        fields = ['id', 'name', 'description', 'icon', 'email', 'phone', 'is_active', 'member_count', 'created_at']

    def get_member_count(self, obj):
        return obj.members.count()


# ─────────────────────────────────────────────
#  TECHNOLOGY SERIALIZERS
# ─────────────────────────────────────────────
class CategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = Category
        fields = ['id', 'name', 'description', 'icon', 'created_at']


class TechnologyMediaSerializer(serializers.ModelSerializer):
    class Meta:
        model = TechnologyMedia
        fields = ['id', 'media_type', 'file', 'caption', 'order', 'created_at']


class TechnologyCommentSerializer(serializers.ModelSerializer):
    user = UserMiniSerializer(read_only=True)
    replies = serializers.SerializerMethodField()

    class Meta:
        model = TechnologyComment
        fields = ['id', 'user', 'content', 'parent', 'replies', 'created_at']

    def get_replies(self, obj):
        if obj.parent is None:
            return TechnologyCommentSerializer(obj.replies.all(), many=True).data
        return []


class TechnologyListSerializer(serializers.ModelSerializer):
    category = CategorySerializer(read_only=True)
    department = DepartmentSerializer(read_only=True)
    uploaded_by = UserMiniSerializer(read_only=True)
    thumbnail_url = serializers.SerializerMethodField()
    likes_count = serializers.SerializerMethodField()
    comments_count = serializers.SerializerMethodField()
    is_liked = serializers.SerializerMethodField()

    class Meta:
        model = Technology
        fields = [
            'id', 'title', 'description', 'content_type', 'category',
            'department', 'uploaded_by', 'thumbnail', 'thumbnail_url',
            'is_featured', 'views_count', 'likes_count', 'comments_count',
            'is_liked', 'created_at'
        ]

    def get_thumbnail_url(self, obj):
        request = self.context.get('request')
        if obj.thumbnail and request:
            return request.build_absolute_uri(obj.thumbnail.url)
        return None

    def get_likes_count(self, obj):
        return obj.likes.count()

    def get_comments_count(self, obj):
        return obj.comments.count()

    def get_is_liked(self, obj):
        request = self.context.get('request')
        if request and request.user.is_authenticated:
            return obj.likes.filter(user=request.user).exists()
        return False


class TechnologyDetailSerializer(TechnologyListSerializer):
    media = TechnologyMediaSerializer(many=True, read_only=True)
    comments = serializers.SerializerMethodField()

    class Meta(TechnologyListSerializer.Meta):
        fields = TechnologyListSerializer.Meta.fields + ['media', 'comments', 'updated_at']

    def get_comments(self, obj):
        top_level = obj.comments.filter(parent=None)
        return TechnologyCommentSerializer(top_level, many=True).data


class TechnologyCreateSerializer(serializers.ModelSerializer):
    class Meta:
        model = Technology
        fields = ['title', 'description', 'content_type', 'category', 'department', 'thumbnail', 'is_published', 'is_featured']

    def create(self, validated_data):
        validated_data['uploaded_by'] = self.context['request'].user
        return super().create(validated_data)


# ─────────────────────────────────────────────
#  MESSAGING SERIALIZERS
# ─────────────────────────────────────────────
class MessageSerializer(serializers.ModelSerializer):
    sender = UserMiniSerializer(read_only=True)

    class Meta:
        model = Message
        fields = ['id', 'conversation', 'sender', 'content', 'attachment', 'is_read', 'created_at']
        read_only_fields = ['sender']


class ConversationSerializer(serializers.ModelSerializer):
    participants = UserMiniSerializer(many=True, read_only=True)
    last_message = serializers.SerializerMethodField()
    unread_count = serializers.SerializerMethodField()
    department = DepartmentSerializer(read_only=True)

    class Meta:
        model = Conversation
        fields = ['id', 'conversation_type', 'participants', 'department', 'subject', 'last_message', 'unread_count', 'created_at', 'updated_at']

    def get_last_message(self, obj):
        msg = obj.messages.order_by('-created_at').first()
        if msg:
            return {
                'id': msg.id,
                'content': msg.content[:100],
                'sender': msg.sender.get_full_name() or msg.sender.username,
                'created_at': msg.created_at,
            }
        return None

    def get_unread_count(self, obj):
        request = self.context.get('request')
        if request and request.user.is_authenticated:
            return obj.messages.filter(is_read=False).exclude(sender=request.user).count()
        return 0


class ConversationCreateSerializer(serializers.Serializer):
    participant_ids = serializers.ListField(child=serializers.IntegerField())
    department_id = serializers.IntegerField(required=False)
    subject = serializers.CharField(max_length=200, required=False, allow_blank=True)
    conversation_type = serializers.ChoiceField(choices=['direct', 'department'], default='direct')
    initial_message = serializers.CharField(required=False, allow_blank=True)


# ─────────────────────────────────────────────
#  NOTIFICATION SERIALIZER
# ─────────────────────────────────────────────
class NotificationSerializer(serializers.ModelSerializer):
    class Meta:
        model = Notification
        fields = ['id', 'notification_type', 'title', 'body', 'is_read', 'related_id', 'created_at']


# ─────────────────────────────────────────────
#  INQUIRY SERIALIZER
# ─────────────────────────────────────────────
class InquirySerializer(serializers.ModelSerializer):
    farmer = UserMiniSerializer(read_only=True)
    department = DepartmentSerializer(read_only=True)
    department_id = serializers.PrimaryKeyRelatedField(
        queryset=Department.objects.all(), source='department', write_only=True
    )
    assigned_to = UserMiniSerializer(read_only=True)

    class Meta:
        model = Inquiry
        fields = ['id', 'farmer', 'department', 'department_id', 'subject', 'message', 'status', 'assigned_to', 'created_at', 'updated_at']
        read_only_fields = ['farmer', 'status', 'assigned_to']

    def create(self, validated_data):
        validated_data['farmer'] = self.context['request'].user
        return super().create(validated_data)
