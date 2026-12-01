import { Fragment } from "react";

export const MARK_START = "\u0002";
export const MARK_END = "\u0003";

/** Affiche un texte contenant des marqueurs de surlignage (\u0002 … \u0003) sans jamais interpréter de HTML :
 *  React échappe le contenu, les parties surlignées deviennent des éléments <mark>. */
export function Marked({ text }: { text: string }) {
  const parts: { t: string; hit: boolean }[] = [];
  let hit = false;
  let buf = "";
  for (const ch of text) {
    if (ch === MARK_START || ch === MARK_END) {
      if (buf) parts.push({ t: buf, hit });
      buf = "";
      hit = ch === MARK_START;
    } else {
      buf += ch;
    }
  }
  if (buf) parts.push({ t: buf, hit });
  return (
    <>
      {parts.map((p, i) => (
        <Fragment key={i}>{p.hit ? <mark>{p.t}</mark> : p.t}</Fragment>
      ))}
    </>
  );
}
