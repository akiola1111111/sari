from rest_framework import viewsets, generics, status, permissions
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.tokens import RefreshToken
from django.contrib.auth import get_user_model, authenticate
from django.db.models import Q
from django.shortcuts import get_object_or_404

from .models import (
    Department, Category, Technology, TechnologyMedia,
    TechnologyComment, TechnologyLike, Conversation, Message,
    Notification, Inquiry
)
from .serializers import (
    UserSerializer, RegisterSerializer, UserMiniSerializer,
    DepartmentSerializer, CategorySerializer,
    TechnologyListSerializer, TechnologyDetailSerializer, TechnologyCreateSerializer,
    TechnologyMediaSerializer, TechnologyCommentSerializer,
    ConversationSerializer, ConversationCreateSerializer, MessageSerializer,
    NotificationSerializer, InquirySerializer
)

User = get_user_model()


# ─────────────────────────────────────────────
#  AUTH VIEWS
# ─────────────────────────────────────────────
class RegisterView(generics.CreateAPIView):
    queryset = User.objects.all()
    serializer_class = RegisterSerializer
    permission_classes = [permissions.AllowAny]

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        refresh = RefreshToken.for_user(user)
        return Response({
            'user': UserSerializer(user, context={'request': request}).data,
            'access': str(refresh.access_token),
            'refresh': str(refresh),
        }, status=status.HTTP_201_CREATED)


class LoginView(APIView):
    permission_classes = [permissions.AllowAny]

    def post(self, request):
        username = request.data.get('username')
        password = request.data.get('password')

        if not username or not password:
            return Response({'error': 'Please provide username and password.'}, status=status.HTTP_400_BAD_REQUEST)

        user = authenticate(request, username=username, password=password)
        if not user:
            return Response({'error': 'Invalid credentials.'}, status=status.HTTP_401_UNAUTHORIZED)

        refresh = RefreshToken.for_user(user)
        return Response({
            'user': UserSerializer(user, context={'request': request}).data,
            'access': str(refresh.access_token),
            'refresh': str(refresh),
        })


class LogoutView(APIView):
    def post(self, request):
        try:
            refresh_token = request.data.get('refresh')
            token = RefreshToken(refresh_token)
            token.blacklist()
        except Exception:
            pass
        return Response({'message': 'Logged out successfully.'})


class ProfileView(generics.RetrieveUpdateAPIView):
    serializer_class = UserSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_object(self):
        return self.request.user


# ─────────────────────────────────────────────
#  USER VIEWS
# ─────────────────────────────────────────────
class UserViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = User.objects.all()
    serializer_class = UserMiniSerializer
    permission_classes = [permissions.IsAuthenticated]
    search_fields = ['username', 'first_name', 'last_name', 'email']

    @action(detail=False, methods=['get'])
    def staff(self, request):
        """List all SARI staff members"""
        staff = User.objects.filter(role__in=['staff', 'extension_officer', 'marketing', 'admin'])
        serializer = UserMiniSerializer(staff, many=True, context={'request': request})
        return Response(serializer.data)


# ─────────────────────────────────────────────
#  DEPARTMENT VIEWS
# ─────────────────────────────────────────────
class DepartmentViewSet(viewsets.ModelViewSet):
    queryset = Department.objects.filter(is_active=True)
    serializer_class = DepartmentSerializer

    def get_permissions(self):
        if self.action in ['list', 'retrieve']:
            return [permissions.AllowAny()]
        return [permissions.IsAuthenticated()]

    @action(detail=True, methods=['get'])
    def staff(self, request, pk=None):
        """Get staff members for a department"""
        department = self.get_object()
        members = User.objects.filter(departments__department=department)
        serializer = UserMiniSerializer(members, many=True, context={'request': request})
        return Response(serializer.data)


# ─────────────────────────────────────────────
#  TECHNOLOGY VIEWS
# ─────────────────────────────────────────────
class CategoryViewSet(viewsets.ModelViewSet):
    queryset = Category.objects.all()
    serializer_class = CategorySerializer

    def get_permissions(self):
        if self.action in ['list', 'retrieve']:
            return [permissions.AllowAny()]
        return [permissions.IsAuthenticated()]


