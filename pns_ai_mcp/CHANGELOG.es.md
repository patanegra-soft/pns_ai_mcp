# Registro de cambios

Qué cambia para quien usa este módulo, una sección por versión publicada, la más reciente primero. El encabezado es la etiqueta de git. Traducción de `CHANGELOG.md`; si difieren, manda el inglés.

## owl1-3.1.1130_owl2-3.1.1130_owl3-3.1.1130 (2027-01-01)

- Importar: lo que la base de datos rechaza ya no para el resto. Cada fila entra por su cuenta; la que falla se dice, se deshace y no se cuenta.
- Importar: las listas de agentes, proveedores y direcciones web dicen qué campos no conocen, y los agentes toman del fichero toda su configuración, no solo el nombre. Un agente conserva sus proveedores si el fichero no los trae.
- Quién lo ha hecho: los años llegan hasta el actual, en vez de pararse en 2026.

## owl1-3.1.1129_owl2-3.1.1129_owl3-3.1.1129 (2026-12-31)

- Historial: el último paso del turno es su subtotal. Sus tokens, su Cost (con la marca Σ) y su Cost (USD) enseñan la suma de los pasos del turno.
- Historial: el total de encima de la lista cuenta cada turno una vez, sea cual sea el filtro. Con solo «Turn completed» en la lista suma los subtotales; con los pasos y el subtotal juntos no los suma dos veces.

## owl1-3.1.1128_owl2-3.1.1128_owl3-3.1.1128 (2026-12-30)

- Interno: la hora se pide como Python recomienda ahora; así una versión futura de Python que retire la forma antigua no rompe el módulo.

## owl1-3.1.1127_owl2-3.1.1127_owl3-3.1.1127 (2026-12-30)

- Arreglo: desde la 3.1.1126 fallaba cualquier consulta de la IA a los datos de Odoo («resume_turn is not defined»).

## owl1-3.1.1126_owl2-3.1.1126_owl3-3.1.1126 (2026-12-30)

- Historial: lo que un cliente externo manda para conectarse es ahora del tipo Protocol. La lista se abre sin ello; quita el filtro «Without protocol», o añade «Protocol», para verlo.
- El código de turno tiene seis caracteres en vez de cuatro: dos preguntas ya no acaban bajo el mismo código. Los de antes siguen valiendo.

## owl1-3.1.1125_owl2-3.1.1125_owl3-3.1.1125 (2026-12-30)

- Historial: cada llamada guarda su coste y el último paso del turno dice el total en su resultado. Agrupar por turno, o sumar la lista, da ya lo gastado de verdad. Las filas de antes las corrige la actualización.
- Historial: un cliente externo que se conecta ya no abre un turno por cada mensaje suyo; salen sin turno.
- Historial: dos llamadas a la vez ya no comparten paso, y una pregunta repetida sin su código sigue en su turno mientras ese turno esté en marcha.
- Historial: lo que un teléfono o un formulario pide a la IA de una vez queda en un solo turno, y el trabajo de fondo también tiene el suyo.

## owl1-3.1.1124_owl2-3.1.1124_owl3-3.1.1124 (2026-12-30)

- Comandos: una frase aprendida por la IA se vuelve a aprender cuando cambian los parámetros de su skill, en vez de volver con el formato viejo. Las que escribió una persona se quedan.

## owl1-3.1.1123_owl2-3.1.1123_owl3-3.1.1123 (2026-12-30)

- Comandos: lo que depende del día en que se pregunta (el año pasado, este mes, hasta hoy) ya no se recuerda, y no se queda viejo al cambiar de año. Una frase que mezclaba un periodo con otra cosa ya no cae en el periodo por defecto. Las frases aprendidas antes de esta versión se vuelven a aprender la próxima vez; las que escribió una persona se quedan.

## owl1-3.1.1122_owl2-3.1.1122_owl3-3.1.1122 (2026-12-30)

- El rol Decisión es cosa del registro del proveedor, no de un protocolo. Puede tenerlo cualquier proveedor cuyo modelo converse; se pone y se quita en sus ajustes, y Probar conexión dice si ese modelo contesta con una opción de la lista.
- Protocolos de tipo OpenAI: si un modelo rechaza la temperatura, se le vuelve a preguntar sin ella.

## owl1-3.1.1121_owl2-3.1.1121_owl3-3.1.1121 (2026-12-30)

- Comandos: cuando no se entienden los argumentos, la respuesta dice qué parte, para qué parámetro, y pone un ejemplo que funciona. La ficha sale ya en el idioma de la persona.
- Comandos: un valor que da la IA y el parámetro no admite se rechaza; ya no se ejecuta con el valor por defecto como si no se hubiera pedido nada.
- Historial: un comando rechazado guarda si se llamó al Parser y, si no, por qué; a quién se probó; qué contestó; y qué valor se rechazó.

## owl1-3.1.1120_owl2-3.1.1120_owl3-3.1.1120 (2026-12-30)

