// Parse **bold** text into <strong> elements
export function parseInline(text) {
  if (!text) return "";
  const parts = text.split(/(\*\*.*?\*\*)/g);
  return parts.map((part, i) => {
    if (part.startsWith("**") && part.endsWith("**")) {
      return <strong key={i}>{part.slice(2, -2)}</strong>;
    }
    return part;
  });
}

// Strip common filler phrases the LLM might still append
const FILLER_PATTERNS = [
  /^semoga (membantu|bermanfaat).*/i,
  /^jika ada pertanyaan.*/i,
  /^demikian informasi.*/i,
  /^terima kasih.*/i,
  /^salam[,.]?.*/i,
  /^wassalam.*/i,
];

export function isFiller(line) {
  return FILLER_PATTERNS.some((p) => p.test(line.trim()));
}

// Detect bullet: "- ", "+ ", "• ", "* "
export const isBullet = (s) => /^[-+•*]\s/.test(s);
// Detect numbered: "1. " "2) "
export const isNumbered = (s) => /^\d+[.)]\s/.test(s);
// Detect blockquote: "> "
export const isQuote = (s) => /^>\s?/.test(s);
// Detect heading: line that is all bold **...**
export const isHeading = (s) => /^\*\*[^*]+\*\*:?$/.test(s);

// Convert plain LLM text → structured React elements
export function renderText(text) {
  if (!text) return null;
  const lines = text.split("\n");
  const elements = [];
  let i = 0;

  while (i < lines.length) {
    const line = lines[i].trim();

    // Skip empty lines
    if (!line) {
      i++;
      continue;
    }

    // Skip filler phrases
    if (isFiller(line)) {
      i++;
      continue;
    }

    // Heading line (e.g. "**Syarat utama:**")
    if (isHeading(line)) {
      const label = line.replace(/\*\*/g, "").replace(/:$/, "");
      elements.push(
        <p key={elements.length} className="msg-heading">
          {label}
        </p>,
      );
      i++;
      continue;
    }

    // Blockquote "> " — strip marker and render as paragraph
    if (isQuote(line)) {
      const quoteLines = [];
      while (
        i < lines.length &&
        (isQuote(lines[i].trim()) || !lines[i].trim())
      ) {
        const l = lines[i].trim();
        if (l) quoteLines.push(l.replace(/^>\s?/, ""));
        i++;
      }
      // Recursively render quote content
      elements.push(
        <div key={elements.length} className="msg-quote">
          {renderText(quoteLines.join("\n"))}
        </div>,
      );
      continue;
    }

    // Numbered list: "1. " "2) "
    if (isNumbered(line)) {
      const items = [];
      while (i < lines.length && isNumbered(lines[i].trim())) {
        items.push(lines[i].trim().replace(/^\d+[.)]\s+/, ""));
        i++;
      }
      elements.push(
        <ol key={elements.length} className="msg-ol">
          {items.map((item, j) => (
            <li key={j}>{parseInline(item)}</li>
          ))}
        </ol>,
      );
      continue;
    }

    // Bullet list: "- " "+ " "• " "* "
    if (isBullet(line)) {
      const items = [];
      while (i < lines.length && isBullet(lines[i].trim())) {
        items.push(lines[i].trim().replace(/^[-+•*]\s+/, ""));
        i++;
      }
      elements.push(
        <ul key={elements.length} className="msg-ul">
          {items.map((item, j) => (
            <li key={j}>{parseInline(item)}</li>
          ))}
        </ul>,
      );
      continue;
    }

    // Regular paragraph
    elements.push(
      <p key={elements.length} className="msg-p">
        {parseInline(line)}
      </p>,
    );
    i++;
  }

  return elements.length > 0 ? elements : <p className="msg-p">{text}</p>;
}