class TechnologyViewSet(viewsets.ModelViewSet):
    queryset = Technology.objects.filter(is_published=True).select_related(
        'category', 'department', 'uploaded_by'
    ).prefetch_related('media', 'likes', 'comments')
    search_fields = ['title', 'description']
    filterset_fields = ['content_type', 'category', 'department', 'is_featured']
    ordering_fields = ['created_at', 'views_count', 'title']

    def get_serializer_class(self):
        if self.action == 'list':
            return TechnologyListSerializer
        if self.action == 'create':
            return TechnologyCreateSerializer
        return TechnologyDetailSerializer

    def get_permissions(self):
        if self.action in ['list', 'retrieve']:
            return [permissions.AllowAny()]
        return [permissions.IsAuthenticated()]

    def retrieve(self, request, *args, **kwargs):
        instance = self.get_object()
        # Increment view count
        Technology.objects.filter(pk=instance.pk).update(views_count=instance.views_count + 1)
        serializer = self.get_serializer(instance)
        return Response(serializer.data)

    @action(detail=True, methods=['post'], permission_classes=[permissions.IsAuthenticated])
    def like(self, request, pk=None):
        technology = self.get_object()
        like, created = TechnologyLike.objects.get_or_create(technology=technology, user=request.user)
        if not created:
            like.delete()
            return Response({'liked': False, 'likes_count': technology.likes.count()})
        return Response({'liked': True, 'likes_count': technology.likes.count()})

    @action(detail=True, methods=['get', 'post'], permission_classes=[permissions.IsAuthenticatedOrReadOnly])
    def comments(self, request, pk=None):
        technology = self.get_object()
        if request.method == 'POST':
            serializer = TechnologyCommentSerializer(data=request.data)
            serializer.is_valid(raise_exception=True)
            serializer.save(technology=technology, user=request.user)
            return Response(serializer.data, status=status.HTTP_201_CREATED)
        comments = technology.comments.filter(parent=None)
        serializer = TechnologyCommentSerializer(comments, many=True)
        return Response(serializer.data)

    @action(detail=True, methods=['post'], permission_classes=[permissions.IsAuthenticated])
    def upload_media(self, request, pk=None):
        technology = self.get_object()
        serializer = TechnologyMediaSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        serializer.save(technology=technology)
        return Response(serializer.data, status=status.HTTP_201_CREATED)

    @action(detail=False, methods=['get'])
    def featured(self, request):
        featured = Technology.objects.filter(is_published=True, is_featured=True)[:10]
        serializer = TechnologyListSerializer(featured, many=True, context={'request': request})
        return Response(serializer.data)

    @action(detail=False, methods=['get'])
    def recent(self, request):
        recent = Technology.objects.filter(is_published=True).order_by('-created_at')[:20]
        serializer = TechnologyListSerializer(recent, many=True, context={'request': request})
        return Response(serializer.data)