- Proveedores y Roles de proveedor: una ayuda plegable dice quién contesta, cuándo merece la pena un especialista y qué pasa si nadie tiene un rol.

## owl1-3.1.1119_owl2-3.1.1119_owl3-3.1.1119 (2026-12-30)

- Decisiones: cualquier modelo que converse ya puede tener el rol Decisión, y solo contesta con una opción de la lista o con ninguna.
- Con dos proveedores de decisión, va primero el que solo decide, esté donde esté; al otro se le pregunta solo si el primero falla o tarda demasiado, nunca cuando dice que no.
- Historial: la decisión dice qué proveedor la tomó y cuánto costó, y cada fallo deja su línea.

## owl1-3.1.1118_owl2-3.1.1118_owl3-3.1.1118 (2026-12-30)

- Coste: un proveedor que solo contesta con tokens (Anthropic) ya tiene su coste, con el precio de cada modelo: IA → Conexiones → Precios de modelos. Los tokens normales, los de escritura y los de lectura de caché pagan cada uno su precio, y un texto largo el suyo. Los precios vienen puestos y se pueden cambiar.
- Un coste que no se sabe sale como desconocido, no vacío ni cero.
- El tope mensual en USD ya funciona también con esos proveedores.

## owl1-3.1.1117_owl2-3.1.1117_owl3-3.1.1117 (2026-12-30)

- Cuando el problema es lo que se ha enviado (una foto demasiado grande, un formato que la IA no lee, un texto demasiado largo), la respuesta llega enseguida y dice qué hacer, en vez de probar lo mismo con todos los proveedores.
- Cuando fallan todos los proveedores, la respuesta da la causa del primer fallo.
- Un fallo que el proveedor manda dentro de una respuesta ya abierta se cuenta como lo que es, no como una respuesta vacía.

## owl1-3.1.1116_owl2-3.1.1116_owl3-3.1.1116 (2026-12-30)

- Fotos: lo que se envía a la IA se prepara antes, así que una foto con muchos píxeles ya no pasa del límite del proveedor aunque el archivo pese poco. El adjunto se queda como llegó.
- Historial: cuando falla un proveedor, la línea guarda el error original, también en el último de la cascada.

## owl1-3.1.1115_owl2-3.1.1115_owl3-3.1.1115 (2026-12-29)

- Sin cambios para quien lo usa: se comporta como la 3.1.1113.

## owl1-3.1.1113_owl2-3.1.1113_owl3-3.1.1113 (2026-12-27)

- Chat: cuando una pregunta necesita más pasos de los que permite el agente, la respuesta ya no se corta en silencio con «Aquí lo tienes». La IA contesta con lo que tiene y dice qué partes se quedan sin hacer, para pedirlas de nuevo. Si esa última respuesta falla, un aviso fijo dice que hay partes sin hacer.

## owl1-3.1.1112_owl2-3.1.1112_owl3-3.1.1112 (2026-12-27)

- Histórico: en un turno de un cliente de IA de fuera, la fila de descubrimiento y la de la herramienta que va detrás ya no comparten el paso 1; cada fila del turno tiene su paso.

## owl1-3.1.1111_owl2-3.1.1111_owl3-3.1.1111 (2026-12-27)

- Histórico: cuando un cliente de IA de fuera propone una operación supervisada o mira su estado para la misma pregunta, la fila entra en el turno de esa pregunta (su descubrimiento y sus lecturas) en vez de abrir uno propio. Esas herramientas también devuelven al cliente el código del turno.

## owl1-3.1.1110_owl2-3.1.1110_owl3-3.1.1110 (2026-12-27)

- Una sola palabra en pantalla: lo que propone la IA y confirma una persona es una operación supervisada en todas partes (ajustes, ayudas, mensajes), como en Autorizaciones y en el histórico. Fuera de la pantalla Safe Plan, Caja B y «plan seguro».

## owl1-3.1.1109_owl2-3.1.1109_owl3-3.1.1109 (2026-12-27)

- Histórico: una herramienta se llama igual la llame quien la llame. Las filas del chat decían Python, plan o plan status donde las de un cliente de IA de fuera decían relaxaicode, safe_plan_request o safe_plan_status. Las filas ya guardadas se corrigen al actualizar.

## owl1-3.1.1108_owl2-3.1.1108_owl3-3.1.1108 (2026-12-27)

- Cuando parte de lo leído está escondido para quien pregunta, la IA ya no dice que una cuenta, un diario o un contacto no existe, ni nombra uno estándar que «debería» estar: dice que no lo encuentra con el acceso de esa persona.

## owl1-3.1.1107_owl2-3.1.1107_owl3-3.1.1107 (2026-12-27)

- Histórico: el descubrimiento de paquetes de conocimiento que pide un cliente de IA de fuera se pinta como Descubrimiento, como desde el chat, no como fila de cliente MCP. Las filas ya guardadas se corrigen al actualizar.

