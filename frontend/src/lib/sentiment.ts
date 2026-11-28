// Señales sencillas en lo que escribe o dice el usuario (ES / EN / PT). Solo deciden gestos del cuy y reacciones;
// nunca cambian lo que responde el backend.

export const CODE = /(c[oó]digo|\bcode\b|python|javascript|typescript|\bjava\b|\bhtml\b|\bcss\b|\bsql\b|program(a|ar|aci[oó]n|ming|ação)|\bscript\b|funci[oó]n|\bfunction\b|algoritmo|algorithm|`)/i;
export const THANKS = /\b(gracias|te agradezco|thanks|thank you|thx|obrigad[oa]|valeu)\b/i;
export const COMPLIMENT =
  /(eres (genial|incre[ií]ble|lo m[aá]ximo|muy (bueno|buena|lista|listo|inteligente|tierno|tierna))|buen trabajo|excelente trabajo|me encantas|qu[eé] (lindo|tierno|inteligente)|good (job|bot)|you('re| are) (great|awesome|amazing|cute|smart)|voc[eê] [eé] (incr[ií]vel|[oó]timo|demais|fofo)|bom trabalho)/i;
export const LAUGH = /\b(ja(ja)+|je(je)+|ji(ji)+|ha(ha)+|he(he)+|lol|lmao|kkk+|rs(rs)+)\b|😂|🤣/i;
export const IDEA = /(qu[eé] tal si|y si |se me ocurre|tengo una idea|what if|i have an idea|e se |tenho uma ideia)/i;
export const EXCLAIM = /[!¡]/;

export type Sentiment = "thanks" | "compliment" | "laugh" | "idea" | null;

export function sentiment(text: string): Sentiment {
  if (THANKS.test(text)) return "thanks";
  if (COMPLIMENT.test(text)) return "compliment";
  if (LAUGH.test(text)) return "laugh";
  if (IDEA.test(text)) return "idea";
  return null;
}
