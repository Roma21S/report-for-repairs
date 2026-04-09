import io
import base64
from datetime import timedelta
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth import login, logout
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.utils import timezone
from django.db.models import Q, Count
from .models import User, DeviceType, RepairRequest, Comment, StatusHistory
from .forms import (LoginForm, RegisterForm, ProfileForm, UserForm, RequestForm, ManagerRequestForm, CommentForm, StatusForm, AssignForm, DeviceTypeForm)

def manager_required(func):
    """Разрешает доступ только менеджерам и администраторам"""
    def wrapper(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return redirect('login')
        if not request.user.is_manager():
            messages.error(request, 'Доступ запрещён. Требуются права менеджера.')
            return redirect('dashboard')
        return func(request, *args, **kwargs)
    wrapper.__name__ = func.__name__
    return wrapper


def admin_required(func):
    """Разрешает доступ только администраторам"""
    def wrapper(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return redirect('login')
        if not request.user.is_admin():
            messages.error(request, 'Доступ запрещён. Требуются права администратора')
            return redirect('dashboard')
        return func(request, *args, **kwargs)
    wrapper.__name__ = func.__name__
    return wrapper

def login_view(request):
    """Страница входа в систему."""
    if request.user.is_authenticated:
        return redirect('dashboard')
    form = LoginForm(request, data=request.POST or None)
    if request.method == 'POST' and form.is_valid():
        login(request, form.get_user())
        messages.success(request, f'Добро пожаловать, {form.get_user()}!')
        return redirect('dashboard')
    return render(request, 'inventory/login.html', {'form': form})


def logout_view(request):
    if request.method == 'POST':
        logout(request)
        messages.info(request, 'Вы вышли из системы.')
    return redirect('login')

def register_view(request):
    """Регистрация нового клиента."""
    if request.user.is_authenticated:
        return redirect('dashboard')
    form = RegisterForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        user = form.save()
        login(request, user)
        messages.success(request, 'Регистрация прошла успешно!')
        return redirect('dashboard')
    return render(request, 'inventory/register.html', {'form': form})

@login_required
def dashboard_view(request):
    """Главная страница статистика и список заявок"""
    user = request.user
    if user.is_manager():
        qs = RepairRequest.objects.filter(delete_date__isnull=True)
    elif user.is_master():
        qs = RepairRequest.objects.filter(delete_date__isnull=True, master=user)
    else:
        qs = RepairRequest.objects.filter(delete_date__isnull=True, client=user)

    stats = {
        'total':   qs.count(),
        'new':     qs.filter(status=RepairRequest.STATUS_NEW).count(),
        'in_work': qs.filter(status=RepairRequest.STATUS_IN_WORK).count(),
        'ready':   qs.filter(status=RepairRequest.STATUS_READY).count(),
        'urgent':  qs.filter(priority=RepairRequest.PRIORITY_HIGH, status__in=[RepairRequest.STATUS_NEW, RepairRequest.STATUS_ACCEPTED, RepairRequest.STATUS_IN_WORK, RepairRequest.STATUS_WAITING]).count(),
    }
    recent  = qs.select_related('device_type', 'client', 'master').order_by('-created_at')[:8]
    urgent  = qs.filter(priority=RepairRequest.PRIORITY_HIGH,
                        status__in=[RepairRequest.STATUS_NEW, RepairRequest.STATUS_ACCEPTED,
                                    RepairRequest.STATUS_IN_WORK, RepairRequest.STATUS_WAITING]
                       ).select_related('device_type', 'client')[:5]

    context = {'stats': stats, 'recent': recent, 'urgent': urgent}
    if user.is_manager():
        context['masters_count'] = User.objects.filter(role=User.ROLE_MASTER, delete_date__isnull=True).count()
        context['clients_count'] = User.objects.filter(role=User.ROLE_CLIENT, delete_date__isnull=True).count()
    return render(request, 'inventory/dashboard.html', context)


def request_list_view(request):
    """Список заявок зависит от роли"""
    user = request.user
    if not user.is_authenticated:
        qs = RepairRequest.objects.filter(delete_date__isnull=True, status=RepairRequest.STATUS_CLOSED).select_related('device_type', 'client')
    elif user.is_manager():
        qs = RepairRequest.objects.filter(delete_date__isnull=True).select_related('device_type', 'client', 'master')
    elif user.is_master():
        qs = RepairRequest.objects.filter(delete_date__isnull=True, master=user).select_related('device_type', 'client')
    else:
        qs = RepairRequest.objects.filter(delete_date__isnull=True, client=user).select_related('device_type')

    search = request.GET.get('search', '').strip()
    if search:
        qs = qs.filter(Q(device_model__icontains=search) |
                       Q(description__icontains=search) |
                       Q(client__last_name__icontains=search) |
                       Q(device_type__name__icontains=search))

    status_f   = request.GET.get('status', '')
    priority_f = request.GET.get('priority', '')
    sort       = request.GET.get('sort', '-created_at')
    if status_f:   qs = qs.filter(status=status_f)
    if priority_f: qs = qs.filter(priority=priority_f)
    qs = qs.order_by(sort)

    return render(request, 'inventory/request_list.html', {
        'requests': qs, 'search': search,
        'status_f': status_f, 'priority_f': priority_f, 'sort': sort,
        'statuses': RepairRequest.STATUS_CHOICES,
        'priorities': RepairRequest.PRIORITY_CHOICES,
    })


@login_required
def request_detail_view(request, pk):
    """Детальный просмотр заявки"""
    user = request.user
    req  = get_object_or_404(RepairRequest, pk=pk, delete_date__isnull=True)

    if user.is_client() and req.client != user:
        messages.error(request, 'У вас нет доступа к этой заявке.')
        return redirect('request_list')
    if user.is_master() and req.master != user:
        messages.error(request, 'Эта заявка не назначена вам.')
        return redirect('request_list')

    comment_form = CommentForm()
    if request.method == 'POST' and 'add_comment' in request.POST:
        comment_form = CommentForm(request.POST)
        if comment_form.is_valid():
            c = comment_form.save(commit=False)
            c.request = req
            c.author  = user
            c.save()
            messages.success(request, 'Комментарий добавлен.')
            return redirect('request_detail', pk=pk)

    return render(request, 'inventory/request_detail.html', {
        'req': req,
        'comments': req.comments.select_related('author').all(),
        'history':  req.history.select_related('changed_by').all(),
        'comment_form': comment_form,
        'status_form':  StatusForm(instance=req) if (user.is_manager() or user.is_master()) else None,
        'assign_form':  AssignForm(instance=req) if user.is_manager() else None,
    })


@login_required
def request_create_view(request):
    """Создание заявки клиент или менеджер"""
    user = request.user
    if user.is_master() or user.role == User.ROLE_GUEST:
        messages.error(request, 'У вас нет прав на создание заявок.')
        return redirect('request_list')

    FormClass = ManagerRequestForm if user.is_manager() else RequestForm
    form = FormClass(request.POST or None, request.FILES or None)
    if request.method == 'POST' and form.is_valid():
        req = form.save(commit=False)
        req.client = user
        req.save()
        StatusHistory.objects.create(
            request=req, changed_by=user,
            old_status='', new_status=req.status, comment='Заявка создана'
        )
        messages.success(request, f'Заявка №{req.pk} создана.')
        return redirect('request_detail', pk=req.pk)
    return render(request, 'inventory/request_form.html',
                  {'form': form, 'title': 'Создать заявку'})


@login_required
def request_edit_view(request, pk):
    """Редактирование заявки"""
    user = request.user
    req  = get_object_or_404(RepairRequest, pk=pk, delete_date__isnull=True)

    if user.is_client():
        if req.client != user:
            messages.error(request, 'Нет доступа.')
            return redirect('request_list')
        if req.status != RepairRequest.STATUS_NEW:
            messages.error(request, 'Редактировать можно только новые заявки.')
            return redirect('request_detail', pk=pk)
    if user.is_master():
        messages.error(request, 'Мастер не может редактировать заявки.')
        return redirect('request_detail', pk=pk)

    FormClass = ManagerRequestForm if user.is_manager() else RequestForm
    form = FormClass(request.POST or None, request.FILES or None, instance=req)
    if request.method == 'POST' and form.is_valid():
        old_status = req.status
        updated = form.save()
        if old_status != updated.status:
            StatusHistory.objects.create(
                request=updated, changed_by=user,
                old_status=old_status, new_status=updated.status
            )
        messages.success(request, 'Заявка обновлена.')
        return redirect('request_detail', pk=pk)
    return render(request, 'inventory/request_form.html',
                  {'form': form, 'title': f'Редактировать заявку №{pk}', 'req': req})


@login_required
def change_status_view(request, pk):
    """Изменение статуса заявки"""
    user = request.user
    req  = get_object_or_404(RepairRequest, pk=pk, delete_date__isnull=True)
    if user.is_client() or user.role == User.ROLE_GUEST:
        messages.error(request, 'Нет прав менять статус.')
        return redirect('request_detail', pk=pk)
    if user.is_master() and req.master != user:
        messages.error(request, 'Эта заявка не назначена вам.')
        return redirect('request_list')
    if request.method == 'POST':
        old = req.status
        form = StatusForm(request.POST, instance=req)
        if form.is_valid():
            updated = form.save()
            StatusHistory.objects.create(
                request=updated, changed_by=user,
                old_status=old, new_status=updated.status
            )
            messages.success(request, 'Статус обновлён.')
    return redirect('request_detail', pk=pk)


@login_required
@manager_required
def assign_master_view(request, pk):
    """Назначение мастера"""
    req = get_object_or_404(RepairRequest, pk=pk, delete_date__isnull=True)
    if request.method == 'POST':
        old_status = req.status
        form = AssignForm(request.POST, instance=req)
        if form.is_valid():
            updated = form.save(commit=False)
            if updated.master and req.status == RepairRequest.STATUS_NEW:
                updated.status = RepairRequest.STATUS_ACCEPTED
            updated.save()
            if old_status != updated.status:
                StatusHistory.objects.create(
                    request=updated, changed_by=request.user,
                    old_status=old_status, new_status=updated.status,
                    comment=f'Назначен мастер: {updated.master}'
                )
            messages.success(request, 'Мастер назначен')
    return redirect('request_detail', pk=pk)


@login_required
@manager_required
def request_delete_view(request, pk):
    """Мягкое удаление заявки"""
    req = get_object_or_404(RepairRequest, pk=pk, delete_date__isnull=True)
    if request.method == 'POST':
        req.delete_date = timezone.now()
        req.save()
        messages.success(request, f'Заявка №{pk} перемещена в архив.')
        return redirect('request_list')
    return redirect('request_detail', pk=pk)


@login_required
@admin_required
def request_hard_delete_view(request, pk):
    """Полное удаление заявки"""
    req = get_object_or_404(RepairRequest, pk=pk)
    if request.method == 'POST':
        req.delete()
        messages.success(request, f'Заявка №{pk} удалена навсегда.')
    return redirect('deleted_list')


@login_required
@admin_required
def deleted_list_view(request):
    """Архив удалённых заявок"""
    qs = RepairRequest.objects.filter(delete_date__isnull=False
                                     ).select_related('device_type', 'client')
    search = request.GET.get('search', '').strip()
    if search:
        qs = qs.filter(Q(device_model__icontains=search) |
                       Q(client__last_name__icontains=search))
    return render(request, 'inventory/deleted_list.html', {'requests': qs, 'search': search})


@login_required
@admin_required
def request_restore_view(request, pk):
    """Восстановление заявки из архива"""
    req = get_object_or_404(RepairRequest, pk=pk)
    if request.method == 'POST':
        req.delete_date = None
        req.save()
        messages.success(request, f'Заявка №{pk} восстановлена.')
    return redirect('deleted_list')

@login_required
def profile_view(request):
    """Профиль текущего пользователя"""
    form = ProfileForm(request.POST or None, request.FILES or None, instance=request.user)
    if request.method == 'POST' and form.is_valid():
        form.save()
        messages.success(request, 'Профиль обновлён.')
        return redirect('profile')
    return render(request, 'inventory/profile.html', {'form': form})

@login_required
@admin_required
def user_list_view(request):
    """Список пользователей"""
    qs = User.objects.filter(delete_date__isnull=True)
    search = request.GET.get('search', '').strip()
    role_f = request.GET.get('role', '')
    if search:
        qs = qs.filter(Q(username__icontains=search) | Q(first_name__icontains=search) |
                       Q(last_name__icontains=search) | Q(email__icontains=search))
    if role_f:
        qs = qs.filter(role=role_f)
    sort = request.GET.get('sort', 'last_name')
    qs = qs.order_by(sort)
    return render(request, 'inventory/user_list.html', {
        'users': qs, 'search': search, 'role_f': role_f,
        'sort': sort, 'roles': User.ROLE_CHOICES,
    })

@login_required
@admin_required
def user_create_view(request):
    """Создание пользователя"""
    form = UserForm(request.POST or None, request.FILES or None)
    if request.method == 'POST' and form.is_valid():
        form.save()
        messages.success(request, 'Пользователь создан.')
        return redirect('user_list')
    return render(request, 'inventory/user_form.html', {'form': form, 'title': 'Добавить пользователя'})


@login_required
@admin_required
def user_edit_view(request, pk):
    """Редактирование пользователя"""
    user_obj = get_object_or_404(User, pk=pk, delete_date__isnull=True)
    form = UserForm(request.POST or None, request.FILES or None, instance=user_obj)
    if request.method == 'POST' and form.is_valid():
        form.save()
        messages.success(request, f'Пользователь {user_obj} обновлён.')
        return redirect('user_list')
    return render(request, 'inventory/user_form.html',
                  {'form': form, 'title': f'Редактировать: {user_obj}', 'edit_user': user_obj})


@login_required
@admin_required
def user_delete_view(request, pk):
    """Мягкое удаление пользователя"""
    user_obj = get_object_or_404(User, pk=pk, delete_date__isnull=True)
    if request.method == 'POST':
        if user_obj == request.user:
            messages.error(request, 'Нельзя удалить свой аккаунт.')
        else:
            user_obj.delete_date = timezone.now()
            user_obj.is_active = False
            user_obj.save()
            messages.success(request, f'Пользователь {user_obj} перемещён в архив.')
    return redirect('user_list')


@login_required
@admin_required
def deleted_users_view(request):
    """Архив удалённых пользователей"""
    qs = User.objects.filter(delete_date__isnull=False)
    return render(request, 'inventory/deleted_users.html', {'users': qs})


@login_required
@admin_required
def user_restore_view(request, pk):
    """Восстановление пользователя"""
    user_obj = get_object_or_404(User, pk=pk)
    if request.method == 'POST':
        user_obj.delete_date = None
        user_obj.is_active = True
        user_obj.save()
        messages.success(request, f'Пользователь {user_obj} восстановлен.')
    return redirect('deleted_users')


@login_required
@admin_required
def user_hard_delete_view(request, pk):
    """Полное удаление пользователя"""
    user_obj = get_object_or_404(User, pk=pk)
    if request.method == 'POST':
        name = str(user_obj)
        user_obj.delete()
        messages.success(request, f'Пользователь {name} удалён навсегда.')
    return redirect('deleted_users')

@login_required
@admin_required
def device_type_list_view(request):
    """Список типов устройств"""
    types = DeviceType.objects.filter(delete_date__isnull=True)
    return render(request, 'inventory/device_type_list.html', {'types': types})


@login_required
@admin_required
def device_type_create_view(request):
    """Добавить тип устройства"""
    form = DeviceTypeForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        form.save()
        messages.success(request, 'Тип устройства добавлен.')
        return redirect('device_type_list')
    return render(request, 'inventory/device_type_form.html',
                  {'form': form, 'title': 'Добавить тип устройства'})


@login_required
@admin_required
def device_type_edit_view(request, pk):
    """Редактировать тип устройства"""
    dtype = get_object_or_404(DeviceType, pk=pk, delete_date__isnull=True)
    form  = DeviceTypeForm(request.POST or None, instance=dtype)
    if request.method == 'POST' and form.is_valid():
        form.save()
        messages.success(request, 'Тип обновлён.')
        return redirect('device_type_list')
    return render(request, 'inventory/device_type_form.html',
                  {'form': form, 'title': 'Редактировать тип', 'dtype': dtype})


@login_required
@admin_required
def device_type_delete_view(request, pk):
    """Мягкое удаление типа устройства"""
    dtype = get_object_or_404(DeviceType, pk=pk, delete_date__isnull=True)
    if request.method == 'POST':
        dtype.delete_date = timezone.now()
        dtype.save()
        messages.success(request, f'Тип «{dtype.name}» удалён.')
    return redirect('device_type_list')


@login_required
@manager_required
def statistics_view(request):
    """Страница статистики """
    chart_b64 = None
    matplotlib_ok = False

    try:
        import matplotlib
        matplotlib.use('Agg')
        import matplotlib.pyplot as plt
        matplotlib_ok = True
    except ImportError:
        pass

    if matplotlib_ok:
        data = (RepairRequest.objects
                .filter(delete_date__isnull=True)
                .values('status')
                .annotate(cnt=Count('id')))

        labels = [dict(RepairRequest.STATUS_CHOICES).get(d['status'], d['status'])
                  for d in data]
        counts = [d['cnt'] for d in data]

        if labels:
            colors = ['#0d6efd', '#0dcaf0', '#ffc107', '#6c757d', '#198754', '#212529']
            fig, ax = plt.subplots(figsize=(9, 4))
            bars = ax.bar(labels, counts,
                          color=colors[:len(labels)], edgecolor='white', width=0.55)
            ax.set_title('Количество заявок по статусам', fontsize=13, pad=10)
            ax.set_xlabel('Статус заявки')
            ax.set_ylabel('Количество')
            ax.yaxis.get_major_locator().set_params(integer=True)
            for bar, cnt in zip(bars, counts):
                ax.text(bar.get_x() + bar.get_width() / 2,
                        bar.get_height() + 0.1, str(cnt),
                        ha='center', va='bottom', fontsize=11)
            plt.xticks(rotation=20, ha='right')
            plt.tight_layout()
            buf = io.BytesIO()
            plt.savefig(buf, format='png', dpi=100, bbox_inches='tight')
            buf.seek(0)
            chart_b64 = base64.b64encode(buf.read()).decode()
            plt.close()

    total  = RepairRequest.objects.filter(delete_date__isnull=True).count()
    closed = RepairRequest.objects.filter(delete_date__isnull=True,
                                          status=RepairRequest.STATUS_CLOSED).count()
    return render(request, 'inventory/statistics.html', {
        'chart':          chart_b64,
        'matplotlib_ok':  matplotlib_ok,
        'total':          total,
        'closed':         closed,
        'users_total':    User.objects.filter(delete_date__isnull=True).count(),
        'masters_count':  User.objects.filter(role=User.ROLE_MASTER, delete_date__isnull=True).count(),
    })
