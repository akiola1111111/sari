from django.db import models
from django.contrib.auth.models import AbstractUser
from django.utils import timezone


# ─────────────────────────────────────────────
#  USER MODEL
# ─────────────────────────────────────────────
class User(AbstractUser):
    ROLE_CHOICES = [
        ('farmer', 'Farmer'),
        ('staff', 'Staff'),
        ('extension_officer', 'Extension Officer'),
        ('marketing', 'Marketing'),
        ('admin', 'Admin'),
    ]
    role = models.CharField(max_length=20, choices=ROLE_CHOICES, default='farmer')
    phone = models.CharField(max_length=20, blank=True)
    region = models.CharField(max_length=100, blank=True)
    district = models.CharField(max_length=100, blank=True)
    profile_picture = models.ImageField(upload_to='profiles/', blank=True, null=True)
    bio = models.TextField(blank=True)
    is_verified = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.get_full_name() or self.username} ({self.role})"

    @property
    def is_sari_staff(self):
        return self.role in ['staff', 'extension_officer', 'marketing', 'admin']


# ─────────────────────────────────────────────
#  DEPARTMENT MODEL
# ─────────────────────────────────────────────
class Department(models.Model):
    name = models.CharField(max_length=100)
    description = models.TextField(blank=True)
    icon = models.CharField(max_length=50, blank=True, help_text="Icon name e.g. 'agriculture'")
    email = models.EmailField(blank=True)
    phone = models.CharField(max_length=20, blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.name


class DepartmentMember(models.Model):
    department = models.ForeignKey(Department, on_delete=models.CASCADE, related_name='members')
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='departments')
    is_head = models.BooleanField(default=False)
    joined_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ('department', 'user')

    def __str__(self):
        return f"{self.user} - {self.department}"


# ─────────────────────────────────────────────
#  TECHNOLOGY / CONTENT MODEL
# ─────────────────────────────────────────────
CONTENT_TYPE_CHOICES = [
    ('variety', 'Crop Variety'),
    ('seed', 'Seed Technology'),
    ('technique', 'Farming Technique'),
    ('pest_control', 'Pest & Disease Control'),
    ('equipment', 'Equipment & Tools'),
    ('market', 'Market Information'),
    ('other', 'Other'),
]


class Category(models.Model):
    name = models.CharField(max_length=100)
    description = models.TextField(blank=True)
    icon = models.CharField(max_length=50, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name_plural = 'Categories'

    def __str__(self):
        return self.name


class Technology(models.Model):
    title = models.CharField(max_length=200)
    description = models.TextField()
    content_type = models.CharField(max_length=20, choices=CONTENT_TYPE_CHOICES, default='other')
    category = models.ForeignKey(Category, on_delete=models.SET_NULL, null=True, blank=True, related_name='technologies')
    department = models.ForeignKey(Department, on_delete=models.SET_NULL, null=True, blank=True, related_name='technologies')
    uploaded_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, related_name='uploaded_technologies')
    thumbnail = models.ImageField(upload_to='technology/thumbnails/', blank=True, null=True)
    is_published = models.BooleanField(default=True)
    is_featured = models.BooleanField(default=False)
    views_count = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']
        verbose_name_plural = 'Technologies'

    def __str__(self):
        return self.title


class TechnologyMedia(models.Model):
    MEDIA_TYPE_CHOICES = [
        ('image', 'Image'),
        ('video', 'Video'),
        ('document', 'Document'),
    ]
    technology = models.ForeignKey(Technology, on_delete=models.CASCADE, related_name='media')
    media_type = models.CharField(max_length=10, choices=MEDIA_TYPE_CHOICES)
    file = models.FileField(upload_to='technology/media/')
    caption = models.CharField(max_length=300, blank=True)
    order = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['order', 'created_at']

    def __str__(self):
        return f"{self.technology.title} - {self.media_type}"


class TechnologyComment(models.Model):
    technology = models.ForeignKey(Technology, on_delete=models.CASCADE, related_name='comments')
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='comments')
    content = models.TextField()
    parent = models.ForeignKey('self', on_delete=models.CASCADE, null=True, blank=True, related_name='replies')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['created_at']

    def __str__(self):
        return f"Comment by {self.user} on {self.technology}"


class TechnologyLike(models.Model):
    technology = models.ForeignKey(Technology, on_delete=models.CASCADE, related_name='likes')
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='liked_technologies')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ('technology', 'user')


# ─────────────────────────────────────────────
#  MESSAGING MODEL
# ─────────────────────────────────────────────
class Conversation(models.Model):
    CONVERSATION_TYPE = [
        ('direct', 'Direct Message'),
        ('department', 'Department Chat'),
    ]
    conversation_type = models.CharField(max_length=20, choices=CONVERSATION_TYPE, default='direct')
    participants = models.ManyToManyField(User, related_name='conversations')
    department = models.ForeignKey(Department, on_delete=models.SET_NULL, null=True, blank=True, related_name='conversations')
    subject = models.CharField(max_length=200, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-updated_at']

    def __str__(self):
        return f"Conversation #{self.pk} ({self.conversation_type})"

    @property
    def last_message(self):
        return self.messages.order_by('-created_at').first()


class Message(models.Model):
    conversation = models.ForeignKey(Conversation, on_delete=models.CASCADE, related_name='messages')
    sender = models.ForeignKey(User, on_delete=models.CASCADE, related_name='sent_messages')
    content = models.TextField()
    attachment = models.FileField(upload_to='messages/attachments/', blank=True, null=True)
    is_read = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['created_at']

    def __str__(self):
        return f"Message from {self.sender} at {self.created_at}"


class MessageReadStatus(models.Model):
    message = models.ForeignKey(Message, on_delete=models.CASCADE, related_name='read_statuses')
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    read_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ('message', 'user')


# ─────────────────────────────────────────────
#  NOTIFICATION MODEL
# ─────────────────────────────────────────────
class Notification(models.Model):
    NOTIFICATION_TYPES = [
        ('new_technology', 'New Technology'),
        ('new_message', 'New Message'),
        ('reply', 'Reply to Comment'),
        ('department_update', 'Department Update'),
        ('system', 'System Notification'),
    ]
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='notifications')
    notification_type = models.CharField(max_length=30, choices=NOTIFICATION_TYPES)
    title = models.CharField(max_length=200)
    body = models.TextField()
    is_read = models.BooleanField(default=False)
    related_id = models.PositiveIntegerField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"Notification for {self.user}: {self.title}"


# ─────────────────────────────────────────────
#  CONTACT / INQUIRY MODEL
# ─────────────────────────────────────────────
class Inquiry(models.Model):
    STATUS_CHOICES = [
        ('pending', 'Pending'),
        ('in_progress', 'In Progress'),
        ('resolved', 'Resolved'),
        ('closed', 'Closed'),
    ]
    farmer = models.ForeignKey(User, on_delete=models.CASCADE, related_name='inquiries')
    department = models.ForeignKey(Department, on_delete=models.CASCADE, related_name='inquiries')
    subject = models.CharField(max_length=200)
    message = models.TextField()
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    assigned_to = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name='assigned_inquiries')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"Inquiry #{self.pk}: {self.subject}"
