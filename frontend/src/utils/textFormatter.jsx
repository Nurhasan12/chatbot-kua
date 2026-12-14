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
// Detect heading: all bold **...** or markdown # heading
export const isHeading = (s) => /^\*\*[^*]+\*\*:?$/.test(s) || /^#{1,6}\s+.+$/.test(s);
// Detect horizontal rule: --- / *** / ___
export const isHr = (s) => /^(-{3,}|\*{3,}|_{3,})$/.test(s);
// Detect markdown table row: starts and contains "|"
const isTableRow = (s) => s.startsWith("|") && s.includes("|", 1);
const isTableSeparator = (s) => /^\|?(\s*:?-{2,}:?\s*\|)+\s*:?-{0,}:?\s*\|?$/.test(s);

function parseTableCells(rowLine) {
  return rowLine
    .replace(/^\|/, "")
    .replace(/\|$/, "")
    .split("|")
    .map((cell) => cell.trim());
}

// Convert plain/Markdown LLM text → structured React elements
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

    // Horizontal rule
    if (isHr(line)) {
      elements.push(<hr key={elements.length} className="msg-hr" />);
      i++;
      continue;
    }

    // Heading line (e.g. "**Syarat utama:**" or "### Ringkasan")
    if (isHeading(line)) {
      const label = line
        .replace(/^#{1,6}\s+/, "")
        .replace(/\*\*/g, "")
        .replace(/:$/, "");
      elements.push(
        <p key={elements.length} className="msg-heading">
          {label}
        </p>,
      );
      i++;
      continue;
    }

    // Markdown table block
    if (isTableRow(line) && i + 1 < lines.length && isTableSeparator(lines[i + 1].trim())) {
      const headers = parseTableCells(line);
      i += 2; // skip header + separator
      const rows = [];
      while (i < lines.length && isTableRow(lines[i].trim())) {
        rows.push(parseTableCells(lines[i].trim()));
        i++;
      }
      elements.push(
        <div key={elements.length} className="msg-table-wrap">
          <table className="msg-table">
            <thead>
              <tr>
                {headers.map((h, idx) => (
                  <th key={idx}>{parseInline(h)}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {rows.map((row, rIdx) => (
                <tr key={rIdx}>
                  {headers.map((_, cIdx) => (
                    <td key={cIdx}>{parseInline(row[cIdx] || "")}</td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>,
      );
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
