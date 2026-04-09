from django.urls import path
from . import views

urlpatterns = [
    # Авторизация
    path('login/',    views.login_view,    name='login'),
    path('logout/',   views.logout_view,   name='logout'),
    path('register/', views.register_view, name='register'),
    path('profile/',  views.profile_view,  name='profile'),

    # Главная
    path('',           views.dashboard_view,    name='dashboard'),
    path('statistics/', views.statistics_view,  name='statistics'),

    # Заявки
    path('requests/',                    views.request_list_view,       name='request_list'),
    path('requests/<int:pk>/',            views.request_detail_view,     name='request_detail'),
    path('requests/create/',             views.request_create_view,     name='request_create'),
    path('requests/<int:pk>/edit/',       views.request_edit_view,       name='request_edit'),
    path('requests/<int:pk>/status/',     views.change_status_view,      name='change_status'),
    path('requests/<int:pk>/assign/',     views.assign_master_view,      name='assign_master'),
    path('requests/<int:pk>/delete/',     views.request_delete_view,     name='request_delete'),
    path('requests/<int:pk>/hard-delete/', views.request_hard_delete_view, name='request_hard_delete'),
    path('requests/<int:pk>/restore/',    views.request_restore_view,    name='request_restore'),
    path('requests/deleted/',            views.deleted_list_view,        name='deleted_list'),

    # Пользователи
    path('users/',                      views.user_list_view,        name='user_list'),
    path('users/create/',               views.user_create_view,      name='user_create'),
    path('users/<int:pk>/edit/',         views.user_edit_view,        name='user_edit'),
    path('users/<int:pk>/delete/',       views.user_delete_view,      name='user_delete'),
    path('users/<int:pk>/hard-delete/',  views.user_hard_delete_view, name='user_hard_delete'),
    path('users/<int:pk>/restore/',      views.user_restore_view,     name='user_restore'),
    path('users/deleted/',              views.deleted_users_view,    name='deleted_users'),

    # Справочник типов устройств
    path('device-types/',              views.device_type_list_view,   name='device_type_list'),
    path('device-types/create/',       views.device_type_create_view, name='device_type_create'),
    path('device-types/<int:pk>/edit/', views.device_type_edit_view,  name='device_type_edit'),
    path('device-types/<int:pk>/delete/', views.device_type_delete_view, name='device_type_delete'),
]
