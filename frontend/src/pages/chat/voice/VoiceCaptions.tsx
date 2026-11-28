// Estado, lo que entendió y la frase que dice CriterIA. La frase se revela palabra a palabra repartida en la
// duración real de su audio, así los subtítulos van a la par de la voz.
import { Fragment, memo, type CSSProperties } from "react";
import { reducedMotion } from "../../../lib/motion";

export interface Said {
  id: number;
  text: string;
  duration: number;
}

interface Props {
  status: string;
  heard: string;
  said: Said;
  hint: string;
  captions: boolean;
}

export const VoiceCaptions = memo(function VoiceCaptions({ status, heard, said, hint, captions }: Props) {
  const words = said.text ? said.text.split(/\s+/) : [];
  // Una frase larga baja de tamaño para caber en sus tres líneas: la altura no cambia y el medallón no se mueve.
  const size = words.length > 26 ? "xs" : words.length > 16 ? "s" : undefined;
  const step = reducedMotion() || !said.duration ? 0 : Math.min(420, Math.max(60, (said.duration * 1000 * 0.9) / Math.max(1, words.length)));
  return (
    <div className="voice-captions">
      <p className="voice-status" aria-live="polite">
        {status ? (
          <span key={status} className="voice-status-text">
            {status}
          </span>
        ) : null}
      </p>
      {/* Sin subtítulos, las cajas siguen ahí (invisibles): el medallón no se mueve al ocultarlos. */}
      <div className="voice-lines" data-off={!captions || undefined}>
        <p className="voice-heard">{heard ? `«${heard}»` : ""}</p>
        <p className="voice-said" aria-live={captions ? "polite" : "off"} key={said.id} data-size={size}>
          {words.map((word, i) => (
            // El espacio va fuera de la palabra: así el texto se reparte y centra como una frase normal.
            <Fragment key={i}>
              <span className="said-word" style={{ "--d": `${Math.round(i * step)}ms` } as CSSProperties}>
                {word}
              </span>{" "}
            </Fragment>
          ))}
        </p>
      </div>
      <p className="voice-hint">{hint}</p>
    </div>
  );
});
