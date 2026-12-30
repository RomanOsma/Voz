// Plugin global de voz para OpenCode 1.19.6 (API V1 de hooks).
// Escucha las respuestas finales del agente y de los subagentes y las envia
// al servidor local de voz (http://127.0.0.1:17890) para que las diga en voz alta.
// No lee herramientas ni texto intermedio: solo mensajes assistant completados.

const VOZ_URL = process.env.VOZ_URL || "http://127.0.0.1:17890";
const vistos = new Set();
let silenciadoPorError = false;
let proximoReintento = 0;

async function llamar(ruta, datos) {
  const res = await fetch(VOZ_URL + ruta, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(datos || {}),
    signal: AbortSignal.timeout(35000),
  });
  return await res.json().catch(() => ({ ok: false }));
}

async function textoDelMensaje(client, sessionID, messageID) {
  const respuesta = await client.session.messages({ sessionID });
  const mensajes = Array.isArray(respuesta?.data) ? respuesta.data : [];
  const mensaje = mensajes.find((m) => m?.info?.id === messageID);
  if (!mensaje || !Array.isArray(mensaje.parts)) return "";
  return mensaje.parts
    .filter((p) => p?.type === "text" && typeof p.text === "string" && !p.synthetic && !p.ignored)
    .map((p) => p.text)
    .join("\n")
    .trim();
}

async function decir(texto, agente) {
  if (!texto || Date.now() < proximoReintento) return;
  try {
    const res = await llamar("/hablar", { texto, agente });
    if (!res.ok && res.sin_servidor !== undefined) {
      // Servidor de voz apagado: no molestar al usuario en cada mensaje.
      if (!silenciadoPorError) {
        console.log("[voz] Servidor de voz no disponible en " + VOZ_URL + ". Arranca Voz\\arrancar.bat");
        silenciadoPorError = true;
        proximoReintento = Date.now() + 60000;
      }
    } else {
      silenciadoPorError = false;
    }
  } catch (e) {
    if (!silenciadoPorError) {
      console.log("[voz] Error al hablar: " + (e?.message || e));
      silenciadoPorError = true;
      proximoReintento = Date.now() + 60000;
    }
  }
}

export default async (ctx) => {
  return {
    event: async ({ event }) => {
      if (!event || event.type !== "message.updated") return;
      const info = event.properties?.info;
      if (!info || info.role !== "assistant") return;
      // No hablar titulos de sesion, compactaciones ni mensajes con error.
      if (info.summary || info.error) return;
      // Solo respuesta final: tiempo completado o finish definido.
      if (!info.time?.completed && !info.finish) return;
      if (!info.sessionID || !info.id || vistos.has(info.id)) return;
      vistos.add(info.id);
      if (vistos.size > 500) vistos.delete(vistos.values().next().value);
      try {
        const texto = await textoDelMensaje(ctx.client, info.sessionID, info.id);
        await decir(texto, info.mode || "teamleader");
      } catch (e) {
        console.log("[voz] No se pudo leer el mensaje: " + (e?.message || e));
      }
    },

    // Herramienta opcional: el agente puede hablar explicitamente si se le pide.
    tool: {
      hablar: {
        description: "Dice en voz alta un texto breve usando la voz configurada del agente.",
        args: {
          texto: {
            type: "string",
            description: "Frase en español que se debe pronunciar (maximo 500 caracteres).",
          },
          perfil: {
            type: "string",
            description: "Nombre opcional de un perfil de voz de perfiles.json.",
          },
        },
        execute: async (args) => {
          try {
            const res = await llamar("/hablar", {
              texto: args.texto,
              perfil: args.perfil || null,
              agente: "teamleader",
              reproducir: true,
            });
            return res.ok
              ? `Voz reproducida con el perfil ${res.perfil}: ${res.texto}`
              : `No se pudo hablar: ${res.error || "servidor no disponible"}`;
          } catch (e) {
            return `No se pudo hablar: ${e?.message || e}`;
          }
        },
      },
    },

    dispose: () => {
      vistos.clear();
    },
  };
};