## owl1-3.1.1106_owl2-3.1.1106_owl3-3.1.1106 (2026-12-27)

- Histórico: toda herramienta que llama un cliente de IA de fuera (Claude, Cursor…) deja su fila, también la consulta del estado de un plan supervisado y la carga de contextos. La consulta de estado dice qué petición y cómo está.

## owl1-3.1.1105_owl2-3.1.1105_owl3-3.1.1105 (2026-12-27)

- Histórico: un plan supervisado que pide un cliente de IA de fuera (Claude, Cursor…) deja ya su fila roja Supervisada al proponerse, como desde el chat.
- Histórico: un paso supervisado que pidió un cliente de IA de fuera se pinta en rojo, no en el azul claro de las filas del cliente.

## owl1-3.1.1104_owl2-3.1.1104_owl3-3.1.1104 (2026-12-27)

- Un chat puede mandar a la persona al diálogo Revisar y confirmar de Autorizaciones en vez de pintar su propia tarjeta: un solo diálogo, se apruebe donde se apruebe. Dos rutas nuevas le dan al chat ese diálogo y, al cerrarse, cómo acabó la petición.
- Las peticiones de riesgo alto esperan 5 segundos desde que se abre Revisar y confirmar antes de que Confirmar se ejecute, también en Autorizaciones.

## owl1-3.1.1103_owl2-3.1.1103_owl3-3.1.1103 (2026-12-27)

- Nóminas en España: el IRPF (4751) y la Seguridad Social (476) se leen solo en los asientos que llevan sueldos (640). Una factura de proveedor con retención, de un profesional, ya no sale como nómina. A quien no ve ningún asiento de nómina se le dice que no hay ninguna que enseñar.

## owl1-3.1.1102_owl2-3.1.1102_owl3-3.1.1102 (2026-12-26)

- Odoo 14 y posteriores: los botones Herramientas de las listas de IA (agentes, proveedores, roles, contextos, skills, usuarios, aprobaciones, acreditaciones, servidores, lista blanca, historial) los pinta pns_base, en el mismo sitio que en todas partes. Abren lo mismo que antes; los indicadores de al lado siguen.
- Odoo 16 y posteriores: los botones de copiar de la clave API y de la caché del agente usan el de pns_base. Dicen lo mismo que antes.

## owl1-3.1.1100_owl2-3.1.1100_owl3-3.1.1100 (2026-12-21)

- En Estadísticas del agente, «Packs indexados excluidos» cuenta solo los packs que el agente tiene y deja fuera de su bundle, no todos los del índice. Un agente sin packs de dominio lo dice.

## owl1-3.1.1099_owl2-3.1.1099_owl3-3.1.1099 (2026-12-20)

- Los paquetes de conocimiento de la IA guardan solo reglas de negocio: qué significa una palabra para la empresa, convenciones y trampas. Ya no enumeran modelos ni campos de Odoo, que la IA lee de la propia base de datos, así que un paquete no se queda viejo cuando cambia un módulo.
- Se retira el paquete de Contabilidad. Su única regla, colorear el total de compras por proveedor, vive ahora en el paquete de facturas.
- Cuando la IA pide un modelo que no existe, el aviso la manda a los modelos instalados en lugar de al glosario.

## owl1-3.1.1098_owl2-3.1.1098_owl3-3.1.1098 (2026-12-20)

- El menú Contextos enseña solo las reglas de la empresa. Las filas de detección siguen en Descubrimiento, así que los dos menús ya no enseñan las mismas filas.

## owl1-3.1.1096_owl2-3.1.1096_owl3-3.1.1096 (2026-12-20)

- Un cliente MCP de fuera que manda varias peticiones a la vez (Claude lo hace) ya no pierde, de vez en cuando, la pregunta en el registro de IA y el conocimiento que le toca en su primera llamada. Antes, el cliente podía acabar proponiendo una operación que no necesitaba.

## owl1-3.1.1095_owl2-3.1.1095_owl3-3.1.1095 (2026-12-20)

- Un cliente MCP de fuera (Claude, Cursor, …) manda la pregunta de la persona con `relaxaicode`, y la primera llamada de cada pregunta recibe los contextos que le tocan, el mismo conocimiento de la empresa que usa el chat dentro de Odoo. Las reglas fijas llegan una vez por conversación, y los enlaces a registros llevan la dirección completa de Odoo.
- Con un proveedor de decisión puesto, este lee todas las preguntas y decide qué contextos y servicios externos entran, también cuando la respuesta es no. Si le preguntas qué sabe, el asistente enumera sus contextos. Los chips de experto desaparecen: un contexto entra por la pregunta, como cualquier otro.
- Los servidores de API externos salen en el prompt en una línea cada uno; la guía y las herramientas de un servidor llegan solo con la pregunta que lo nombra, y una herramienta que no tiene se rechaza con sus nombres reales.
- Por OpenRouter, las rondas siguientes de un turno del chat ya aprovechan la caché del prompt, y el registro de IA enseña los tokens en caché. Nuevo rol de proveedor Investigación (buscar una pregunta en internet), para que lo usen otros módulos.

