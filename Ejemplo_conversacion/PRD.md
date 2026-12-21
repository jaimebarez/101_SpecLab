# PRD

## 1. Introducción

Esta plataforma web está concebida para la compraventa de pisos exclusivamente entre particulares en España, eliminando la intermediación de agencias inmobiliarias. El sistema permite la publicación de anuncios organizados geográficamente por ciudad y barrio, ofrece un proceso de registro simple mediante confirmación por correo electrónico y facilita la toma de contacto a través de un chat interno protegido, manteniendo ocultos los datos personales de las partes. El alcance operativo concluye en dicha comunicación, por lo que cualquier negociación, reserva o trámite legal posterior se realiza íntegramente por cuenta de los particulares fuera de la herramienta. Además, el servicio es totalmente gratuito en todas sus fases.

## 2. Objetivos de la aplicación

- Permitir la conexión directa y sin intermediarios entre compradores y vendedores particulares de viviendas en España.
- Garantizar la privacidad de los usuarios centralizando las comunicaciones en un chat interno que oculte teléfonos y correos electrónicos.
- Facilitar un acceso rápido y sin fricciones mediante la verificación de cuentas a través de enlace por correo electrónico, prescindiendo de trámites documentales complejos.
- Proporcionar un catálogo organizado por ciudad y barrio de cobertura nacional con acceso totalmente gratuito.

## 3. Casos de uso

| Identificador | Nombre | Actor | Descripción |
|---|---|---|---|
| CU-01 | Registro y verificación de cuenta | Usuario particular (comprador o vendedor) | El usuario se registra aportando su correo electrónico y confirma su cuenta a través de un enlace de activación para poder operar en la plataforma. |
| CU-02 | Publicación de anuncio de vivienda | Vendedor particular | El vendedor registrado da de alta un anuncio de su inmueble asignándole la ciudad y el barrio correspondientes dentro del territorio nacional. |
| CU-03 | Búsqueda y consulta de inmuebles | Comprador particular | El comprador navega y localiza anuncios de pisos organizados por ciudad y barrio sin coste alguno. |
| CU-04 | Contacto por mensajería interna | Comprador particular y Vendedor particular | El comprador registrado inicia una conversación mediante un chat interno en la plataforma para comunicarse de forma privada con el vendedor sin intermediarios. |

## 4. Historias de usuario

### HU-01. Registro de cuenta mediante enlace de verificación

**Caso de uso asociado:** CU-01.

Como usuario particular, quiero registrarme con mi correo electrónico y recibir un enlace de confirmación, para disponer de una cuenta activa sin tener que realizar trámites burocráticos.

**Criterios de aceptación**

- El formulario de registro solicita únicamente las credenciales básicas de acceso.
- El sistema remite automáticamente un correo electrónico con un enlace de verificación único.
- Al pulsar el enlace, la cuenta queda activada y el usuario puede iniciar sesión.

### HU-02. Publicación gratuita de anuncio

**Caso de uso asociado:** CU-02.

Como vendedor particular, quiero publicar el anuncio de mi piso indicando ciudad y barrio, para que los compradores interesados puedan encontrarlo de forma gratuita.

**Criterios de aceptación**

- El formulario de alta de inmueble exige la selección obligatoria de ciudad y barrio en España.
- El anuncio se publica sin requerir ningún tipo de pago ni suscripción.
- La ficha pública del anuncio no muestra el número de teléfono ni el correo del propietario.

### HU-03. Exploración de pisos por ubicación geográfica

**Caso de uso asociado:** CU-03.

Como comprador particular, quiero filtrar y consultar viviendas por ciudad y barrio, para encontrar opciones que se adapten a la zona de España que me interesa.

**Criterios de aceptación**

- La plataforma muestra la lista de anuncios asociados a la ciudad y barrio seleccionados.
- Todos los anuncios visibles corresponden a particulares sin presencia de inmobiliarias.
- La consulta de anuncios es accesible sin requerir un pago previo.

### HU-04. Comunicación privada mediante chat interno

**Caso de uso asociado:** CU-04.

Como comprador registrado, quiero enviar mensajes a través de un chat interno al vendedor de un anuncio, para resolver dudas y coordinar los siguientes pasos sin revelar mi teléfono o correo.

**Criterios de aceptación**

- El inicio de conversación mediante el chat exige que el comprador haya iniciado sesión con cuenta verificada.
- El chat mantiene ocultos los correos y teléfonos de ambas partes en todo momento.
- La conversación concluye en el intercambio de mensajes, sin mecanismos para formalizar pagos, reservas u ofertas contractuales dentro de la plataforma.
