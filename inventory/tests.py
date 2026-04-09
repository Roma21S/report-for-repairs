from django.test import TestCase, Client
from django.urls import reverse
from django.utils import timezone
from inventory.models import User, DeviceType, RepairRequest, StatusHistory


class RepairAppTests(TestCase):

    def setUp(self):
        self.client = Client()

        # Администратор
        self.admin = User.objects.create_user(
            username='test_admin', password='Admin123!',
            first_name='Админ', last_name='Тестов', role=User.ROLE_ADMIN
        )
        self.admin.is_superuser = True
        self.admin.save()

        # Менеджер
        self.manager = User.objects.create_user(
            username='test_manager', password='Manager123!',
            first_name='Менеджер', last_name='Тестов', role=User.ROLE_MANAGER
        )

        # Мастер
        self.master = User.objects.create_user(
            username='test_master', password='Master123!',
            first_name='Мастер', last_name='Тестов', role=User.ROLE_MASTER
        )

        # Клиент
        self.client_user = User.objects.create_user(
            username='test_client', password='Client123!',
            first_name='Клиент', last_name='Тестов', role=User.ROLE_CLIENT
        )

        # Тип устройства
        self.device_type = DeviceType.objects.create(
            name='Ноутбук', icon='bi-laptop'
        )

        # Тестовая заявка
        self.repair_request = RepairRequest.objects.create(
            client=self.client_user,
            device_type=self.device_type,
            device_model='Lenovo ThinkPad',
            description='Не включается',
            status=RepairRequest.STATUS_NEW,
            priority=RepairRequest.PRIORITY_MEDIUM
        )

    def test_01_login_success(self):
        """TC-01: Успешный вход перенаправляет на дашборд"""
        response = self.client.post(reverse('login'), {
            'username': 'test_admin',
            'password': 'Admin123!'
        })
        self.assertRedirects(response, reverse('dashboard'))

    def test_02_client_creates_request(self):
        """TC-02: Клиент создаёт заявку  запись появляется в БД"""
        self.client.login(username='test_client', password='Client123!')
        response = self.client.post(reverse('request_create'), {
            'device_type':  self.device_type.id,
            'device_model': 'Asus VivoBook 15',
            'description':  'Клавиатура не работает',
            'priority':     RepairRequest.PRIORITY_MEDIUM,
        })
        # Заявка создана перенаправление на страницу
        self.assertEqual(RepairRequest.objects.filter(
            client=self.client_user).count(), 2
        )

    def test_03_client_cannot_access_statistics(self):
        """TC-03: Клиент не имеет доступа к статистике  перенаправляет на дашборд."""
        self.client.login(username='test_client', password='Client123!')
        response = self.client.get(reverse('statistics'))
        self.assertRedirects(response, reverse('dashboard'))

    def test_04_soft_delete_and_restore(self):
        """TC-04: Менеджер мягко удаляет заявку; администратор восстанавливает"""
        # Мягкое удаление
        self.client.login(username='test_manager', password='Manager123!')
        self.client.post(reverse('request_delete', args=[self.repair_request.pk]))
        self.repair_request.refresh_from_db()
        self.assertIsNotNone(self.repair_request.delete_date)

        # Восстановление
        self.client.login(username='test_admin', password='Admin123!')
        self.client.post(reverse('request_restore', args=[self.repair_request.pk]))
        self.repair_request.refresh_from_db()
        self.assertIsNone(self.repair_request.delete_date)

    def test_05_urgent_and_role_methods(self):
        """TC-05: Метод is_urgent() и проверки ролей работают корректно."""
        # Заявка с высоким приоритетом — срочная
        self.repair_request.priority = RepairRequest.PRIORITY_HIGH
        self.repair_request.status   = RepairRequest.STATUS_IN_WORK
        self.repair_request.save()
        self.assertTrue(self.repair_request.is_urgent())

        # Закрытая заявка — не срочная даже с высоким приоритетом
        self.repair_request.status = RepairRequest.STATUS_CLOSED
        self.repair_request.save()
        self.assertFalse(self.repair_request.is_urgent())

        # Проверка ролей
        self.assertTrue(self.admin.is_admin())
        self.assertTrue(self.admin.is_manager())   # админ >= менеджер
        self.assertTrue(self.manager.is_manager())
        self.assertTrue(self.master.is_master())
        self.assertTrue(self.client_user.is_client())
