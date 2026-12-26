import type { Lang, Text } from "./types";

const KEY = "navisense.voice";
let enabled = (() => { try { return localStorage.getItem(KEY) !== "off"; } catch { return true; } })();
export const voiceOn = () => enabled;
export function setVoice(on: boolean): void {
  enabled = on;
  try { localStorage.setItem(KEY, on ? "on" : "off"); } catch { /* no storage */ }
  if (!on) window.speechSynthesis?.cancel();
}

/** Many phones have no Kannada voice. Then the English text is spoken, which is better than silence. */
export function speak(text: Text, lang: Lang): void {
  const synth = window.speechSynthesis;
  if (!enabled || !synth) return;
  const voices = synth.getVoices();
  const kannada = voices.find((v) => v.lang.toLowerCase().startsWith("kn"));
  const useKannada = lang === "kn" && kannada !== undefined;
  const speech = new SpeechSynthesisUtterance(useKannada ? text.kn : text.en);
  speech.lang = useKannada ? "kn-IN" : "en-IN";
  const voice = useKannada ? kannada : voices.find((v) => v.lang === "en-IN");
  if (voice) speech.voice = voice;
  synth.cancel(); // the newest warning is the most important one
  synth.speak(speech);
}
