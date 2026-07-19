import { useState, useEffect } from "react";

// Typewriter Hook
// Reveals text word-by-word at the given speed (ms per word)
export default function useTypewriter(fullText, speed = 30, enabled = true) {
  const [displayed, setDisplayed] = useState(enabled ? "" : fullText);
  const [done, setDone] = useState(!enabled);

  useEffect(() => {
    if (!enabled) {
      return;
    }
    const resetId = setTimeout(() => {
      setDisplayed("");
      setDone(false);
    }, 0);
    const words = fullText.split(" ");
    let idx = 0;
    const id = setInterval(() => {
      idx++;
      setDisplayed(words.slice(0, idx).join(" "));
      if (idx >= words.length) {
        clearInterval(id);
        setDone(true);
      }
    }, speed);
    return () => {
      clearTimeout(resetId);
      clearInterval(id);
    };
  }, [fullText, enabled, speed]);

  return { displayed, done };
}