## owl1-3.1.1076_owl2-3.1.1076_owl3-3.1.1076 (2026-12-17)

- Las autorizaciones se leen como una página: Confirmar abre primero Revisar y confirmar, con el plan en tarjetas y una tabla Paso a paso que enseña todos los valores de cada paso y, cuando ya se ejecutó, qué pasó con él, con enlaces a los registros y a Cambios aplicados. El JSON guardado sigue ahí como testigo.
- Aplicaciones conectadas (Motor de IA → Seguridad) dice si cada conexión está activa, caducada o se quedó sin clave API, y la dirección desde la que entra la app. Un botón Retirar con confirmación, filtros por estado, agrupación por aplicación o por persona. No se enseña ningún token: Odoo solo guarda una huella.
- Los contextos son las reglas de la empresa: solo un administrador de IA los crea o los edita (los AI Writer siguen con sus skills). Las filas de detección de un servidor externo vuelven a llegar a los turnos de todos, no solo a los de quien pulsó Sugerir disparadores.
- Un plan solo nombra los registros que puede leer quien lo pide; los demás salen con su id. Quien aprueba sigue viendo los nombres en Paso a paso.

## owl1-3.1.1063_owl2-3.1.1063_owl3-3.1.1063 (2026-12-14)

- Odoo 20: el chip del modo promiscuo de Dispositivos que aprueban vuelve a abrir (daba un error).

## owl1-3.1.1062_owl2-3.1.1062_owl3-3.1.1062 (2026-12-14)

- Una app de teléfono puede pulsar Aceptar por su persona sin sesión de Odoo, cuando un administrador de IA acredita ese teléfono en Motor de IA → Seguridad → Dispositivos que aprueban. La clave API sigue sin aprobar nunca: con ella una app solo consulta y propone, como Cursor o Claude. Cada cambio aceptado apunta qué dispositivo lo aceptó.
- Modo promiscuo, para el despliegue: todo teléfono que la pide entra, marcado Por revisar. Un teléfono revocado que vuelve a pedir sigue esperando a un administrador. Un chip en la lista dice si está encendido.
- PIN temporal en Usuarios de IA: pega el listado de claves (`correo, clave, nombre`) y cada persona recibe un PIN que entrega su clave a una app una vez. Dura los días de Ajustes (7 por defecto) y luego se borra; no acredita nada.

## owl1-3.1.1042_owl2-3.1.1042_owl3-3.1.1042 (2026-12-11)

- La caja de arena del código de la IA cierra más salidas: ya no puede asignar ni borrar atributos, construir clases con `type()` ni cambiar ajustes compartidos por todo el proceso de Odoo. `type(x)` sigue valiendo para comprobar un tipo.
- Una consulta del código de la IA que tarda demasiado la para la base de datos (60 segundos por defecto, parámetro del sistema `pns_ai_mcp.relaxaicode_statement_timeout`; 0 lo desactiva), y a la IA se le dice cómo acotarla.
- Se rechaza un plan que da a un many2many o one2many una lista de ids a pelo, porque Odoo sustituiría todos los enlaces existentes; a la IA se le enseñan los comandos para añadir o quitar uno. Un plan en espera solo se reutiliza cuando la misma petición vuelve desde el mismo chat.
- La caché de prompts de Claude cuenta en el uso de tokens, y el prompt de sistema solo lleva las secciones que el usuario puede usar (planes, acciones de sistema, APIs externas, acceso web).

## owl1-3.1.1036_owl2-3.1.1036_owl3-3.1.1036 (2026-12-10)

- Claude y otros clientes MCP que entran con OAuth solo necesitan la dirección: la persona entra en Odoo y pulsa Permitir. Motor de IA → Seguridad → Aplicaciones conectadas las lista y las revoca; los Ajustes dicen cuánto duran.
- El código de la IA lee los registros solo a través del ORM de Odoo; se rechaza un método que un módulo añade a un modelo. Un plan ya no puede dar ni quitar Ajustes o Permisos de acceso a través de un rol ni de ningún campo que apunte a grupos.
- Cuando una regla de registro esconde filas al usuario, la tabla y el fichero exportado dicen que es la vista del usuario. Una cifra sin esa nota es la cifra entera.
- Los clientes MCP saben la serie de Odoo de la instancia y qué herramientas solo leen, así que Claude deja de pedir permiso antes de cada consulta.

## owl1-3.1.1002_owl2-3.1.1002_owl3-3.1.1002 (2026-11-29)

