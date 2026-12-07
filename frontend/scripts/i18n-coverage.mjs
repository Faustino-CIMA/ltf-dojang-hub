import { readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { parse as parseIcu } from "@formatjs/icu-messageformat-parser";

const DEFAULT_ROOT = join(dirname(fileURLToPath(import.meta.url)), "../src/messages");
const TARGET_LOCALES = ["fr", "de", "lb"];

export function flattenMessages(tree, prefix = "") {
  const flat = {};
  for (const [key, value] of Object.entries(tree)) {
    const path = prefix ? `${prefix}.${key}` : key;
    if (value !== null && typeof value === "object" && !Array.isArray(value)) {
      Object.assign(flat, flattenMessages(value, path));
    } else if (typeof value === "string") {
      flat[path] = value;
    }
  }
  return flat;
}

export function extractPlaceholders(message) {
  const ast = parseIcu(message);
  const names = new Set();

  function walk(nodes) {
    for (const node of nodes) {
      if (node.type >= 1 && node.type <= 6 && node.value) {
        names.add(node.value);
      }
      if (node.options) {
        for (const opt of Object.values(node.options)) {
          if (opt && Array.isArray(opt.value)) {
            walk(opt.value);
          }
        }
      }
      if (Array.isArray(node.children)) {
        walk(node.children);
      }
    }
  }

  walk(ast);
  return [...names].sort();
}

export function auditLocale(englishFlat, localeFlat) {
  const missing = [];
  const extra = [];
  const empty = [];
  const syntaxErrors = [];
  const placeholderMismatches = [];

  for (const [key, enValue] of Object.entries(englishFlat)) {
    if (!(key in localeFlat)) {
      missing.push(key);
      continue;
    }
    const locValue = localeFlat[key];
    if (enValue.trim().length > 0 && locValue.trim().length === 0) {
      empty.push(key);
      continue;
    }
    let expected;
    try {
      expected = extractPlaceholders(enValue);
    } catch {
      continue;
    }
    let actual;
    try {
      actual = extractPlaceholders(locValue);
    } catch (error) {
      syntaxErrors.push({ key, message: error instanceof Error ? error.message : String(error) });
      continue;
    }
    if (expected.length !== actual.length || expected.some((name, idx) => name !== actual[idx])) {
      placeholderMismatches.push({ key, expected, actual });
    }
  }

  for (const key of Object.keys(localeFlat)) {
    if (!(key in englishFlat)) {
      extra.push(key);
    }
  }

  missing.sort();
  extra.sort();
  empty.sort();
  syntaxErrors.sort((a, b) => a.key.localeCompare(b.key));
  placeholderMismatches.sort((a, b) => a.key.localeCompare(b.key));
  return { missing, extra, empty, syntaxErrors, placeholderMismatches };
}

export function checkMessagesDirectory(root = DEFAULT_ROOT, locales = TARGET_LOCALES) {
  const english = flattenMessages(JSON.parse(readFileSync(join(root, "en.json"), "utf8")));
  const issues = [];

  const englishSyntaxErrors = [];
  for (const [key, value] of Object.entries(english)) {
    try {
      extractPlaceholders(value);
    } catch (error) {
      englishSyntaxErrors.push({
        key,
        message: error instanceof Error ? error.message : String(error),
      });
    }
  }
  if (englishSyntaxErrors.length > 0) {
    issues.push({ name: "en", filePath: "frontend/src/messages/en.json", syntaxErrors: englishSyntaxErrors });
    console.error(`frontend/src/messages/en.json: ${englishSyntaxErrors.length} ICU syntax error(s)`);
    for (const item of englishSyntaxErrors.slice(0, 20)) {
      console.error(`  invalid ICU syntax "${item.key}" in frontend/src/messages/en.json: ${item.message}`);
    }
  }

  for (const name of locales) {
    const filePath = `frontend/src/messages/${name}.json`;
    const catalog = flattenMessages(JSON.parse(readFileSync(join(root, `${name}.json`), "utf8")));
    const result = auditLocale(english, catalog);
    const count =
      result.missing.length +
      result.extra.length +
      result.empty.length +
      result.syntaxErrors.length +
      result.placeholderMismatches.length;

    if (count === 0) {
      console.log(`${name}: ok (${Object.keys(catalog).length} keys)`);
      continue;
    }

    issues.push({ name, filePath, result });
    console.error(
      `${filePath}: ${result.missing.length} missing, ${result.extra.length} extra, ` +
        `${result.empty.length} empty, ${result.syntaxErrors.length} syntax error(s), ` +
        `${result.placeholderMismatches.length} placeholder mismatch(es)`,
    );
    for (const key of result.missing.slice(0, 20)) {
      console.error(`  missing key "${key}" — add a translation to ${filePath} matching en.json`);
    }
    if (result.missing.length > 20) {
      console.error(`  ... and ${result.missing.length - 20} more missing keys`);
    }
    for (const key of result.extra.slice(0, 20)) {
      console.error(`  extra key "${key}" — remove it from ${filePath} or add it to en.json`);
    }
    if (result.extra.length > 20) {
      console.error(`  ... and ${result.extra.length - 20} more extra keys`);
    }
    for (const key of result.empty.slice(0, 20)) {
      console.error(`  empty value "${key}" — provide a non-empty translation in ${filePath}`);
    }
    for (const item of result.syntaxErrors.slice(0, 20)) {
      console.error(`  invalid ICU syntax "${item.key}" in ${filePath}: ${item.message}`);
    }
    for (const item of result.placeholderMismatches.slice(0, 20)) {
      console.error(
        `  placeholder mismatch "${item.key}" in ${filePath}: expected {${item.expected.join(", ")}}, got {${item.actual.join(", ")}}`,
      );
    }
  }

  return issues;
}

if (process.argv[1] && fileURLToPath(import.meta.url) === process.argv[1]) {
  const dirArg = process.argv[2];
  const issues = checkMessagesDirectory(dirArg || DEFAULT_ROOT);
  if (issues.length > 0) {
    process.exit(1);
  }
}
