# ИнфоЦентр —  приложение для управления заявками на ремонт техники

## Запуск

```bash
python manage.py makemigrations
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```

## Тесты

```bash
python manage.py test
```

## Структура
```
info_centr/
├── repair_project/     # settings.py, urls.py,
├── inventory/          # models, views, forms, urls, admin, tests
│   └── templates/inventory/
├── static/css/
├── media/
```