- Actualizar un módulo ya no falla cuando uno de sus contextos o skills de fábrica estaba archivado. Antes, la actualización volvía a crear la fila y la base de datos rechazaba el código duplicado. La fila archivada recibe el texto nuevo y sigue archivada. Un fichero que falla ya no aborta toda la actualización.
- Registro de actividad: Motor de IA → petición al LLM sale en un verde azulado más oscuro, más fácil de distinguir de los demás colores.

## owl1-3.1.1000_owl2-3.1.1000_owl3-3.1.1000 (2026-11-24)

- Tests del módulo: los tests HTTP del MCP usan la clave de su propio usuario de prueba, no la del administrador. Una ejecución interrumpida ya no deja al administrador con una clave aleatoria.
- README: «IA a la manera de Odoo» empieza con la idea (un módulo nuevo ya se conoce; las reglas de negocio van en un contexto) y la llama introspección dinámica.

## owl1-3.1.999_owl2-3.1.999_owl3-3.1.999 (2026-11-24)

- La IA encuentra los modelos y lee lo que su módulo cuenta de sí mismo (manifiesto o README) para cualquier usuario interno, igual de Odoo 14 a 20. Antes, en las versiones recientes de Odoo, un usuario sin permisos de administrador se topaba con un error de acceso cuando la IA buscaba un modelo que no conocía, y la IA reintentaba sin encontrarlo.
- README: la primera capa de la cascada de conocimiento incluye ahora lo que cada módulo cuenta de sí mismo.

## owl1-3.1.998_owl2-3.1.998_owl3-3.1.998 (2026-11-24)

- Los skills de barra enlazan cada fila de sus tablas a su registro, como hace la misma consulta en el chat. Antes, un skill cuyas filas solo llevaban el id del registro mostraba texto plano. Los skills que ya existen lo aprovechan sin volver a crearlos.

## owl1-3.1.997_owl2-3.1.997_owl3-3.1.997 (2026-11-24)

- Las tablas de la IA vuelven a enlazar cada fila a su registro cuando el mismo id pertenece también a un registro de otra compañía que el usuario no puede abrir (por ejemplo, clientes listados a partir de sus facturas). Antes, la tabla entera salía sin enlaces.
- README: secciones nuevas sobre las tres herramientas MCP como servidor MCP ligero, una pregunta en un solo viaje, los roles de proveedor como enrutado de modelos y el AI Log como observabilidad.

## owl1-3.1.996_owl2-3.1.996_owl3-3.1.996 (2026-11-19)

- Español: la ayuda de los ajustes, los asistentes de importación y exportación, los errores y las listas de selección están traducidos, y Odoo 16 ya carga el catálogo en español. El registro de actividad se queda en inglés a propósito.
- Listas de IA: cada columna toma el ancho de su contenido y se puede ocultar; Odoo 15 y 16 ya no cortan el nombre.
- Importar usuarios: un usuario de Odoo que falta en esta base de datos es un aviso con su login, no una línea de detalle suelta.

## owl1-3.1.988_owl2-3.1.988_owl3-3.1.988 (2026-11-16)

- Cuando la persona que está detrás de un plan no puede leer un registro, el diario de cambios lo anota como aviso en vez de como error. El plan se comporta como antes.

## owl1-3.1.987_owl2-3.1.987_owl3-3.1.987 (2026-11-15)

- Roles de proveedor: «Fallback» pasa a ser «Rol de respaldo», y su ayuda dice que es otro rol, no otro proveedor. Cuando el primero falla, siempre responde el siguiente proveedor con el mismo rol en la lista del agente.
- La lista de roles solo muestra la casilla «Usar el rol de respaldo» en los roles que lo tienen.

## owl1-3.1.986_owl2-3.1.986_owl3-3.1.986 (2026-11-15)

- Rol de proveedor nuevo «Embedding» (un texto convertido en vector), listo para un módulo que busque documentos por su significado. El motor no lo usa por sí mismo.
- README: una sección nueva explica las tres herramientas MCP y por qué tres en lugar de una herramienta por tarea.

## owl1-3.1.985_owl2-3.1.985_owl3-3.1.985 (2026-11-12)

- Odoo 17: las vistas de lista vuelven a abrirse; los botones de plan seguro pedían el bus de una forma que Odoo 17 rechaza («methods is not iterable»).
- Odoo 16: los widgets de campo del motor vuelven a cargar; ahí faltaban sus plantillas de pantalla.
- Odoo 14: una entrada del AI Log ya no tira los cambios sin guardar de quien la llama, así que la entrada siempre se escribe.
- Página de Apps y README: cada versión de Odoo enlaza a su página en www.patanegra.com.

## owl1-3.1.981_owl2-3.1.981_owl3-3.1.981 (2026-11-10)

Solo la ficha de la tienda; el código del módulo es el de owl1-3.1.980_owl2-3.1.980_owl3-3.1.980.

- El módulo se llama ahora «PNS AI Engine — MCP»: la cuadrícula de la tienda cortaba «MCP Server» en cuatro columnas; «server» sigue en el resumen, que el buscador de la tienda también lee.

