from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from .models import (
    User, Department, DepartmentMember, Category, Technology,
    TechnologyMedia, TechnologyComment, Conversation, Message,
    Notification, Inquiry
)


@admin.register(User)
class UserAdmin(BaseUserAdmin):
    list_display = ['username', 'email', 'first_name', 'last_name', 'role', 'is_verified', 'date_joined']
    list_filter = ['role', 'is_verified', 'is_active']
    search_fields = ['username', 'email', 'first_name', 'last_name', 'phone']
    fieldsets = BaseUserAdmin.fieldsets + (
        ('SARI Info', {'fields': ('role', 'phone', 'region', 'district', 'profile_picture', 'bio', 'is_verified')}),
    )
    add_fieldsets = BaseUserAdmin.add_fieldsets + (
        ('SARI Info', {'fields': ('role', 'phone', 'region', 'district')}),
    )


class DepartmentMemberInline(admin.TabularInline):
    model = DepartmentMember
    extra = 1


@admin.register(Department)
class DepartmentAdmin(admin.ModelAdmin):
    list_display = ['name', 'email', 'phone', 'is_active', 'created_at']
    list_filter = ['is_active']
    inlines = [DepartmentMemberInline]


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ['name', 'created_at']
    search_fields = ['name']


class TechnologyMediaInline(admin.TabularInline):
    model = TechnologyMedia
    extra = 1


@admin.register(Technology)
class TechnologyAdmin(admin.ModelAdmin):
    list_display = ['title', 'content_type', 'department', 'uploaded_by', 'is_published', 'is_featured', 'views_count', 'created_at']
    list_filter = ['content_type', 'is_published', 'is_featured', 'department']
    search_fields = ['title', 'description']
    inlines = [TechnologyMediaInline]
    list_editable = ['is_published', 'is_featured']


@admin.register(Conversation)
class ConversationAdmin(admin.ModelAdmin):
    list_display = ['id', 'conversation_type', 'subject', 'department', 'created_at']
    list_filter = ['conversation_type']


@admin.register(Message)
class MessageAdmin(admin.ModelAdmin):
    list_display = ['id', 'conversation', 'sender', 'is_read', 'created_at']
    list_filter = ['is_read']


@admin.register(Notification)
class NotificationAdmin(admin.ModelAdmin):
    list_display = ['user', 'notification_type', 'title', 'is_read', 'created_at']
    list_filter = ['notification_type', 'is_read']


@admin.register(Inquiry)
class InquiryAdmin(admin.ModelAdmin):
    list_display = ['id', 'farmer', 'department', 'subject', 'status', 'assigned_to', 'created_at']
    list_filter = ['status', 'department']
    search_fields = ['subject', 'message']
    list_editable = ['status']
