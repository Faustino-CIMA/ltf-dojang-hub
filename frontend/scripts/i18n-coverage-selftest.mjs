import test from "node:test";
import assert from "node:assert/strict";
import { auditLocale, extractPlaceholders } from "./i18n-coverage.mjs";

test("extractPlaceholders handles French and Luxembourgish apostrophes as literals", () => {
  assert.deepEqual(
    extractPlaceholders("Connectez-vous avec le nom d'utilisateur {username} et l'adresse {email}."),
    ["email", "username"],
  );
  assert.deepEqual(
    extractPlaceholders("D'Paket kascht {amount} EUR méi wéi d'Moduler eenzel."),
    ["amount"],
  );
});

test("extractPlaceholders exposes single-quoted ICU placeholder escaping", () => {
  assert.deepEqual(
    extractPlaceholders("Slot {slot} field '{field}' expected {expected} but got {actual}."),
    ["actual", "expected", "slot"],
  );
  assert.deepEqual(
    extractPlaceholders('Slot {slot} field "{field}" expected {expected} but got {actual}.'),
    ["actual", "expected", "field", "slot"],
  );
});

test("auditLocale detects missing, extra, empty, syntax, and placeholder issues", () => {
  const english = {
    "App.greeting": "Hello {name}",
    "App.missing": "Present",
    "App.empty": "Non-empty",
    "App.broken": "Value {count}",
  };
  const locale = {
    "App.greeting": "Bonjour {wrong}",
    "App.empty": "   ",
    "App.broken": "Broken {unclosed",
    "App.orphan": "Stale key",
  };

  const result = auditLocale(english, locale);
  assert.deepEqual(result.missing, ["App.missing"]);
  assert.deepEqual(result.extra, ["App.orphan"]);
  assert.deepEqual(result.empty, ["App.empty"]);
  assert.equal(result.syntaxErrors.length, 1);
  assert.equal(result.syntaxErrors[0].key, "App.broken");
  assert.deepEqual(result.placeholderMismatches, [
    { key: "App.greeting", expected: ["name"], actual: ["wrong"] },
  ]);
});
