@'
# Patitas del Valle – Tienda y agenda para mascotas (Cali)

Proyecto integrador del curso de Django (SENA – ADSO) con catálogo de productos, carrito en sesión, pedidos con descuento de inventario, agenda de servicios (peluquería, veterinaria, paseos) y panel de operación.

## Instalación
1. py -3.13 -m venv vpatitas
2. vpatitas\Scripts\activate        (Linux/macOS: source venv/bin/activate)
3. pip install -r requirements.txt
4. python manage.py migrate
5. python manage.py createsuperuser
6. python manage.py runserver

## Datos de ejemplo
Ingrese como administrador y pulse «Cargar datos de ejemplo» en el menú.

## Pruebas
python manage.py test

## Autor
Yarid Alejandro – Ficha 3232516
'@ | Out-File -FilePath README.md -Encoding utf8