## owl1-3.1.980_owl2-3.1.980_owl3-3.1.980 (2026-11-10)

Solo la ficha de la tienda; el código del módulo es el de 3.1.979.

- El módulo se llama ahora «PNS AI Engine — MCP Server», para que la tarjeta de Odoo Apps diga lo que es junto a los demás servidores MCP.
- Portada nueva en Odoo Apps: icono, titular y una línea de datos (gratis, Apache 2.0, Odoo Community 14.0 a 20.0). La portada anterior llevaba un párrafo y las etiquetas de las series, ilegibles al tamaño de la cuadrícula de la tienda.

## owl1-3.1.979_owl2-3.1.979_owl3-3.1.979 (2026-11-10)

- Sobre el resultado de un skill se puede seguir trabajando en el turno siguiente. Después de `/sales` (o de cualquier skill dibujado en el servidor), «ahora para 2025» o «haz un informe con estos datos» no encontraban nada: el skill no dejaba en la sesión ni sus filas ni su código, y el chat hasta tiraba los datos del turno anterior. Ahora el skill deja las dos cosas, como cualquier consulta, con el mismo tope de tamaño. Vale para la tabla pintada y para el modo informe.

## owl1-3.1.978_owl2-3.1.978_owl3-3.1.978 (2026-11-09)

- Una columna secreta ya no corta el turno. Cuando el código del modelo tocaba por accidente una columna de credenciales (por ejemplo, al recorrer todos los campos de una tarea, que incluyen su `access_token` del portal), el rechazo del guardián se trataba como una denegación de permisos y el chat se paraba con ese mensaje. Ahora vuelve al modelo como un arreglo de código con una pista (nombrar las columnas y dejar esa fuera) y el código se vuelve a ejecutar. El valor sigue sin leerse nunca; las denegaciones de permisos de verdad siguen parando el turno.

## owl1-3.1.977_owl2-3.1.977_owl3-3.1.977 (2026-11-09)

- Odoo 19 y 20 vuelven a instalar y actualizar. La regla de registro de 3.1.975 (`shared_user_ids`) fallaba en esas series con `Invalid domain: can't adapt type 'OrderedSet'`: el motor de dominios más nuevo pasa los ids de usuario como conjunto, y la búsqueda solo esperaba una lista. Ahora vale cualquier iterable.

## owl1-3.1.976_owl2-3.1.976_owl3-3.1.976 (2026-11-09)

- Odoo 14 vuelve a instalar y actualizar. El catálogo en español de 3.1.975 tenía cuatro entradas sin el comentario de módulo que Odoo 14 exige al cargar traducciones, así que el registro no llegaba a cargar (`translate.py ... 'NoneType' object has no attribute 'groups'`). Catálogo arreglado en owl1, owl2 y owl3. Vuelve la etiqueta *Grupos requeridos* de las acciones de confianza; el campo de skills y contextos es *Compartido con grupos*.

## owl1-3.1.975_owl2-3.1.975_owl3-3.1.975 (2026-11-09)

- Los skills y los contextos se pueden compartir con grupos. El dueño marca los grupos en el formulario (*Compartido con grupos*): los miembros lo ven y lo usan; el dueño sigue editándolo. Sin dueño y sin grupos, lo usa todo el que tiene acceso al agente. Los contextos estrenan el campo; en los skills existía como *Grupos requeridos* y solo mandaba en el menú de barra, así que un skill compartido con un grupo seguía oculto a sus miembros en la lista. Ahora hay una sola regla, en la regla de registro, en la búsqueda y en el prompt: dueño, miembro o abierto.
- Un contexto compartido con un grupo entra solo en el prompt de sus miembros, no en la caché compartida del agente.

## owl1-3.1.974_owl2-3.1.974_owl3-3.1.974 (2026-11-09)

- Un administrador de IA puede cambiar el dueño de un skill, o vaciarlo. El formulario mostraba el campo bloqueado para todos; el modelo ya lo permitía. Vacío: todo el que tiene acceso al agente ve y ejecuta el skill. Otro usuario: solo ese usuario. Los escritores siguen sin poder tocar el dueño.

## owl1-3.1.973_owl2-3.1.973_owl3-3.1.973 (2026-11-09)

- Los banners (tienda de Apps, README y web) muestran las siete series soportadas, de 14.0 a 20.0; los antiguos aún decían 14 y 19. Solo imágenes.

## owl1-3.1.972_owl2-3.1.972_owl3-3.1.972 (2026-11-09)

