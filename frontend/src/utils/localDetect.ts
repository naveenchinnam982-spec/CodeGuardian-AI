// Lightweight local-only language detector for instant Monaco syntax highlighting.
// Runs in-browser with ZERO network/AI calls so typing never triggers API requests.

export interface LocalDetection {
  language: string;
  monacoLanguage: string;
  confidence: number;
  mixed: string[];
  recognized: boolean;
}

const EXT_TO_LANG: Record<string, string> = {
  py: 'Python',
  pyw: 'Python',
  java: 'Java',
  c: 'C',
  h: 'C',
  cpp: 'C++',
  cc: 'C++',
  cxx: 'C++',
  hpp: 'C++',
  js: 'JavaScript',
  mjs: 'JavaScript',
  cjs: 'JavaScript',
  jsx: 'JSX',
  ts: 'TypeScript',
  mts: 'TypeScript',
  tsx: 'TSX',
  html: 'HTML',
  htm: 'HTML',
  css: 'CSS',
  scss: 'SCSS',
  php: 'PHP',
  go: 'Go',
  rs: 'Rust',
  kt: 'Kotlin',
  swift: 'Swift',
  cs: 'C#',
  rb: 'Ruby',
  sql: 'SQL',
  dart: 'Dart',
  sh: 'Shell',
  bash: 'Bash',
  ps1: 'PowerShell',
  r: 'R',
  scala: 'Scala',
  pl: 'Perl',
  lua: 'Lua',
  m: 'MATLAB',
  json: 'JSON',
  yaml: 'YAML',
  yml: 'YAML',
  xml: 'XML',
  svg: 'XML',
  vue: 'Vue',
};

const MONACO_MAP: Record<string, string> = {
  Python: 'python',
  Java: 'java',
  C: 'c',
  'C++': 'cpp',
  JavaScript: 'javascript',
  TypeScript: 'typescript',
  JSX: 'javascript',
  TSX: 'typescript',
  HTML: 'html',
  CSS: 'css',
  SCSS: 'scss',
  PHP: 'php',
  Go: 'go',
  Rust: 'rust',
  Kotlin: 'kotlin',
  Swift: 'swift',
  'C#': 'csharp',
  Ruby: 'ruby',
  SQL: 'sql',
  Dart: 'dart',
  Shell: 'shell',
  Bash: 'shell',
  PowerShell: 'powershell',
  R: 'r',
  Scala: 'scala',
  Perl: 'perl',
  Lua: 'lua',
  MATLAB: 'plaintext',
  'Angular TypeScript': 'typescript',
  JSON: 'json',
  YAML: 'yaml',
  XML: 'xml',
  Vue: 'html',
};

