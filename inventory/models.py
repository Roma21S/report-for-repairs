import os
from django.db import models
from django.contrib.auth.models import AbstractUser
from django.conf import settings
from django.utils import timezone
from PIL import Image


class User(AbstractUser):

    ROLE_GUEST   = 'guest'
    ROLE_CLIENT  = 'client'
    ROLE_MASTER  = 'master'
    ROLE_MANAGER = 'manager'
    ROLE_ADMIN   = 'admin'

    ROLE_CHOICES = [
        (ROLE_GUEST,   'Гость'),
        (ROLE_CLIENT,  'Клиент'),
        (ROLE_MASTER,  'Мастер'),
        (ROLE_MANAGER, 'Менеджер'),
        (ROLE_ADMIN,   'Администратор'),
    ]

    role = models.CharField(max_length=20, choices=ROLE_CHOICES, default=ROLE_CLIENT, verbose_name='Роль')
    phone = models.CharField(max_length=20, blank=True, verbose_name='Телефон')
    avatar = models.ImageField(upload_to='avatars/', blank=True, null=True, verbose_name='Аватар')
    delete_date = models.DateTimeField(null=True, blank=True, verbose_name='Дата удаления')

    class Meta:
        verbose_name = 'Пользователь'
        verbose_name_plural = 'Пользователи'

    def __str__(self):
        return self.get_full_name() or self.username

    def is_admin(self):
        return self.role == self.ROLE_ADMIN or self.is_superuser

    def is_manager(self):
        return self.role in [self.ROLE_MANAGER, self.ROLE_ADMIN] or self.is_superuser

    def is_master(self):
        return self.role == self.ROLE_MASTER

    def is_client(self):
        return self.role == self.ROLE_CLIENT

    def get_role_display_name(self):
        return dict(self.ROLE_CHOICES).get(self.role, '—')

    def save(self, *args, **kwargs):
        # Удаляем старый аватар
        try:
            old = User.objects.get(pk=self.pk)
            if old.avatar and old.avatar != self.avatar:
                if os.path.isfile(old.avatar.path):
                    os.remove(old.avatar.path)
        except User.DoesNotExist:
            pass
        super().save(*args, **kwargs)
        # размер до 300x200
        if self.avatar:
            try:
                img = Image.open(self.avatar.path)
                img.thumbnail((settings.IMAGE_MAX_WIDTH, settings.IMAGE_MAX_HEIGHT))
                img.save(self.avatar.path)
            except Exception:
                pass


class DeviceType(models.Model):
    """Тип устройства (ноутбук, принтер, системный блок и т.д.)."""

    name = models.CharField(max_length=100, unique=True, verbose_name='Название')
    icon = models.CharField(max_length=50, default='bi-pc-display', verbose_name='Иконка')
    delete_date = models.DateTimeField(null=True, blank=True, verbose_name='Дата удаления')

    class Meta:
        verbose_name = 'Тип устройства'
        verbose_name_plural = 'Типы устройств'
        ordering = ['name']

    def __str__(self):
        return self.name