- Una tarjeta de confirmación pintada en el chat conserva su token mientras un contador cuenta las tarjetas pendientes o se vuelve a leer la lista, así que Confirmar ya no falla con un token viejo. «Procesa este PDF» con un PDF adjunto trabaja sobre el adjunto en vez de ofrecer una descarga, también en Odoo 20.
- Las facturas de proveedor desde un documento funcionan fuera de Europa: varios impuestos sobre la misma base (GST + PST, CGST + SGST, impuesto de ventas estatal + del condado) van en una línea o como impuesto de grupo, una retención impresa se conserva como impuesto de compra negativo, un documento en otra moneda conserva su moneda y sus cifras, y una factura sin el identificador fiscal del emisor se empareja por nombre sin aviso. Cuando ninguno de tus impuestos reproduce las cifras impresas, la línea va sin impuesto y el motor nombra el que falta.
- Un tique de caja soltado en el chat también se convierte en una factura de proveedor en borrador (la base sale del tipo impreso, o se pregunta cuando no viene impreso). Un comprobante del datáfono nunca se contabiliza: el motor busca la factura de ese comercio con ese importe en torno a esa fecha y dice si está registrada y pagada.
- Las palabras que abren un paquete de conocimiento tienen un tope por lista (genérica y por idioma), así que una lista genérica larga ya no se come en silencio las palabras de tu idioma.
- Suelta la factura de un proveedor (PDF, hoja de cálculo, foto o escaneo) en un chat que use este motor y pídela: el plan encuentra al proveedor por identificador fiscal o por nombre (o crea el contacto como primer paso), propone el borrador de la factura con una línea por tipo de impuesto y la cuenta de gasto del historial de ese proveedor, y nombra cualquier duplicado antes de proponer nada. No se contabiliza nada.
- Probado y publicado en todas las series de Odoo 14.0 a 20.0, una rama plana cada una. Odoo 20 tiene su propia pila de pantalla (Owl 3).
- Varias compañías: la IA lee y escribe en las compañías marcadas en el selector de compañías (la activa primero) o, sin pantalla, en la compañía por defecto del usuario. Un plan aprobado se ejecuta en las compañías en las que se pidió, aunque se apruebe desde otra.
- IA Administrador incluye ahora IA Conversacional, pero un administrador de IA que no es administrador de Ajustes ya no puede poner la clave de API de un administrador de Ajustes (generándola, pegándola o importándola). Los permisos de IA de los usuarios viajan en la exportación y la importación; la importación dice cuándo ha dejado fuera una clave. La lista de Roles tiene Herramientas para exportar e importar los roles y qué proveedores tiene cada uno.
- Un skill que espera sus argumentos los suelta cuando el siguiente mensaje es otra pregunta, y un skill puede proponer un registro como tarjeta de formulario que la persona abre y guarda.

## owl1-3.1.933_owl2-3.1.933 (2026-11-07)

- El subtítulo de Apps dice lo que la gente busca: código abierto, Odoo Community 14 y 19, y los modelos con los que habla (OpenAI, Claude, Ollama o cualquiera compatible).

## owl1-3.1.932_owl2-3.1.932 (2026-11-06)

- Un skill que llama a una API externa en varias rondas vuelve a encontrar sus llamadas anteriores. Desde 3.1.921 su código lee de un cursor propio, que no veía las respuestas en caché del mismo turno; las volvía a pedir hasta agotar las rondas. Ahora la fila de caché se confirma en cuanto se escribe.

## owl1-3.1.931_owl2-3.1.931 (2026-11-06)

- La marca de contenido generado por IA va también en las exportaciones HTML y Word, y en los Excel escritos cuando openpyxl no está instalado. Texto y Markdown no tienen propiedades y se quedan sin marca.

## owl1-3.1.930_owl2-3.1.930 (2026-11-06)

- Frase de dolor más corta en el README y en la página de descripción: «IA para tus clientes como un módulo más. Código abierto, sin licencias.»

## owl1-3.1.929_owl2-3.1.929 (2026-11-06)

- Titular nuevo: «IA dentro de tu Odoo, para consultores.» en el README, la página de descripción y los banners.
- Los Excel y PDF que escribe el motor llevan una marca legible por máquina de que los hizo un sistema de IA (Ley de IA de la UE, artículo 50): autor «PNS AI Engine» y la palabra clave «ai-generated» en las propiedades del documento. El contenido no cambia. Esto cubre también la exportación a Excel de Chatboo.

## owl1-3.1.928_owl2-3.1.928 (2026-11-06)

- README: sección nueva «Agentes, roles y cadenas» (en inglés y en español). Explica los dos tipos de agente, los agentes que trae el módulo, los siete roles de proveedor y su respaldo, y cómo se ordena la cadena de proveedores y cómo pasa al siguiente cuando uno falla.

## owl1-3.1.927_owl2-3.1.927 (2026-11-06)

- El enlace a la web del módulo apunta ahora a la página pública del producto en vez de a la página de descripción local. La descripción se sigue mostrando dentro de Odoo.
- README: la línea de idiomas también enlaza a la página del producto.

## owl1-3.1.926_owl2-3.1.926 (2026-11-05)

- README: secciones nuevas «Lo que no hace» y «Preguntas», en inglés y en español, sobre los protocolos soportados, las rutas MCP y las tres herramientas MCP.