const RULES: Array<[string, Array<[RegExp, number]>]> = [
  ['Python', [
    [/^\s*(?:async\s+)?def\s+\w+\s*\(/m, 34],
    [/^\s*from\s+[\w.]+\s+import\s+/m, 30],
    [/^\s*import\s+[\w.]+/m, 16],
    [/^\s*class\s+\w+.*:/m, 24],
    [/\bif\s+__name__\s*==\s*['"]__main__['"]/m, 40],
    [/\bprint\s*\(/, 16],
    [/^\s*print\s*\([^;\n]*\)\s*$/m, 24],
    [/^\s*[A-Za-z_]\w*\s*=\s*[^=\n]+\n[\s\S]*\bprint\s*\(/m, 18],
    [/^\s*elif\s+/m, 26],
    [/^\s*except(?:\s+\w+)?\s*:/m, 24],
    [/\bself\.\w+/, 16],
  ]],
  ['Java', [
    [/\bpublic\s+static\s+void\s+main\s*\(/, 48],
    [/\bSystem\.out\.print/, 38],
    [/^\s*import\s+java\./m, 38],
    [/\b(public|private|protected)\s+class\s+[A-Z]\w*/, 28],
    [/@Override\b/, 24],
  ]],
  ['C++', [
    [/^\s*#\s*include\s*<(?:iostream|vector|string|map|algorithm|memory)>/m, 50],
    [/\bstd::\w+/, 36],
    [/\busing\s+namespace\s+std\s*;/, 45],
    [/\b(?:cout|cin)\s*(?:<<|>>)/, 36],
  ]],
  ['C', [
    [/^\s*#\s*include\s*<(?:stdio|stdlib|string|math)\.h>/m, 46],
    [/\bprintf\s*\(/, 28],
    [/\bscanf\s*\(/, 26],
    [/\bint\s+main\s*\(/, 22],
    [/\b(?:malloc|free)\s*\(/, 26],
  ]],
  ['C#', [
    [/^\s*using\s+System\b/m, 46],
    [/\bConsole\.Write/, 44],
    [/^\s*namespace\s+[A-Z]/m, 24],
  ]],
  ['TypeScript', [
    [/\binterface\s+[A-Z]\w*\s*\{/, 34],
    [/^\s*(?:export\s+)?type\s+[A-Z]\w*\s*=/m, 30],
    [/:\s*(?:string|number|boolean|void|unknown|any)\b/, 28],
  ]],
  ['JavaScript', [
    [/\bconsole\.(?:log|error|warn)\s*\(/, 26],
    [/\b(?:const|let|var)\s+[A-Za-z_$]\w*\s*=/, 18],
    [/\bfunction\s+[A-Za-z_$]\w*\s*\(/, 20],
    [/=>\s*\{/, 18],
    [/\bdocument\.(?:getElementById|querySelector)/, 30],
  ]],
  ['JSX', [
    [/from\s+['"]react['"]/, 38],
    [/\bclassName\s*=/, 32],
    [/\buse(?:State|Effect|Memo|Callback|Ref)\s*\(/, 28],
    [/return\s*\(\s*<[A-Za-z]/, 30],
  ]],
  ['TSX', [
    [/:\s*(?:React\.)?(?:FC|ReactNode|JSX\.Element)\b/, 44],
    [/\buseState<[^>]+>\(/, 40],
    [/\binterface\s+\w*Props\b/, 36],
  ]],
  ['PHP', [
    [/<\?php\b/i, 85],
    [/\$_(?:GET|POST|SERVER|SESSION)/, 40],
    [/\$[a-zA-Z_]\w*\s*=/, 18],
  ]],
  ['Vue', [
    [/<template[\s>][\s\S]*<\/template>/i, 50],
    [/<script(?:\s+setup)?/i, 30],
    [/\b(?:v-if|v-for|v-model|@click)\b/, 26],
  ]],
  ['HTML', [
    [/<!DOCTYPE\s+html>/i, 55],
    [/<html[\s>]/i, 36],
    [/<(?:head|body|div|section|header|main|h[1-6]|form|button|img)\b/i, 16],
  ]],
  ['CSS', [
    [/^\s*[.#*a-zA-Z][\w\s.,#:>[\]="']*\s*\{[^}]*:[^}]+}/m, 40],
    [/@(?:media|keyframes|import|layer)\b/, 30],
    [/\b(?:display|background-color|font-size|border-radius|justify-content|align-items)\s*:/, 28],
  ]],
  ['Go', [
    [/^\s*package\s+[a-z]\w*\s*$/m, 40],
    [/\bfmt\.Print/, 42],
    [/^\s*func\s+/m, 28],
    [/:=\s*/, 22],
  ]],
  ['Rust', [
    [/^\s*(?:pub\s+)?fn\s+[a-z_]\w*\s*\(/m, 34],
    [/\bprintln!\s*\(/, 44],
    [/\blet\s+mut\s+\w+/, 34],
    [/^\s*use\s+std::/m, 40],
  ]],
  ['Kotlin', [
    [/\bdata\s+class\s+[A-Z]/, 44],
    [/\bfun\s+[a-zA-Z_]\w*\s*\(/, 32],
  ]],
  ['Swift', [
    [/^\s*import\s+(?:Foundation|UIKit|SwiftUI)\b/m, 48],
    [/\bguard\s+let\b/, 42],
  ]],
  ['Ruby', [
    [/^\s*puts\s+/m, 28],
    [/^\s*end\s*$/m, 22],
    [/\battr_(?:accessor|reader|writer)\b/, 42],
  ]],
  ['SQL', [
    [/\bSELECT\b[\s\S]+\bFROM\b/i, 48],
    [/\b(?:INSERT\s+INTO|UPDATE\s+\w+\s+SET|DELETE\s+FROM|CREATE\s+TABLE)\b/i, 44],
  ]],
  ['Dart', [
    [/import\s+['"]package:flutter\//, 56],
    [/\b(?:StatelessWidget|StatefulWidget)\b/, 48],
  ]],
  ['Shell', [
    [/^\s*#!.*(?:bash|sh|zsh)/m, 65],
    [/\bif\s+\[\[?[\s\S]+\]\]?\s*;?\s*then\b/, 38],
    [/^\s*(?:fi|done|esac)\s*$/m, 28],
  ]],
  ['XML', [
    [/^\s*<\?xml\b/i, 58],
  ]],
  ['YAML', [
    [/^---\s*$/m, 28],
    [/^[A-Za-z_][\w-]*:\s+\S/m, 12],
  ]],
  ['SCSS', [
    [/\$[a-zA-Z_][\w-]*\s*:/, 38],
    [/@(?:mixin|include|extend|use|forward)\b/, 46],
    [/&[:.\w-]+\s*\{/, 34],
  ]],
  ['Angular TypeScript', [
    [/from\s+['"]@angular\/core['"]/, 60],
    [/@(?:Component|Injectable|NgModule|Directive|Pipe)\s*\(/, 56],
  ]],
  ['Bash', [
    [/^\s*#!.*\bbash\b/m, 72],
    [/\[\[\s+.+\s+\]\]/, 34],
    [/\b(?:declare\s+-[a-zA-Z]+|local\s+\w+=)/, 32],
  ]],
  ['PowerShell', [
    [/\b(?:Write-Host|Write-Output|Get-ChildItem|Get-Content|Invoke-RestMethod|Set-Location)\b/, 48],
    [/\b(?:param\s*\(|foreach\s*\(\$|-(?:eq|ne|gt|lt|match|like)\b)/, 38],
  ]],
  ['R', [
    [/<-/, 30],
    [/\b(?:library|require)\s*\([A-Za-z"']/, 28],
    [/\b(?:data\.frame|ggplot|tibble|mutate|summarise)\b/, 34],
  ]],
  ['Scala', [
    [/^\s*(?:object|trait|case\s+class)\s+[A-Z]\w*/m, 44],
    [/\bdef\s+main\s*\(\s*args\s*:\s*Array\[String\]/, 56],
  ]],
  ['Perl', [
    [/^\s*use\s+(?:strict|warnings)\s*;/m, 56],
    [/\bmy\s+[$@%]\w+/, 44],
    [/^\s*#!.*\bperl\b/m, 70],
  ]],
  ['Lua', [
    [/^\s*local\s+function\s+\w+/m, 44],
    [/\blocal\s+\w+\s*=/, 26],
  ]],
  ['MATLAB', [
    [/\b(?:disp|fprintf|linspace|zeros|ones|meshgrid|subplot)\s*\(/, 40],
    [/^\s*function\s+(?:\[[^\]]+\]|\w+)\s*=\s*\w+\s*\(/m, 46],
  ]],
];

export function detectLanguageLocally(code: string, filename?: string): LocalDetection | null {
  const sample = (code || '').slice(0, 8000).trim();
  if (!sample) return null;

  const scores: Record<string, number> = {};
  for (const [lang, rules] of RULES) {
    let s = 0;
    for (const [re, w] of rules) {
      if (re.test(sample)) s += w;
    }
    if (s > 0) scores[lang] = s;
  }

  // Quick JSON check
  if (sample.startsWith('{') || sample.startsWith('[')) {
    try {
      JSON.parse(sample);
      scores.JSON = 90;
    } catch {
      if (/"[^"]+"\s*:/.test(sample)) scores.JSON = 35;
    }
  }

  // Disambiguate closely related languages
  if ((scores['C++'] || 0) >= 28 && scores.C) scores['C++'] += 15;
  if ((scores.TypeScript || 0) >= 24 && scores.JavaScript) scores.TypeScript += scores.JavaScript * 0.5;
  if ((scores.JSX || 0) >= 24) {
    if ((scores.TypeScript || 0) >= 24 || (scores.TSX || 0) >= 28) {
      scores.TSX = (scores.TSX || 0) + Math.max(scores.JSX, scores.TypeScript || 0) * 0.65;
    } else {
      scores.JSX = (scores.JSX || 0) + (scores.JavaScript || 0) * 0.45;
    }
  }
  if (/<\?php\b/i.test(sample)) {
    scores.PHP = Math.max(scores.PHP || 0, (scores.HTML || 0) + 45);
  }
  if (/<template[\s>]/i.test(sample) && /<script[\s>]/i.test(sample)) {
    scores.Vue = (scores.Vue || 0) + 40;
  }
  if (/^\s*def\s+\w+.*:/m.test(sample)) {
    delete scores.Ruby;
    delete scores.YAML;
  }
  if (scores.Shell && scores.Shell >= 35) delete scores.YAML;
  if (scores.CSS && scores.CSS >= 35) {
    delete scores.JSON;
    delete scores.YAML;
  }

  const ext = filename && filename.includes('.') ? filename.split('.').pop()?.toLowerCase() : undefined;
  const extLang = ext ? EXT_TO_LANG[ext] : undefined;

  const ranked = Object.entries(scores).sort((a, b) => b[1] - a[1]);
  let lang = ranked[0]?.[0];
  let score = ranked[0]?.[1] || 0;

  if (!lang || score < 20) {
    if (extLang) {
      return { language: extLang, monacoLanguage: MONACO_MAP[extLang] || 'plaintext', confidence: 75, mixed: [], recognized: true };
    }
    return { language: 'Unknown', monacoLanguage: 'plaintext', confidence: 0, mixed: [], recognized: false };
  }

  const mixed: string[] = [];
  if (lang === 'HTML' && /<script\b/i.test(sample)) mixed.push('HTML', 'JS');
  if (lang === 'HTML' && /<style\b/i.test(sample)) {
    if (!mixed.length) mixed.push('HTML');
    mixed.push('CSS');
  }
  if (lang === 'PHP' && /<(?:html|body|div|p|form)\b/i.test(sample)) mixed.push('PHP', 'HTML');

  return {
    language: lang,
    monacoLanguage: MONACO_MAP[lang] || 'plaintext',
    confidence: Math.min(99, Math.round(35 + score * 0.65)),
    mixed,
    recognized: true,
  };
}