class RepairRequest(models.Model):
    """Заявка на ремонт техники."""

    STATUS_NEW = 'new'
    STATUS_ACCEPTED = 'accepted'
    STATUS_IN_WORK = 'in_work'
    STATUS_WAITING = 'waiting'
    STATUS_READY = 'ready'
    STATUS_CLOSED = 'closed'

    STATUS_CHOICES = [
        (STATUS_NEW,      'Новая'),
        (STATUS_ACCEPTED, 'Принята'),
        (STATUS_IN_WORK,  'В работе'),
        (STATUS_WAITING,  'Ожидает запчастей'),
        (STATUS_READY,    'Готова'),
        (STATUS_CLOSED,   'Закрыта'),
    ]

    STATUS_COLORS = {
        STATUS_NEW: 'primary', STATUS_ACCEPTED: 'info',
        STATUS_IN_WORK: 'warning', STATUS_WAITING: 'secondary',
        STATUS_READY: 'success', STATUS_CLOSED: 'dark',
    }

    PRIORITY_LOW    = 'low'
    PRIORITY_MEDIUM = 'medium'
    PRIORITY_HIGH   = 'high'

    PRIORITY_CHOICES = [
        (PRIORITY_LOW,    'Низкий'),
        (PRIORITY_MEDIUM, 'Средний'),
        (PRIORITY_HIGH,   'Высокий'),
    ]

    PRIORITY_COLORS = {PRIORITY_LOW: 'success', PRIORITY_MEDIUM: 'warning', PRIORITY_HIGH: 'danger',
    }

    client = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='client_requests', verbose_name='Клиент')
    master = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='master_requests', verbose_name='Мастер')
    device_type = models.ForeignKey(DeviceType, on_delete=models.PROTECT, verbose_name='Тип устройства')
    device_model = models.CharField(max_length=200, verbose_name='Модель')
    description = models.TextField(verbose_name='Описание неисправности')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default=STATUS_NEW, verbose_name='Статус')
    priority = models.CharField(max_length=10, choices=PRIORITY_CHOICES, default=PRIORITY_MEDIUM, verbose_name='Приоритет')
    photo = models.ImageField(upload_to='repair_photos/', blank=True, null=True, verbose_name='Фото устройства')
    estimated_cost = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True, verbose_name='Стоимость ремонта (руб.)')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='Создана')
    updated_at = models.DateTimeField(auto_now=True,     verbose_name='Обновлена')
    delete_date = models.DateTimeField(null=True, blank=True, verbose_name='Дата удаления')

    class Meta:
        verbose_name = 'Заявка на ремонт'
        verbose_name_plural = 'Заявки на ремонт'
        ordering = ['-created_at']

    def __str__(self):
        return f'Заявка №{self.pk} — {self.device_type} ({self.client})'

    def get_status_color(self):
        return self.STATUS_COLORS.get(self.status, 'secondary')

    def get_priority_color(self):
        return self.PRIORITY_COLORS.get(self.priority, 'secondary')

    def is_urgent(self):
        return self.priority == self.PRIORITY_HIGH and self.status != self.STATUS_CLOSED

    def save(self, *args, **kwargs):
        try:
            old = RepairRequest.objects.get(pk=self.pk)
            if old.photo and old.photo != self.photo:
                if os.path.isfile(old.photo.path):
                    os.remove(old.photo.path)
        except RepairRequest.DoesNotExist:
            pass
        super().save(*args, **kwargs)
        if self.photo:
            try:
                img = Image.open(self.photo.path)
                img.thumbnail((settings.IMAGE_MAX_WIDTH, settings.IMAGE_MAX_HEIGHT))
                img.save(self.photo.path)
            except Exception:
                pass


class Comment(models.Model):
    """Комментарий к заявке"""

    request = models.ForeignKey(RepairRequest, on_delete=models.CASCADE, related_name='comments', verbose_name='Заявка')
    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, verbose_name='Автор')
    text = models.TextField(verbose_name='Текст')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='Дата')

    class Meta:
        verbose_name = 'Комментарий'
        verbose_name_plural = 'Комментарии'
        ordering = ['created_at']

    def __str__(self):
        return f'Комментарий от {self.author} к заявке №{self.request_id}'


class StatusHistory(models.Model):
    """История изменений статуса заявки"""

    request = models.ForeignKey(RepairRequest, on_delete=models.CASCADE, related_name='history', verbose_name='Заявка')
    changed_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, verbose_name='Кто изменил')
    old_status = models.CharField(max_length=20, blank=True, verbose_name='Старый статус')
    new_status = models.CharField(max_length=20, verbose_name='Новый статус')
    changed_at = models.DateTimeField(auto_now_add=True, verbose_name='Дата')
    comment = models.CharField(max_length=500, blank=True, verbose_name='Комментарий')

    class Meta:
        verbose_name = 'История статуса'
        verbose_name_plural = 'История статусов'
        ordering = ['-changed_at']
