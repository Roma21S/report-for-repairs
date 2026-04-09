from django import forms
from django.contrib.auth.forms import AuthenticationForm, UserCreationForm
from .models import User, DeviceType, RepairRequest, Comment


class LoginForm(AuthenticationForm):
    username = forms.CharField(label='Логин', widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Введите логин', 'autofocus': True}))
    password = forms.CharField(label='Пароль', widget=forms.PasswordInput(attrs={'class': 'form-control', 'placeholder': 'Введите пароль'}))


class RegisterForm(UserCreationForm):
    first_name = forms.CharField(label='Имя',      widget=forms.TextInput(attrs={'class': 'form-control'}))
    last_name  = forms.CharField(label='Фамилия',  widget=forms.TextInput(attrs={'class': 'form-control'}))
    phone      = forms.CharField(label='Телефон', required=False, widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': '+7 (xxx) xxx-xx-xx'}))
    password1  = forms.CharField(label='Пароль', widget=forms.PasswordInput(attrs={'class': 'form-control'}))
    password2  = forms.CharField(label='Подтверждение', widget=forms.PasswordInput(attrs={'class': 'form-control'}))

    class Meta:
        model  = User
        fields = ['username', 'first_name', 'last_name', 'phone', 'password1', 'password2']
        widgets = {'username': forms.TextInput(attrs={'class': 'form-control'})}

    def save(self, commit=True):
        user = super().save(commit=False)
        user.role = User.ROLE_CLIENT
        if commit:
            user.save()
        return user


class ProfileForm(forms.ModelForm):
    class Meta:
        model  = User
        fields = ['first_name', 'last_name', 'email', 'phone', 'avatar']
        widgets = {
            'first_name': forms.TextInput(attrs={'class': 'form-control'}),
            'last_name':  forms.TextInput(attrs={'class': 'form-control'}),
            'email':      forms.EmailInput(attrs={'class': 'form-control'}),
            'phone':      forms.TextInput(attrs={'class': 'form-control'}),
            'avatar':     forms.FileInput(attrs={'class': 'form-control'}),
        }
        labels = {'first_name': 'Имя', 'last_name': 'Фамилия', 'email': 'Email', 'phone': 'Телефон', 'avatar': 'Фото'}


class UserForm(forms.ModelForm):
    class Meta:
        model  = User
        fields = ['username', 'first_name', 'last_name', 'email', 'phone', 'role', 'is_active', 'avatar']
        widgets = {f: forms.TextInput(attrs={'class': 'form-control'}) for f in ['username', 'first_name', 'last_name', 'email', 'phone']}
        widgets['role']      = forms.Select(attrs={'class': 'form-select'})
        widgets['avatar']    = forms.FileInput(attrs={'class': 'form-control'})
        labels = {'username': 'Логин', 'first_name': 'Имя', 'last_name': 'Фамилия',
                  'email': 'Email', 'phone': 'Телефон', 'role': 'Роль', 'is_active': 'Активен', 'avatar': 'Фото'}


class RequestForm(forms.ModelForm):
    class Meta:
        model  = RepairRequest
        fields = ['device_type', 'device_model', 'description', 'priority', 'photo']
        widgets = {
            'device_type':  forms.Select(attrs={'class': 'form-select'}),
            'device_model': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Например: Lenovo ThinkPad E14'}),
            'description':  forms.Textarea(attrs={'class': 'form-control', 'rows': 4}),
            'priority':     forms.Select(attrs={'class': 'form-select'}),
            'photo':        forms.FileInput(attrs={'class': 'form-control', 'accept': 'image/*'}),
        }
        labels = {'device_type': 'Тип устройства', 'device_model': 'Модель', 'description': 'Описание неисправности', 'priority': 'Приоритет', 'photo': 'Фото устройства'}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['device_type'].queryset = DeviceType.objects.filter(delete_date__isnull=True)


class ManagerRequestForm(RequestForm):
    class Meta(RequestForm.Meta):
        fields = ['device_type', 'device_model', 'description', 'priority', 'status', 'master', 'estimated_cost', 'photo']
        widgets = {**RequestForm.Meta.widgets,
                   'status':         forms.Select(attrs={'class': 'form-select'}),
                   'master':         forms.Select(attrs={'class': 'form-select'}),
                   'estimated_cost': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.01', 'min': '0'})}
        labels  = {**RequestForm.Meta.labels,
                   'status': 'Статус', 'master': 'Назначить мастера', 'estimated_cost': 'Стоимость ремонта (руб.)'}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['master'].queryset = User.objects.filter(role=User.ROLE_MASTER, delete_date__isnull=True, is_active=True)
        self.fields['master'].empty_label = '— Не назначен —'


class StatusForm(forms.ModelForm):
    class Meta:
        model   = RepairRequest
        fields  = ['status']
        widgets = {'status': forms.Select(attrs={'class': 'form-select'})}
        labels  = {'status': 'Новый статус'}


class AssignForm(forms.ModelForm):
    class Meta:
        model   = RepairRequest
        fields  = ['master']
        widgets = {'master': forms.Select(attrs={'class': 'form-select'})}
        labels  = {'master': 'Мастер'}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['master'].queryset = User.objects.filter(role=User.ROLE_MASTER, delete_date__isnull=True, is_active=True)
        self.fields['master'].empty_label = '— Не назначен —'


class CommentForm(forms.ModelForm):
    class Meta:
        model   = Comment
        fields  = ['text']
        widgets = {'text': forms.Textarea(attrs={'class': 'form-control', 'rows': 3, 'placeholder': 'Введите комментарий...'})}
        labels  = {'text': ''}


class DeviceTypeForm(forms.ModelForm):
    class Meta:
        model   = DeviceType
        fields  = ['name', 'icon']
        widgets = {
            'name': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Например: Ноутбук'}),
            'icon': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'bi-laptop'}),
        }
        labels = {'name': 'Название', 'icon': 'Иконка Bootstrap Icons'}