## owl1-3.1.925_owl2-3.1.925 (2026-11-05)

- Descripción en la tienda de apps: la pestaña EN sale ahora como seleccionada, así que el cambio de idioma se entiende como un interruptor.

## owl1-3.1.924_owl2-3.1.924 (2026-11-05)

- Seguridad: el código de la caja de arena ya no puede llegar a la conexión ni al cursor de la base de datos, ni a través del entorno, ni de los objetos de error, ni del formateo de cadenas, ni de la coincidencia de patrones. Solo hay disponible una lista corta de atributos del entorno.
- Seguridad: el código de los skills se ejecuta ahora en la caja de solo lectura (su propio cursor de solo lectura, columnas secretas cerradas), no en el cursor de quien llama.
- Arreglado: resultados sencillos, como el nombre del usuario actual, no se mostraban tras el endurecimiento de la caja de arena; vuelven a mostrarse.
- Descripción en la tienda de apps: la pestaña ES salta ahora al texto en español y la barra de pestañas se queda fija arriba.

## owl1-3.1.919_owl2-3.1.919 (2026-11-04)

- La categoría de la tienda pasa a ser «Extra Tools», para que el módulo se encuentre al navegar por categorías.
- Resumen nuevo en la tienda: «Native AI engine and MCP server for Odoo: open LLM providers, a read-only sandbox, human-approved writes and agents as Odoo modules.»
- Miniatura nueva en la tienda que muestra el banner entero en vez de recortado.

## owl1-3.1.917_owl2-3.1.917 (2026-11-04)

- Las copias de configuración y los paquetes parciales dicen ahora qué son (`what`) y ya no escriben una versión de esquema. Los ficheros antiguos que la llevan siguen importándose.

## owl1-3.1.916_owl2-3.1.916 (2026-11-04)

- Se añaden ejemplos de proveedores listos para usar (OpenRouter, OVH, OpenAI, Anthropic, Lemonade), sin claves. Se cargan con Ajustes → Motor de IA → Importar configuración.
- Puesta en marcha en el README: instala Chatboo si quieres el chat (trae el motor), y cómo cargar un ejemplo de proveedor.

## owl1-3.1.915_owl2-3.1.915 (2026-11-03)

- El módulo se llama ahora «PNS AI Engine» en Apps y en la tienda. El menú dentro de Odoo sigue siendo «Motor de IA».
- Banners, página de descripción y títulos del README renovados.

## owl1-3.1.914_owl2-3.1.914 (2026-11-03)

- README: banner en español, y un `mcp.json` de ejemplo para conectar Cursor u otro cliente MCP.
- README y descripción: Odoo 15.0 a 18.0 no tienen rama y no están probados. Se pueden construir desde `main` y conviene probarlos antes en una base de pruebas.

## owl1-3.1.913_owl2-3.1.913 (2026-11-03)

- Arreglado: al capturar un skill, el ejemplo de uso que escribe el usuario se conserva mientras las claves que nombra sigan en el esquema. Antes se sustituía siempre por uno generado.
- Los tests ya no dependen de los datos de demostración, no llaman a la red en Odoo 14 y ya no confirman en un cursor aparte mientras corre un test.

## owl1-3.1.912_owl2-3.1.912 (2026-11-02)

- Versión de mantenimiento; el comportamiento no cambia.

## owl1-3.1.911_owl2-3.1.911 (2026-11-02)

- Versión de mantenimiento; el comportamiento no cambia.

## owl1-3.1.910_owl2-3.1.910 (2026-11-02)

- Versión de mantenimiento; el comportamiento no cambia.

## owl1-3.1.909_owl2-3.1.909 (2026-11-02)

- README: versiones completas en inglés y en español, con enlaces «English · Español» arriba.

## owl1-3.1.908_owl2-3.1.908 (2026-11-02)

- README: la imagen del banner ya no sale rota.
- La puesta en marcha se queda en cuatro pasos: instalar, hacerse administrador de IA, obtener la clave de API y añadir un proveedor.

## owl1-3.1.906_owl2-3.1.906 (2026-11-02)

- El README empieza ahora con el mismo contenido que la página de descripción: banner, funciones y puesta en marcha.

## owl1-3.1.905_owl2-3.1.905 (2026-11-02)

- Primera versión pública.
- Seguridad: las acciones de sistema ya no se pueden llamar por RPC; los planes supervisados se ejecutan como el usuario que los pidió; los registros de cada usuario son privados; los secretos de servidores externos solo los ve el administrador de IA y se quedan fuera de las exportaciones.
- Seguridad: las descargas de URL bloquean las redes internas incluso después de un cambio de DNS; la caja de arena no puede enviar correo ni ejecutar acciones; `/mcp` no da detalles a quien llama sin autenticarse y rechaza las sesiones de otros usuarios.
- Arreglado: los skills que exigen un grupo no se importaban. Voz: el formulario del proveedor avisa cuando un rol de audio se trata como chat.
