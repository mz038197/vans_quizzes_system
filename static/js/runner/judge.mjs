// Output compare for program_code (ADR 0016): the DOMjudge default compare.
// The tokens and the case rule are the same as normalize() in digest.mjs.
// Plain ES module: no DOM, no Worker.

// Only the 6 ASCII white-space characters split tokens. \n also starts a new line.
const ASCII_BLANK = /[ \t\r\v\f]+/;

function lowerAsciiOnly(text) {
  return text.replace(/[A-Z]/g, (c) => String.fromCharCode(c.charCodeAt(0) + 32));
}

// Each token with its 1-based line and position in that line.
function tokenize(text) {
  const tokens = [];
  text.split('\n').forEach((lineText, lineIndex) => {
    lineText
      .split(ASCII_BLANK)
      .filter((t) => t !== '')
      .forEach((value, i) => tokens.push({ value, line: lineIndex + 1, position: i + 1 }));
  });
  return tokens;
}

// Returns { pass, message }. message is null on a pass; otherwise it names the
// first token that is different, or what the output is missing or has too much.
export function judge(expected, actual) {
  const want = tokenize(expected);
  const got = tokenize(actual);
  const shared = Math.min(want.length, got.length);
  for (let i = 0; i < shared; i += 1) {
    if (lowerAsciiOnly(want[i].value) !== lowerAsciiOnly(got[i].value)) {
      return {
        pass: false,
        message: `第 ${got[i].line} 行第 ${got[i].position} 個值不同：預期「${want[i].value}」，輸出「${got[i].value}」`,
      };
    }
  }
  if (got.length < want.length) {
    return {
      pass: false,
      message: `輸出少了 ${want.length - got.length} 個值，第一個少的是「${want[shared].value}」`,
    };
  }
  if (got.length > want.length) {
    const extra = got[shared];
    return {
      pass: false,
      message: `輸出多了 ${got.length - want.length} 個值，第一個多的是第 ${extra.line} 行第 ${extra.position} 個值「${extra.value}」`,
    };
  }
  return { pass: true, message: null };
}
