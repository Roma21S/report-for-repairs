from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from .models import User, DeviceType, RepairRequest, Comment, StatusHistory


@admin.register(User)
class CustomUserAdmin(UserAdmin):
    list_display  = ['username', 'get_full_name', 'role', 'phone', 'is_active']
    list_filter   = ['role', 'is_active']
    fieldsets     = UserAdmin.fieldsets + (
        ('Дополнительно', {'fields': ('role', 'phone', 'avatar', 'delete_date')}),
    )


@admin.register(DeviceType)
class DeviceTypeAdmin(admin.ModelAdmin):
    list_display = ['name', 'icon', 'delete_date']


@admin.register(RepairRequest)
class RepairRequestAdmin(admin.ModelAdmin):
    list_display  = ['id', 'client', 'device_type', 'device_model', 'status', 'priority', 'master', 'created_at']
    list_filter   = ['status', 'priority', 'device_type']
    search_fields = ['device_model', 'client__username']


@admin.register(Comment)
class CommentAdmin(admin.ModelAdmin):
    list_display = ['request', 'author', 'created_at']


@admin.register(StatusHistory)
class StatusHistoryAdmin(admin.ModelAdmin):
    list_display = ['request', 'old_status', 'new_status', 'changed_by', 'changed_at']
