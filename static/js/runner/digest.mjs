// Program-code output normalization and digests (ADR 0016, ADR 0017).
// program_code.py has the same rules in Python; digest_vectors.json keeps the two equal.
// Plain ES module: it runs in the browser and in Node (Web Crypto is global in both).

// Only the 6 ASCII white-space characters split tokens. U+3000 is part of a token.
// Do not use \s: in JS it also matches Unicode spaces.
const ASCII_WHITESPACE = /[ \t\n\r\v\f]+/;

// Only A-Z are lower-cased. Do not use toLowerCase(): it changes non-ASCII letters.
function lowerAsciiOnly(text) {
  return text.replace(/[A-Z]/g, (c) => String.fromCharCode(c.charCodeAt(0) + 32));
}

export function normalize(text) {
  const tokens = text.split(ASCII_WHITESPACE).filter((t) => t !== '');
  return lowerAsciiOnly(tokens.join(' '));
}

// SHA-256(salt + "\n" + normalize(text)), UTF-8, lower-case hex.
export async function digest(salt, text) {
  const bytes = new TextEncoder().encode(salt + '\n' + normalize(text));
  const hash = await globalThis.crypto.subtle.digest('SHA-256', bytes);
  return Array.from(new Uint8Array(hash), (b) => b.toString(16).padStart(2, '0')).join('');
}