# ─────────────────────────────────────────────
#  MESSAGING VIEWS
# ─────────────────────────────────────────────
class ConversationViewSet(viewsets.ModelViewSet):
    serializer_class = ConversationSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        return Conversation.objects.filter(participants=self.request.user).order_by('-updated_at')

    def create(self, request, *args, **kwargs):
        serializer = ConversationCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        # Get or create conversation
        participant_ids = data['participant_ids']
        participant_ids.append(request.user.id)
        participant_ids = list(set(participant_ids))

        # Check if direct conversation already exists between two users
        if data.get('conversation_type') == 'direct' and len(participant_ids) == 2:
            other_id = [i for i in participant_ids if i != request.user.id][0]
            existing = Conversation.objects.filter(
                conversation_type='direct',
                participants=request.user
            ).filter(participants__id=other_id)
            if existing.exists():
                conv = existing.first()
                if data.get('initial_message'):
                    Message.objects.create(conversation=conv, sender=request.user, content=data['initial_message'])
                    conv.save()  # Update timestamp
                return Response(ConversationSerializer(conv, context={'request': request}).data)

        conv = Conversation.objects.create(
            conversation_type=data.get('conversation_type', 'direct'),
            subject=data.get('subject', ''),
        )
        if data.get('department_id'):
            try:
                dept = Department.objects.get(pk=data['department_id'])
                conv.department = dept
                conv.save()
            except Department.DoesNotExist:
                pass

        participants = User.objects.filter(id__in=participant_ids)
        conv.participants.set(participants)

        if data.get('initial_message'):
            Message.objects.create(conversation=conv, sender=request.user, content=data['initial_message'])

        return Response(ConversationSerializer(conv, context={'request': request}).data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=['get', 'post'])
    def messages(self, request, pk=None):
        conversation = self.get_object()
        if not conversation.participants.filter(id=request.user.id).exists():
            return Response({'error': 'Unauthorized'}, status=status.HTTP_403_FORBIDDEN)

        if request.method == 'POST':
            content = request.data.get('content', '')
            if not content.strip():
                return Response({'error': 'Message cannot be empty.'}, status=status.HTTP_400_BAD_REQUEST)
            msg = Message.objects.create(conversation=conversation, sender=request.user, content=content)
            # Mark others' messages as read
            Message.objects.filter(conversation=conversation, is_read=False).exclude(sender=request.user).update(is_read=True)
            conversation.save()  # Update timestamp
            return Response(MessageSerializer(msg, context={'request': request}).data, status=status.HTTP_201_CREATED)

        # Mark messages as read
        Message.objects.filter(conversation=conversation, is_read=False).exclude(sender=request.user).update(is_read=True)
        messages = conversation.messages.all()
        serializer = MessageSerializer(messages, many=True, context={'request': request})
        return Response(serializer.data)


# ─────────────────────────────────────────────
#  NOTIFICATION VIEWS
# ─────────────────────────────────────────────
class NotificationViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = NotificationSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        return Notification.objects.filter(user=self.request.user)

    @action(detail=True, methods=['post'])
    def mark_read(self, request, pk=None):
        notification = self.get_object()
        notification.is_read = True
        notification.save()
        return Response({'status': 'read'})

    @action(detail=False, methods=['post'])
    def mark_all_read(self, request):
        Notification.objects.filter(user=request.user, is_read=False).update(is_read=True)
        return Response({'status': 'all read'})

    @action(detail=False, methods=['get'])
    def unread_count(self, request):
        count = Notification.objects.filter(user=request.user, is_read=False).count()
        return Response({'unread_count': count})


# ─────────────────────────────────────────────
#  INQUIRY VIEWS
# ─────────────────────────────────────────────
class InquiryViewSet(viewsets.ModelViewSet):
    serializer_class = InquirySerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        user = self.request.user
        if user.is_sari_staff:
            # Staff sees inquiries for their department
            dept_ids = user.departments.values_list('department_id', flat=True)
            return Inquiry.objects.filter(department_id__in=dept_ids).order_by('-created_at')
        return Inquiry.objects.filter(farmer=user).order_by('-created_at')

    @action(detail=True, methods=['post'], permission_classes=[permissions.IsAuthenticated])
    def update_status(self, request, pk=None):
        inquiry = self.get_object()
        new_status = request.data.get('status')
        if new_status not in ['pending', 'in_progress', 'resolved', 'closed']:
            return Response({'error': 'Invalid status.'}, status=status.HTTP_400_BAD_REQUEST)
        inquiry.status = new_status
        inquiry.assigned_to = request.user
        inquiry.save()
        return Response(InquirySerializer(inquiry, context={'request': request}).data)


# ─────────────────────────────────────────────
#  DASHBOARD / STATS VIEW
# ─────────────────────────────────────────────
class DashboardView(APIView):
    permission_classes = [permissions.AllowAny]

    def get(self, request):
        return Response({
            'total_technologies': Technology.objects.filter(is_published=True).count(),
            'total_departments': Department.objects.filter(is_active=True).count(),
            'total_farmers': User.objects.filter(role='farmer').count(),
            'featured_technologies': TechnologyListSerializer(
                Technology.objects.filter(is_published=True, is_featured=True)[:5],
                many=True, context={'request': request}
            ).data,
            'recent_technologies': TechnologyListSerializer(
                Technology.objects.filter(is_published=True).order_by('-created_at')[:5],
                many=True, context={'request': request}
            ).data,
            'departments': DepartmentSerializer(
                Department.objects.filter(is_active=True),
                many=True, context={'request': request}
            ).data,
        })
