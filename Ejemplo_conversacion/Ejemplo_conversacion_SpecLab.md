# Ejemplo de conversación con SpecLab — compraventa de pisos

*Generado con SpecLab v0.11.1 (gemini-flash-latest) el 2026-12-21 con `uv run python -m scripts.generar_ejemplo`. El primer mensaje de cada fase y la ficha del usuario están en `mensajes_usuario.md`; las demás respuestas del usuario las genera un segundo Gemini y el resto, la aplicación.*

## Definición del producto

> **🤖 SpecLab**
>
> Soy SpecLab, tu asistente para definir productos de software. Cuéntame qué aplicación quieres crear.

> **👤 Usuario**
>
> Quiero crear una aplicación web de compraventa de pisos entre particulares, sin inmobiliarias de por medio. Los vendedores publican su anuncio y los compradores los encuentran y contactan directamente con ellos.

> **🤖 SpecLab**
>
> Dado que el valor principal es evitar intermediarios, ¿habéis pensado en algún mecanismo específico de verificación para asegurar que quien publica es realmente un propietario particular y no una agencia encubierta?

> **👤 Usuario**
>
> Por ahora no incluiremos comprobaciones de propiedad ni trámites complejos; bastará con verificar la cuenta mediante un enlace por correo electrónico. Queremos mantener el proceso de registro lo más sencillo y accesible posible.

> **🤖 SpecLab**
>
> ¿Cómo tenéis previsto que sea el contacto entre comprador y vendedor: a través de un sistema de mensajería interna en la propia plataforma o mostrando directamente los datos de contacto (teléfono o correo) del propietario?

> **👤 Usuario**
>
> Será a través de un chat interno en la propia plataforma, sin mostrar el teléfono ni el correo de nadie. Para poder escribir en ese chat, el comprador tendrá que estar registrado.

> **🤖 SpecLab**
>
> ¿El alcance de la plataforma terminará en el contacto por el chat para que ellos gestionen la compraventa por su cuenta, o tenéis pensado incluir alguna funcionalidad para realizar ofertas formales, reservas o gestión de documentos?

> **👤 Usuario**
>
> El alcance termina en el chat, sin gestión de ofertas formales, reservas ni trámites documentales. A partir de esa conversación, comprador y vendedor gestionan la compraventa totalmente por su cuenta.

> **🤖 SpecLab**
>
> ¿El servicio será totalmente gratuito para ambas partes o tenéis previsto algún modelo de monetización (por ejemplo, cobro por publicar el anuncio, suscripciones o anuncios destacados)?

> **👤 Usuario**
>
> Será completamente gratuito para ambas partes. Por ahora no contemplamos ningún modelo de pago ni opciones de anuncios destacados.

> **🤖 SpecLab**
>
> ¿El lanzamiento estará enfocado a un ámbito geográfico específico (por ejemplo, solo España o alguna comunidad o ciudad concreta) o estará abierto sin límites territoriales?

> **👤 Usuario**
>
> El lanzamiento estará enfocado a nivel nacional en España, organizando los anuncios por ciudad y barrio.

> **🤖 SpecLab**
>
> Aquí tienes el resumen del producto con lo definido hasta el momento:
>
> **Confirmado**
> * **Tipo de producto:** Aplicación web para la compraventa de pisos exclusivamente entre particulares, sin intermediación de agencias.
> * **Ámbito geográfico:** Nivel nacional (España), con organización de los inmuebles por ciudad y barrio.
> * **Registro y verificación:** Acceso sencillo mediante verificación de cuenta a través de un enlace por correo electrónico, sin trámites ni validaciones de títulos de propiedad.
> * **Contacto y privacidad:** Chat interno dentro de la plataforma; no se muestran teléfonos ni correos personales. El comprador debe estar registrado para iniciar una conversación.
> * **Límite del alcance:** El servicio concluye en la comunicación por el chat. Las partes gestionan por su cuenta cualquier oferta formal, reserva o trámite legal/documental.
> * **Modelo de negocio:** Servicio 100 % gratuito tanto para compradores como para vendedores, sin opciones de pago ni anuncios destacados.
>
> **Pendiente**
> * Campos y filtros específicos del buscador (rango de precios, superficie, número de habitaciones, etc.).
> * Requisitos y límites de contenido multimedia en los anuncios (número de fotos, formatos, planos).
> * Herramientas de moderación o sistema de reporte por parte de los usuarios para avisar de agencias encubiertas o anuncios sospechosos.
> * Política de vigencia, renovación o desactivación de anuncios inactivos o vendidos.
>
> Ya disponemos de una base sólida para definir el producto. Si estás conforme, puedes pulsar el botón **«Generar PRD»** de la aplicación.

## Preferencias técnicas

> **🤖 SpecLab**
>
> He generado el PRD. Ahora cuéntame tus preferencias o restricciones técnicas (tecnologías, despliegue, equipo…). Cuando quieras, pulsa «Generar documento técnico».

> **👤 Usuario**
>
> Quiero un backend en Python con Flask y una base de datos PostgreSQL.

> **🤖 SpecLab**
>
> ¿Tenéis pensado desarrollar el frontend mediante renderizado del lado del servidor (por ejemplo, con plantillas Jinja integradas en Flask) o preferís una aplicación independiente (como React o Vue) que consuma una API?

> **👤 Usuario**
>
> Preferimos renderizar la interfaz directamente desde Flask usando plantillas Jinja2, sin recurrir a un framework de JavaScript independiente.

> **🤖 SpecLab**
>
> Para el funcionamiento del chat interno dentro de esta arquitectura con Jinja2, ¿tenéis alguna preferencia sobre cómo gestionar el envío y recepción de mensajes (por ejemplo, comunicación en tiempo real con WebSockets mediante Flask-SocketIO, sondeo periódico con AJAX o algún servicio externo)?

> **👤 Usuario**
>
> Haremos un sondeo periódico con JavaScript sencillo en lugar de WebSockets para no añadir complejidad innecesaria.

> **🤖 SpecLab**
>
> Para el almacenamiento de las fotografías que subirán los propietarios al publicar sus anuncios, ¿tenéis preferencia por algún servicio de almacenamiento en la nube (como AWS S3, Cloudinary u otros) o se guardarán en el almacenamiento local del propio servidor?

> **👤 Usuario**
>
> Se guardarán en el disco del servidor dentro de un volumen de Docker, generando miniaturas al subirlas y guardando solo la ruta en la base de datos.

> **🤖 SpecLab**
>
> Dado que la verificación de cuentas por correo electrónico es un requisito clave, ¿qué servicio o solución tenéis previsto utilizar para el envío de estos correos transaccionales (por ejemplo, servicios como SendGrid, Mailgun, Amazon SES o un servidor SMTP propio)?

> **👤 Usuario**
>
> Utilizaremos un servicio externo como SendGrid mediante SMTP para no complicarnos gestionando un servidor de correo propio.

> **🤖 SpecLab**
>
> ¿Dónde tenéis previsto desplegar los contenedores de Docker (por ejemplo, un VPS tipo Hetzner o DigitalOcean, o algún servicio gestionado) y utilizaréis algún servidor web inverso como Nginx delante de Flask para servir estáticos y gestionar el certificado SSL?

> **🤖 SpecLab**
>
> He generado el documento técnico. Puedes revisarlo, descargarlo o seguir corrigiendo y pulsar «Actualizar documento técnico».
