# Documento técnico

## 1. Contexto y restricciones

Plataforma web gratuita dirigida exclusivamente a la compraventa de viviendas entre particulares en España, sin intermediación de agencias inmobiliarias. El sistema debe permitir la publicación de inmuebles categorizados geográficamente por ciudad y barrio, el registro con activación mediante enlace por correo electrónico y la comunicación privada mediante mensajería interna que mantenga ocultos los datos personales (teléfono y correo) de compradores y vendedores. Como restricciones técnicas definidas, el backend se implementará en Python con Flask y base de datos PostgreSQL, la interfaz se renderizará en el servidor con plantillas Jinja2 evitando frameworks de JavaScript independientes, la actualización del chat se basará en sondeo periódico con JavaScript sencillo (sin WebSockets), el correo transaccional se delegará en un servicio externo como SendGrid vía SMTP, y los archivos multimedia se guardarán localmente en un volumen de Docker generando miniaturas al cargarse.

## 2. Tecnologías seleccionadas

### Flask

**Estado:** confirmada.

**Función:** Framework web de backend para la gestión de rutas, vistas, lógica de dominio y renderizado de respuestas.

**Justificación:** Especificado por el usuario como base tecnológica. Proporciona un núcleo ligero y desacoplado para estructurar la aplicación y orquestar el acceso a datos y plantillas.

### PostgreSQL

**Estado:** confirmada.

**Función:** Sistema de gestión de bases de datos relacional para el almacenamiento de usuarios, anuncios geolocalizados y mensajes.

**Justificación:** Requerido explícitamente en las preferencias del usuario para la persistencia del sistema.

### Jinja2

**Estado:** confirmada.

**Función:** Motor de plantillas del lado del servidor para generar la interfaz de usuario.

**Justificación:** Seleccionado por el usuario para renderizar las vistas directamente desde Flask sin depender de frameworks de frontend adicionales.

### JavaScript nativo (Fetch API)

**Estado:** confirmada.

**Función:** Ejecución de sondeos periódicos asíncronos para refrescar los mensajes del chat interno.

**Justificación:** Solicitado por el usuario para evitar la complejidad operativa de WebSockets manteniendo actualizada la conversación mediante consultas HTTP periódicas.

### SendGrid (vía SMTP)

**Estado:** confirmada.

**Función:** Proveedor externo para el envío de correos transaccionales con enlaces de activación de cuenta.

**Justificación:** Definido por el usuario para resolver la entrega de correos electrónicos de registro sin necesidad de administrar un servidor de correo dedicado.

### Docker (Volúmenes)

**Estado:** confirmada.

**Función:** Contenerización y almacenamiento persistente en disco de las fotografías e imágenes de inmuebles.

**Justificación:** Establecido por el usuario para desacoplar el almacenamiento de ficheros binarios de la base de datos, persistiendo únicamente las rutas.

### Servidor WSGI de producción

**Estado:** recomendada.

**Función:** Servidor de aplicaciones para ejecutar la plataforma Flask en entorno productivo.

**Justificación:** El documento técnico de Flask señala taxativamente que el servidor de desarrollo no debe utilizarse en entornos de producción y requiere un servidor WSGI.

### Biblioteca de procesamiento de imágenes para miniaturas

**Estado:** pendiente.

**Función:** Generación automática de versiones reducidas de las imágenes cargadas por los vendedores.

**Justificación:** El usuario exige generar miniaturas al subir las fotos de los inmuebles, pero no ha definido qué biblioteca de Python se empleará para dicho procesado.

### Extensión/ORM de persistencia y migraciones en Flask

**Estado:** pendiente.

**Función:** Capa de abstracción de datos y gestión de versiones de esquema en PostgreSQL.

**Justificación:** Flask no integra capa de base de datos en su núcleo; es necesario determinar la extensión o biblioteca adecuada para modelar datos y aplicar migraciones seguras.

## 3. Organización e integración

La aplicación seguirá un modelo arquitectónico monolítico modular basado en Flask. El backend gestionará la autenticación, la lógica de negocio y el renderizado de páginas mediante Jinja2. La persistencia relacional residirá en PostgreSQL, mientras que el contenido estático e imágenes subidas se alojarán en volúmenes Docker montados en el servidor, guardando en la base de datos exclusivamente las rutas relativas. La mensajería interna funcionará a través de endpoints HTTP ligeros consumidos por scripts en JavaScript sencillo en el navegador mediante peticiones fetch periódicas. La verificación de cuentas se integrará delegando el envío de enlaces seguros a través de la pasarela SMTP de SendGrid. Las autorizaciones se verificarán en cada punto de acceso del servidor para impedir la divulgación de correos electrónicos o teléfonos entre las partes.

## 4. Reglas de desarrollo

- Separar estrictamente las funciones del dominio de negocio respecto a las rutas y las plantillas Jinja2.
- El servidor de desarrollo de Flask no debe utilizarse en entornos de producción; debe desplegarse tras un servidor WSGI compatible.
- No almacenar contraseñas en texto claro; emplear funciones de hash con salt según las directrices de seguridad.
- Comprobar la autorización y la pertenencia de los recursos en el servidor para cada operación protegida, independientemente de los controles en la interfaz.
- Validar rigurosamente todas las entradas en el servidor antes de incorporarlas a consultas o procesamientos de ficheros.
- Mantener secretos de configuración, claves de API y credenciales SMTP fuera del repositorio de código, diferenciando entornos de desarrollo y producción.
- Al implementar el sondeo periódico con Fetch API, verificar el código de estado HTTP de cada respuesta y gestionar explícitamente los estados de carga, desconexión y error.
- Garantizar la privacidad eliminando u omitiendo los campos de teléfono y correo electrónico en las respuestas públicas de fichas de anuncios y del chat.

## 5. Fuentes utilizadas

- `02_backend/flask.md`: Definición del rol de Flask como microframework WSGI, necesidad de servidor de producción, uso de plantillas y separación de dominio y rutas.
- `06_apis_y_comunicacion/integracion_frontend_backend.md`: Pautas de integración entre vistas y endpoints, viabilidad de consultas periódicas frente a comunicación continua y manejo de la API Fetch.
- `08_seguridad/seguridad_web_autenticacion_y_autorizacion.md`: Criterios de verificación de identidad, almacenamiento seguro de credenciales con funciones de hash y salt, gestión de sesiones y control de acceso por recurso.
- `10_seleccion_e_integracion/requisitos_no_funcionales_y_decisiones_tecnicas.md`: Justificación de compromisos técnicos, trazabilidad de requisitos y documentación de decisiones técnicas.

## 6. Decisiones pendientes

- Seleccionar la herramienta o biblioteca específica de Python para el redimensionamiento y generación de miniaturas de imágenes.
- Definir el ORM o biblioteca de acceso a datos y la herramienta de gestión de migraciones para PostgreSQL dentro del ecosistema Flask.
- Fijar el servidor WSGI específico (como Gunicorn) y la configuración del proxy inverso para el despliegue en producción.
- Determinar el intervalo temporal óptimo del sondeo periódico de JavaScript para equilibrar la inmediatez del chat con la carga sobre el servidor Flask.
- Definir el mecanismo de caducidad y formato criptográfico de los tokens de verificación de cuenta enviados por correo.
