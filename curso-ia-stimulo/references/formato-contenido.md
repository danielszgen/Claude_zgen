# Formato del contenido (cómo escribir para `content.js`)

El contenido del curso se guarda en `js/content.js` del proyecto. Esta guía
explica la estructura de datos, el formato de texto admitido y cómo escribir cada
apartado para que se integre sin retoques.

## Estructura de datos

`content.js` define `SECCIONES`: un array de secciones, cada una con `modulos`.
Cada módulo tiene metadatos y **5 campos de contenido** que son los apartados:

```js
{
  id: "prompt-engineering",        // clave única (la del temario)
  icono: "✍️",
  titulo: "Prompt Engineering",
  resumen: "La base de todo. Cómo hablarle a Claude...",
  tags: ["Zero-shot", "Few-shot", "Chain-of-thought", "Role prompting"],
  color: "purple",
  // ---- APARTADOS (aquí va el contenido que escribes) ----
  intro: "",
  fundamentos: "",
  ejemplos: "",
  ejercicios: "",
  recursos: "",
}
```

Los apartados se corresponden con `APARTADOS`:
`intro` → 📖 Introducción · `fundamentos` → 🧱 Fundamentos ·
`ejemplos` → 💡 Ejemplos prácticos · `ejercicios` → 🎯 Ejercicios ·
`recursos` → 🔗 Recursos.

## Formato de texto admitido (markdown-light)

El renderizador (`renderContenido` en `app.js`) admite un subconjunto de
markdown. **Usa solo esto:**

- **Párrafos**: separados por una línea en blanco.
- **Listas**: líneas que empiezan por `- ` (cada línea de la lista debe empezar
  por `- `; deja una línea en blanco antes de la lista).
- **Bloques de código**: entre triple backtick (\`\`\`), opcionalmente con
  lenguaje (\`\`\`python).
- **En línea**: \`código\` y `**negrita**`.
- **Cita**: una línea que empieza por `> ` (útil para avisos).

No uses encabezados markdown (`#`), ni listas numeradas (se renderizan como
párrafo), ni tablas dentro de los apartados.

## Cómo escribirlo en el archivo JS

Cada campo es una cadena JavaScript. La forma más cómoda y legible es un
**template literal** (comillas invertidas) con saltos de línea reales. Como el
contenido lleva backticks (código), **escápalos**:

- Código en línea: en el fuente escribe \\\`código\\\` (se renderiza como `código`).
- Bloque de código: abre/cierra con \\\`\\\`\\\` (tres backticks escapados).

Si prefieres evitar el escapado, usa cadenas con comillas dobles y `\n` para los
saltos de línea: dentro de comillas dobles los backticks son literales y no hay
que escaparlos (pero el texto queda en una sola línea, menos legible).

**Verifica siempre la sintaxis** tras editar: `node --check js/content.js`.

## Cómo desarrollar cada apartado (profundidad)

Cada apartado del temario tiene 10 subtemas. Conviértelos en contenido así:

- **📖 Introducción** — encuadre: qué es, por qué importa, dónde aplica en el
  estudio, mitos, qué se consigue. 1-2 párrafos + viñetas si ayuda.
- **🧱 Fundamentos** — los conceptos/técnicas a dominar, en viñetas accionables.
  Define con precisión, explica el mecanismo, da reglas de oro y límites.
- **💡 Ejemplos prácticos** — casos concretos, con prompts y/o **código
  verificable**. Idealmente uno por área del estudio. Muestra el contraste
  (vago vs. bueno) cuando aplique.
- **🎯 Ejercicios** — prácticas de **~2,5 min** (ver spec abajo).
- **🔗 Recursos** — enlaces reales y útiles (docs oficiales, repos, herramientas)
  con una línea de por qué sirve. Marca `(?)` lo no verificable.

## Especificación de las prácticas (~2,5 min)

Las prácticas deben ser **manos a la obra y cortas**. Estructura recomendada:

```
**Práctica (~2,5 min):**

- Paso 1...
- Paso 2...
- Paso 3...

**Reto extra:** una variación opcional para subir el nivel.
```

Criterios:
- Que se complete en ~2,5 minutos reales con Claude delante.
- Que use material del propio trabajo del usuario siempre que se pueda.
- Que tenga un **resultado observable** (algo que el usuario vea funcionar).
- 1 reto extra opcional al final.

## Ejemplo completo de un campo (listo para pegar)

```js
ejercicios: `**Práctica (~2,5 min):**

- Coge un prompt tuyo reciente que diera un resultado pobre.
- Reescríbelo añadiendo rol + contexto + formato.
- Lánzalo y compara con el original.

**Reto extra:** añade un ejemplo (few-shot) y observa cómo se estabiliza la salida.`,
```
